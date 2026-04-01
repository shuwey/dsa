#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
A股技术面初筛脚本
扫描上证A股，用技术面指标筛选有投机价值的股票候选池

筛选条件：
1. 多头排列：MA5 > MA10 > MA20
2. 乖离率：-5% < (当前价 - MA5) / MA5 < 5%
3. 量比：> 1.0
4. 趋势强度：40-80之间
5. 股价位置：在MA5-MA20之间（回踩未破）
"""

import os
import sys
import time
import random
import logging
import sqlite3
import threading
from datetime import date, timedelta
from concurrent.futures import ThreadPoolExecutor, as_completed
from typing import Optional, Dict, Any, List, Tuple

import pandas as pd
import numpy as np

# Setup logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s [%(levelname)s] %(message)s',
    datefmt='%H:%M:%S'
)
logger = logging.getLogger(__name__)

# Work directory
WORK_DIR = '/root/.openclaw/workspace-feishu/dsa'
DB_PATH = os.path.join(WORK_DIR, 'stock_analysis.db')
REPORT_PATH = os.path.join(WORK_DIR, 'reports', 'screening_20260330.md')

# Number of days of historical data to fetch (need ~25 trading days for MA20)
HISTORY_DAYS = 30

# Thread pool size
MAX_WORKERS = 6

# Rate limit: sleep between requests (seconds)
MIN_SLEEP = 1.0
MAX_SLEEP = 2.0

# Global realtime quotes cache (thread-safe, read-only after init)
_realtime_df: Optional[pd.DataFrame] = None
_realtime_lock = threading.Lock()


def get_shanghai_a_codes() -> List[str]:
    """获取上证A股代码列表"""
    try:
        import akshare as ak
        df = ak.stock_info_a_code_name()
        sh = df[df['code'].str.match(r'^(60|688)')]
        codes = sorted(sh['code'].tolist())
        logger.info(f"获取到 {len(codes)} 只上证A股")
        return codes
    except Exception as e:
        logger.error(f"获取股票列表失败: {e}")
        return []


def prefetch_realtime_quotes() -> pd.DataFrame:
    """预获取全市场实时行情（量比等字段）"""
    global _realtime_df
    import efinance as ef

    logger.info("正在获取全市场实时行情（量比等）...")
    t0 = time.time()
    _realtime_df = ef.stock.get_realtime_quotes()
    t1 = time.time()
    logger.info(f"实时行情获取完成，{len(_realtime_df)} 条，耗时 {t1-t0:.1f}s")

    # 标准化列名
    if '股票代码' in _realtime_df.columns:
        _realtime_df['code'] = _realtime_df['股票代码'].astype(str).str.zfill(6)
    if '量比' in _realtime_df.columns:
        _realtime_df['vol_ratio'] = pd.to_numeric(_realtime_df['量比'], errors='coerce')
    if '最新价' in _realtime_df.columns:
        _realtime_df['realtime_price'] = pd.to_numeric(_realtime_df['最新价'], errors='coerce')
    if '涨跌幅' in _realtime_df.columns:
        _realtime_df['realtime_change_pct'] = pd.to_numeric(_realtime_df['涨跌幅'], errors='coerce')

    return _realtime_df


def get_vol_ratio(code: str) -> Optional[float]:
    """从缓存的实时行情中获取量比"""
    global _realtime_df
    if _realtime_df is None:
        return None
    norm = code.strip().zfill(6)
    rows = _realtime_df[_realtime_df['code'] == norm]
    if rows.empty:
        return None
    vr = rows.iloc[0].get('vol_ratio', None)
    if vr is None or (isinstance(vr, float) and np.isnan(vr)):
        return None
    return float(vr)


def fetch_and_compute_indicators(code: str) -> Optional[Dict[str, Any]]:
    """
    获取单只股票数据并计算技术指标
    """
    import efinance as ef
    from data_provider.base import normalize_stock_code

    norm_code = normalize_stock_code(code)

    try:
        end_date = date.today()
        start_date = end_date - timedelta(days=HISTORY_DAYS + 10)

        # Rate limit per thread (no global lock - let threads run concurrently)
        time.sleep(random.uniform(MIN_SLEEP, MAX_SLEEP))

        with _realtime_lock:
            df = ef.stock.get_quote_history(
                stock_codes=code,
                beg=start_date.strftime('%Y%m%d'),
                end=end_date.strftime('%Y%m%d'),
                klt=101,
                fqt=1,
            )

        if df is None or df.empty:
            return None

        df = df.rename(columns={
            '日期': 'date', '开盘': 'open', '收盘': 'close',
            '最高': 'high', '最低': 'low', '成交量': 'volume',
            '成交额': 'amount', '涨跌幅': 'pct_chg',
            '股票代码': 'code', '股票名称': 'name',
        })

        if 'close' not in df.columns or len(df) < 22:
            return None

        df = df.dropna(subset=['close'])
        if len(df) < 22:
            return None

        # 计算均线
        df['ma5'] = df['close'].rolling(window=5).mean()
        df['ma10'] = df['close'].rolling(window=10).mean()
        df['ma20'] = df['close'].rolling(window=20).mean()

        latest = df.iloc[-1]

        close = float(latest['close'])
        ma5_val = float(latest['ma5'])
        ma10_val = float(latest['ma10'])
        ma20_val = float(latest['ma20'])

        if np.isnan(ma5_val) or np.isnan(ma10_val) or np.isnan(ma20_val):
            return None
        if ma5_val == 0 or ma10_val == 0 or ma20_val == 0:
            return None

        name = str(latest.get('name', code))
        if name == 'nan' or not name:
            name = code

        bias = (close - ma5_val) / ma5_val * 100

        low_20 = float(df['low'].tail(20).min())
        high_20 = float(df['high'].tail(20).max())
        if high_20 == low_20:
            trend_strength = 50.0
        else:
            trend_strength = (close - low_20) / (high_20 - low_20) * 100

        change_pct = float(latest.get('pct_chg', 0))
        vol_ratio = get_vol_ratio(norm_code)

        return {
            'code': code,
            'name': name,
            'close': close,
            'change_pct': change_pct,
            'ma5': round(ma5_val, 3),
            'ma10': round(ma10_val, 3),
            'ma20': round(ma20_val, 3),
            'bias': round(bias, 2),
            'vol_ratio': vol_ratio,
            'trend_strength': round(trend_strength, 1),
        }

    except Exception as e:
        logger.debug(f"{code} 数据获取失败: {e}")
        return None


def apply_filters(result: Dict[str, Any]) -> Tuple[bool, str]:
    """应用筛选条件"""
    if not (result['ma5'] > result['ma10'] > result['ma20']):
        return False, "非多头排列"

    bias = result['bias']
    if not (-5 < bias < 5):
        return False, f"乖离率{bias:.2f}%不在区间"

    vol_ratio = result.get('vol_ratio')
    if vol_ratio is None or vol_ratio <= 1.0:
        return False, f"量比不足({vol_ratio})"

    ts = result['trend_strength']
    if not (40 <= ts <= 80):
        return False, f"趋势强度{ts:.1f}不在40-80区间"

    close = result['close']
    ma5 = result['ma5']
    ma20 = result['ma20']
    if not (ma20 <= close <= ma5):
        return False, f"股价{close:.3f}不在MA5-MA20区间"

    return True, "通过"


def screen_stocks(codes: List[str]) -> List[Dict[str, Any]]:
    """并发扫描所有股票"""
    passed: List[Dict[str, Any]] = []
    total = len(codes)

    logger.info(f"开始扫描 {total} 只上证A股，使用 {MAX_WORKERS} 个并发线程...")

    completed = 0
    failed = 0
    filtered = 0

    with ThreadPoolExecutor(max_workers=MAX_WORKERS) as executor:
        future_to_code = {
            executor.submit(fetch_and_compute_indicators, code): code
            for code in codes
        }

        for future in as_completed(future_to_code):
            code = future_to_code[future]
            completed += 1

            if completed % 200 == 0 or completed == total:
                logger.info(f"进度: {completed}/{total} ({completed*100//total}%), "
                          f"通过: {len(passed)}, 失败: {failed}, 过滤: {filtered}")

            try:
                result = future.result(timeout=30)
                if result is None:
                    failed += 1
                    continue

                passed_filter, _ = apply_filters(result)
                if passed_filter:
                    passed.append(result)
                    logger.info(
                        f"✅ {result['code']} {result['name']}: "
                        f"涨跌={result['change_pct']:+.2f}%, "
                        f"MA5={result['ma5']:.3f}, MA10={result['ma10']:.3f}, MA20={result['ma20']:.3f}, "
                        f"乖离率={result['bias']:+.2f}%, 量比={result['vol_ratio']}, "
                        f"趋势强度={result['trend_strength']:.1f}"
                    )
                else:
                    filtered += 1
            except Exception as e:
                failed += 1
                logger.debug(f"{code} 处理异常: {e}")

    logger.info(f"扫描完成: 共 {total} 只, 通过初筛 {len(passed)} 只, "
                f"获取失败 {failed} 只, 条件过滤 {filtered} 只")

    return passed


def generate_report(passed: List[Dict[str, Any]], report_path: str):
    """生成Markdown报告"""
    passed.sort(key=lambda x: x['trend_strength'], reverse=True)
    top50 = passed[:50]

    today_str = date.today().strftime('%Y-%m-%d')

    lines = [
        f"# A股技术面初筛报告",
        f"",
        f"**扫描日期**: {today_str}",
        f"**扫描范围**: 上证A股全市场（约2300只）",
        f"**筛选策略**: 纯技术面第一阶段",
        f"",
        f"## 筛选条件",
        f"",
        f"| 条件 | 说明 |",
        f"|------|------|",
        f"| 多头排列 | MA5 > MA10 > MA20（短线趋势向上） |",
        f"| 乖离率 | -5% < (当前价 - MA5) / MA5 < 5%（不追高，在支撑位附近） |",
        f"| 量比 | > 1.0（有资金关注） |",
        f"| 趋势强度 | 40-80之间（太弱没价值，太强可能已到顶） |",
        f"| 股价位置 | MA20 ≤ 当前价 ≤ MA5（回踩未破） |",
        f"",
        f"## 趋势强度说明",
        f"",
        f"趋势强度 = (当前价 - 20日最低价) / (20日最高价 - 20日最低价) × 100",
        f"",
        f"- 40-60: 底部启动期，有较大上涨空间",
        f"- 60-80: 上升中继，趋势健康",
        f"- >80: 可能接近顶部区域",
        f"- <40: 弱势或下降趋势",
        f"",
        f"## 筛选结果（共 {len(passed)} 只通过初筛，取前50只按趋势强度降序）",
        f"",
        f"| 序号 | 代码 | 名称 | 涨跌幅% | MA5 | MA10 | MA20 | 乖离率% | 量比 | 趋势强度 |",
        f"|------|------|------|---------|-----|------|------|---------|------|----------|",
    ]

    for i, s in enumerate(top50, 1):
        lines.append(
            f"| {i} | {s['code']} | {s['name']} | {s['change_pct']:+.2f} | "
            f"{s['ma5']:.3f} | {s['ma10']:.3f} | {s['ma20']:.3f} | "
            f"{s['bias']:+.2f} | {s['vol_ratio']} | {s['trend_strength']:.1f} |"
        )

    lines.append("")
    lines.append("## 完整通过列表")
    lines.append("")
    lines.append(
        "| 代码 | 名称 | 涨跌幅% | MA5 | MA10 | MA20 | 乖离率% | 量比 | 趋势强度 |"
    )
    lines.append(
        "|------|------|---------|-----|------|------|---------|------|----------|"
    )

    for s in passed:
        lines.append(
            f"| {s['code']} | {s['name']} | {s['change_pct']:+.2f} | "
            f"{s['ma5']:.3f} | {s['ma10']:.3f} | {s['ma20']:.3f} | "
            f"{s['bias']:+.2f} | {s['vol_ratio']} | {s['trend_strength']:.1f} |"
        )

    lines.append("")
    lines.append(f"*报告生成时间: {time.strftime('%Y-%m-%d %H:%M:%S')}*")

    content = '\n'.join(lines)

    with open(report_path, 'w', encoding='utf-8') as f:
        f.write(content)

    logger.info(f"报告已保存到: {report_path}")
    return content


def main():
    logger.info("=" * 60)
    logger.info("A股技术面初筛程序启动")
    logger.info("=" * 60)

    logger.info("Step 1: 获取上证A股股票列表...")
    codes = get_shanghai_a_codes()
    if not codes:
        logger.error("无法获取股票列表，退出")
        sys.exit(1)

    logger.info("Step 2: 预获取全市场实时行情...")
    prefetch_realtime_quotes()

    logger.info("Step 3: 开始技术面扫描...")
    passed = screen_stocks(codes)

    if not passed:
        logger.warning("没有股票通过初筛")
        with open(REPORT_PATH, 'w', encoding='utf-8') as f:
            f.write(f"# A股技术面初筛报告\n\n**扫描日期**: {date.today().strftime('%Y-%m-%d')}\n\n没有股票通过初筛。\n")
        sys.exit(0)

    logger.info("Step 4: 生成报告...")
    generate_report(passed, REPORT_PATH)

    logger.info("=" * 60)
    logger.info(f"完成！共 {len(passed)} 只股票通过初筛")
    logger.info(f"报告已保存: {REPORT_PATH}")
    logger.info("=" * 60)

    print("\n" + "=" * 60)
    print("通过初筛的股票（前10只）:")
    print("-" * 60)
    passed.sort(key=lambda x: x['trend_strength'], reverse=True)
    for i, s in enumerate(passed[:10], 1):
        print(f"{i:2d}. {s['code']} {s['name']:<8s} "
              f"涨跌:{s['change_pct']:+.2f}% "
              f"乖离率:{s['bias']:+.2f}% "
              f"量比:{s['vol_ratio']} "
              f"趋势强度:{s['trend_strength']:.1f}")
    print("=" * 60)


if __name__ == '__main__':
    main()
