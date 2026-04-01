#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
从筛选报告自动导入股票到自选股分类列表
用法: python3 import_watchlist.py [报告日期]
例如: python3 import_watchlist.py 20260330
"""
import os
import sys
import sqlite3
from datetime import date, datetime

DB_PATH = '/root/.openclaw/workspace-feishu/dsa/data/stock_analysis.db'
REPORT_DIR = '/root/.openclaw/workspace-feishu/dsa/reports'

# 板块映射规则（名称关键词 → 分类）
CATEGORY_RULES = [
    (['锂', '锂业', '锂电', '电池', '新能源车', '电动车', '钴', '镍', '锰'], '锂电新能源'),
    (['铜', '铝', '稀土', '金', '银', '有色', '矿'], '有色金属'),
    (['石油', '油气', '油服', '海洋工程'], '石油天然气'),
    (['煤', '煤炭', '焦'], '煤炭'),
    (['半导体', '芯片', '集成电路', '光通信', '电子'], '半导体芯片'),
    (['生物', '医药', '制药', '医疗', '创新药', '中药', '疫苗'], '生物医药'),
    (['风', '光伏', '太阳能', '发电', '电网', '电力', '储能'], '大盘技术面'),
    (['港口', '航运', '物流', '运输', '铁路', '公路'], '大盘技术面'),
    (['银行', '保险', '证券', '金融'], '大盘技术面'),
    (['食品', '饮料', '白酒', '消费', '零售'], '大盘技术面'),
    (['房地产', '建筑', '建材', '装修'], '大盘技术面'),
    (['化工', '材料', '新材料'], '大盘技术面'),
]

# 代码前缀规则
CODE_PREFIX_RULES = [
    ('688', '半导体芯片'),  # 688多为科创板，半导体/生物医药为主
    ('300', '大盘技术面'),  # 创业板，成长股
]


def guess_category(code: str, name: str) -> str:
    """根据代码和名称猜测分类"""
    if name:
        name_upper = name.upper()
        for keywords, category in CATEGORY_RULES:
            for kw in keywords:
                if kw in name_upper:
                    return category
    
    # 代码前缀规则
    for prefix, category in CODE_PREFIX_RULES:
        if code.startswith(prefix):
            if prefix == '688':
                # 688科创板：进一步细分
                bio_kws = ['生物', '医药', '药', '医疗', '基因', '细胞', '蛋白', '疫苗', '中药']
                chip_kws = ['半导', '芯片', '集成', '电子', '通信', '光', '微', '电']
                for kw in bio_kws:
                    if kw in name:
                        return '生物医药'
                for kw in chip_kws:
                    if kw in name:
                        return '半导体芯片'
                return '大盘技术面'  # 无法判断归入技术面
            return category
    
    return '大盘技术面'  # 默认归入技术面


def parse_screening_report(report_path: str) -> list:
    """解析筛选报告，提取股票列表"""
    stocks = []
    
    if not os.path.exists(report_path):
        print(f"报告不存在: {report_path}")
        return stocks
    
    with open(report_path, 'r', encoding='utf-8') as f:
        content = f.read()
    
    # 简单split解析 - 跳过表头和分隔行
    lines = content.split('\n')
    for line in lines:
        if not line.startswith('|'):
            continue
        if any(x in line for x in ['序号', '---', '筛选结果', '完整通过']):
            continue
        
        parts = [p.strip() for p in line.split('|')]
        # parts: ['', '1', '601858', '中国科传', '+0.25', '24.400', '23.856', '22.399', '-2.01', '1.06', '72.6', '']
        if len(parts) >= 11 and parts[2].isdigit() and len(parts[2]) == 6:
            try:
                stocks.append({
                    'code': parts[2],
                    'name': parts[3],
                    'change_pct': float(parts[4]) if parts[4] else 0.0,
                    'bias': float(parts[8]) if parts[8] else 0.0,
                    'vol_ratio': float(parts[9]) if parts[9] else 0.0,
                    'trend_strength': float(parts[10]) if parts[10] else 0.0,
                })
            except (ValueError, IndexError):
                continue
    
    return stocks


def get_efinance_name(code: str) -> str:
    """从efinance获取股票名称"""
    try:
        import efinance as ef
        import time, random
        time.sleep(random.uniform(0.3, 0.8))
        df = ef.stock.get_quote_history(code, beg='20260301', end='20260330', klt=101, fqt=1)
        if df is not None and len(df) > 0:
            if '股票名称' in df.columns:
                return str(df.iloc[-1]['股票名称'])
    except:
        pass
    return ''


def add_to_watchlist(stocks: list, source_date: str, dry_run: bool = False):
    """添加股票到自选股列表"""
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    
    added = 0
    skipped = 0
    
    for stock in stocks:
        code = stock['code']
        name = stock['name']
        trend_strength = stock['trend_strength']
        
        # 获取真实名称
        if not name or name == code or len(name) < 2:
            name = get_efinance_name(code)
        
        # 分类
        category = guess_category(code, name)
        
        # 构建原因
        reasons = []
        chg = stock['change_pct']
        if chg > 0:
            reasons.append(f"今日涨{chg:.2f}%")
        elif chg < 0:
            reasons.append(f"今日跌{abs(chg):.2f}%")
        bias = stock['bias']
        if bias < 0:
            reasons.append(f"乖离{bias:.2f}%回踩")
        vr = stock['vol_ratio']
        if vr > 1:
            reasons.append(f"量比{vr:.2f}")
        reasons.append(f"强度{trend_strength:.0f}")
        
        reason = ' | '.join(reasons) if reasons else '技术面筛选'
        
        try:
            cur.execute('''
                INSERT INTO watchlist 
                (code, name, category, source_date, trend_strength, reason, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, datetime('now'))
                ON CONFLICT(code) DO UPDATE SET
                    category = excluded.category,
                    trend_strength = excluded.trend_strength,
                    reason = excluded.reason,
                    source_date = excluded.source_date,
                    updated_at = datetime('now')
            ''', (code, name, category, source_date, trend_strength, reason))
            
            if not dry_run:
                conn.commit()
            added += 1
            
        except Exception as e:
            skipped += 1
    
    conn.close()
    return added, skipped


def show_watchlist():
    """显示当前自选股列表"""
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    
    cur.execute('''
        SELECT w.code, w.name, w.category, w.trend_strength, w.source_date, w.reason
        FROM watchlist w
        ORDER BY w.category, w.trend_strength DESC
    ''')
    
    print()
    print("=" * 70)
    print("当前自选股列表")
    print("=" * 70)
    
    current_cat = None
    for row in cur.fetchall():
        code, name, cat, ts, src_date, reason = row
        if cat != current_cat:
            print(f"\n【{cat}】")
            current_cat = cat
        print(f"  {code} {name:<8} 强度{ts:>5.1f}  来源:{src_date}")
    
    conn.close()
    print()


def main():
    import argparse
    parser = argparse.ArgumentParser(description='从筛选报告导入自选股')
    parser.add_argument('report_date', nargs='?', default=date.today().strftime('%Y%m%d'),
                        help='报告日期，格式YYYYMMDD，默认今天')
    parser.add_argument('--dry-run', action='store_true', help='仅预览不写入')
    parser.add_argument('--list', action='store_true', help='显示当前自选股列表')
    parser.add_argument('--category', help='指定分类，不自动判断')
    args = parser.parse_args()
    
    if args.list:
        show_watchlist()
        return
    
    report_date = args.report_date
    report_path = f"{REPORT_DIR}/screening_{report_date}.md"
    
    print(f"=" * 50)
    print(f"自选股导入工具")
    print(f"=" * 50)
    print(f"报告: {report_path}")
    print(f"日期: {report_date}")
    print(f"模式: {'预览' if args.dry_run else '写入'}")
    print()
    
    # 解析报告
    stocks = parse_screening_report(report_path)
    print(f"从报告解析出 {len(stocks)} 只股票")
    
    if not stocks:
        print("没有找到股票，请确认报告存在且格式正确")
        return
    
    # 预览
    print(f"\n{'预览' if args.dry_run else '导入'}列表:")
    print("-" * 70)
    print(f"{'代码':<8} {'名称':<10} {'分类':<12} {'趋势强度':>8} {'涨跌':>8} {'原因'}")
    print("-" * 70)
    
    for s in stocks[:20]:
        code = s['code']
        name = s['name'] or get_efinance_name(code) or code
        cat = args.category or guess_category(code, name)
        ts = s['trend_strength']
        chg = s['change_pct']
        vr = s['vol_ratio']
        
        reason_parts = []
        if chg > 0:
            reason_parts.append(f"涨{chg:+.2f}%")
        elif chg < 0:
            reason_parts.append(f"跌{chg:+.2f}%")
        if vr > 1:
            reason_parts.append(f"量比{vr:.2f}")
        reason_str = ' '.join(reason_parts) if reason_parts else f"强度{ts:.0f}"
        
        print(f"{code:<8} {name:<10} {cat:<12} {ts:>8.1f} {chg:>+8.2f}% {reason_str}")
    
    if len(stocks) > 20:
        print(f"... 还有 {len(stocks) - 20} 只")
    
    print()
    
    if not args.dry_run:
        added, skipped = add_to_watchlist(stocks, report_date)
        print(f"导入完成: 新增/更新 {added} 只，跳过 {skipped} 只")
        
        # 分类汇总
        conn = sqlite3.connect(DB_PATH)
        cur = conn.cursor()
        cur.execute('''
            SELECT category, COUNT(*) as cnt 
            FROM watchlist 
            WHERE source_date=? 
            GROUP BY category 
            ORDER BY cnt DESC
        ''', (report_date,))
        rows = cur.fetchall()
        if rows:
            print(f"\n本次导入分类汇总:")
            for cat, cnt in rows:
                print(f"  {cat}: {cnt} 只")
        conn.close()
    else:
        print("(dry-run 模式，未写入)")


if __name__ == '__main__':
    main()
