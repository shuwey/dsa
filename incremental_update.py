#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
每日增量更新脚本 - 收盘后运行
功能：更新 fundamental_snapshot 中的全市场A股 K线+技术指标到 stock_daily 表
只更新数据，不做AI分析
"""
import os
import sys
import time
import random
import threading
import logging
import traceback
from datetime import datetime, date, timedelta
from concurrent.futures import ThreadPoolExecutor, as_completed
from typing import Optional, List, Dict, Any

import pandas as pd
import efinance as ef
import sqlite3

# 日志
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s | %(levelname)-8s | %(message)s',
)
logger = logging.getLogger(__name__)

# ========== 配置 ==========
DB_PATH = '/root/.openclaw/workspace-feishu/dsa/data/stock_analysis.db'
MAX_WORKERS = 12
REQUEST_DELAY_MIN = 0.5
REQUEST_DELAY_MAX = 1.0
BATCH_LOG_INTERVAL = 100
# ==========================


def get_stock_codes_from_db() -> List[str]:
    """从数据库获取已有股票代码"""
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    cur.execute('SELECT DISTINCT code FROM fundamental_snapshot')
    codes = [r[0] for r in cur.fetchall()]
    conn.close()
    return codes


def fetch_and_process_stock(code: str, end_date: str) -> Optional[Dict[str, Any]]:
    """获取单只股票日线数据并计算指标"""
    _debug = os.environ.get('DEBUG_STOCK') == '1'
    
    time.sleep(random.uniform(REQUEST_DELAY_MIN, REQUEST_DELAY_MAX))
    
    try:
        df = ef.stock.get_quote_history(
            stock_codes=code,
            beg=(datetime.strptime(end_date, '%Y%m%d') - timedelta(days=60)).strftime('%Y%m%d'),
            end=end_date,
            klt=101,
            fqt=1,
        )
        
        if df is None or len(df) < 20:
            if _debug:
                print(f'[DEBUG] {code}: df is None={df is None} len={len(df) if df is not None else "N/A"}', file=sys.stderr)
            return None
        
        # 计算MA和量比
        df = df.copy().sort_values('日期').tail(60).reset_index(drop=True)
        df['ma5'] = df['收盘'].rolling(5).mean()
        df['ma10'] = df['收盘'].rolling(10).mean()
        df['ma20'] = df['收盘'].rolling(20).mean()
        
        latest = df.iloc[-1]
        
        if len(df) >= 6:
            avg_vol5 = df['成交量'].iloc[-6:-1].mean()
            vol_ratio = float(latest['成交量']) / avg_vol5 if avg_vol5 > 0 else 0
        else:
            vol_ratio = 0
        
        return {
            'code': code,
            'date': str(latest['日期'])[:10],
            'open': float(latest['开盘']),
            'high': float(latest['最高']),
            'low': float(latest['最低']),
            'close': float(latest['收盘']),
            'volume': float(latest['成交量']),
            'amount': float(latest['成交额']),
            'pct_chg': float(latest['涨跌幅']),
            'ma5': round(float(latest['ma5']), 3) if pd.notna(latest['ma5']) else None,
            'ma10': round(float(latest['ma10']), 3) if pd.notna(latest['ma10']) else None,
            'ma20': round(float(latest['ma20']), 3) if pd.notna(latest['ma20']) else None,
            'volume_ratio': round(vol_ratio, 3),
            'data_source': 'efinance',
        }
    except Exception as e:
        if _debug:
            print(f'[DEBUG] {code} exception: {e}', file=sys.stderr)
            traceback.print_exc()
        return None


def upsert_stock_daily(conn: sqlite3.Connection, data: Dict[str, Any]) -> bool:
    """插入或更新stock_daily"""
    try:
        cur = conn.cursor()
        cur.execute("""
            INSERT INTO stock_daily 
            (code, date, open, high, low, close, volume, amount, pct_chg, ma5, ma10, ma20, volume_ratio, data_source, created_at, updated_at)
            VALUES 
            (:code, :date, :open, :high, :low, :close, :volume, :amount, :pct_chg, :ma5, :ma10, :ma20, :volume_ratio, :data_source, datetime('now'), datetime('now'))
            ON CONFLICT(code, date) DO UPDATE SET
                open=excluded.open, high=excluded.high, low=excluded.low,
                close=excluded.close, volume=excluded.volume, amount=excluded.amount,
                pct_chg=excluded.pct_chg, ma5=excluded.ma5, ma10=excluded.ma10,
                ma20=excluded.ma20, volume_ratio=excluded.volume_ratio, updated_at=datetime('now')
        """, data)
        return True
    except Exception as e:
        logger.warning(f"upsert失败 {data.get('code')}: {e}")
        return False


def run(update_date: str = None):
    """主函数"""
    start_time = time.time()
    today = update_date or date.today().strftime('%Y%m%d')
    today_display = date.today().strftime('%Y-%m-%d')
    
    logger.info(f"{'='*50}")
    logger.info(f"每日增量更新开始 | 日期: {today} | {datetime.now()}")
    logger.info(f"{'='*50}")
    
    # 获取股票代码
    all_codes = get_stock_codes_from_db()
    total = len(all_codes)
    logger.info(f"待更新股票: {total} 只")
    
    conn = sqlite3.connect(DB_PATH)
    success = fail = 0
    results = []  # 收集成功的数据用于报告
    
    with ThreadPoolExecutor(max_workers=MAX_WORKERS) as executor:
        future_to_code = {executor.submit(fetch_and_process_stock, code, today): code for code in all_codes}
        
        for future in as_completed(future_to_code):
            code = future_to_code[future]
            try:
                result = future.result(timeout=30)
                if result and result.get('close'):
                    if upsert_stock_daily(conn, result):
                        success += 1
                        results.append(result)
                    else:
                        fail += 1
                else:
                    fail += 1
            except Exception:
                fail += 1
            
            processed = success + fail
            if processed % BATCH_LOG_INTERVAL == 0:
                elapsed = time.time() - start_time
                rate = processed / elapsed if elapsed > 0 else 0
                eta = (total - processed) / rate / 60 if rate > 0 else 0
                logger.info(f"进度: {processed}/{total} | 成功:{success} 失败:{fail} | 剩余:{eta:.1f}分钟")
    
    conn.commit()
    
    # 写入报告
    report_path = f'/root/.openclaw/workspace-feishu/dsa/reports/daily_data_update_{today}.md'
    summary_md(report_path, today_display, success, fail, results)
    
    elapsed = time.time() - start_time
    logger.info(f"{'='*50}")
    logger.info(f"完成! 成功:{success} 失败:{fail} 耗时:{elapsed/60:.1f}分钟")
    logger.info(f"报告: {report_path}")
    logger.info(f"{'='*50}")
    
    conn.close()
    return success, fail


def summary_md(path: str, date_str: str, success: int, fail: int, results: list):
    """生成数据更新报告"""
    # 按涨跌幅排序
    sorted_results = sorted(results, key=lambda x: x.get('pct_chg', 0), reverse=True)
    
    lines = [
        f"# 每日数据更新报告",
        f"",
        f"**更新日期**: {date_str}",
        f"**成功**: {success} 只 | **失败**: {fail} 只",
        f"",
        f"## 今日涨跌榜 TOP 20",
        f"",
        f"| 代码 | 收盘价 | 涨跌幅 | MA5 | MA10 | MA20 | 量比 |",
        f"|------|--------|--------|-----|------|------|------|",
    ]
    
    for r in sorted_results[:20]:
        lines.append(
            f"| {r['code']} | {r['close']:.2f} | {r['pct_chg']:+.2f}% | "
            f"{r['ma5']:.2f if r['ma5'] else '-'} | {r['ma10']:.2f if r['ma10'] else '-'} | "
            f"{r['ma20']:.2f if r['ma20'] else '-'} | {r['volume_ratio']:.2f} |"
        )
    
    lines += ["", f"_报告生成: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}_"]
    
    try:
        with open(path, 'w', encoding='utf-8') as f:
            f.write('\n'.join(lines))
    except Exception as e:
        logger.warning(f"报告写入失败: {e}")


if __name__ == '__main__':
    update_date = sys.argv[1] if len(sys.argv) > 1 else None
    run(update_date)
