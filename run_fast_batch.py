#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
快速股票分析器 - 单轮LLM调用优化版本 v3
=====================================

优化点：
1. 单轮LLM调用：一次prompt完成分析，无需多轮agent对话
2. 并行数据获取：行情+筹码+实时数据并行
3. 高效队列：维护待分析队列文件

使用 DataFetcherManager（EfinanceFetcher + Akshare）确保数据正确
"""
import os
import sys
import time
import json
import sqlite3
import logging
import concurrent.futures
from datetime import datetime
from typing import Dict, Any, List, Optional, Tuple

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s [%(levelname)s] %(message)s',
    handlers=[
        logging.StreamHandler(sys.stdout),
        logging.FileHandler('/tmp/fast_batch.log', mode='a'),
    ]
)
logger = logging.getLogger(__name__)

DB_PATH = os.path.join(os.path.dirname(__file__), 'data/stock_analysis.db')
QUEUE_FILE = '/tmp/fast_pending_stocks.json'
_FM_INSTANCE = None

def _get_fm():
    """获取DataFetcherManager单例（避免重复初始化）"""
    global _FM_INSTANCE
    if _FM_INSTANCE is None:
        from data_provider import DataFetcherManager
        _FM_INSTANCE = DataFetcherManager()
    return _FM_INSTANCE

# ============================================================
# LLM 调用（直连MiniMax-M2.7）
# ============================================================
def call_llm(prompt: str, system_prompt: str = "", max_tokens: int = 4096) -> Tuple[str, Dict]:
    import httpx
    
    api_key = os.getenv('OPENAI_API_KEY', '')
    base_url = os.getenv('OPENAI_BASE_URL', '').rstrip('/')
    model = os.getenv('LITELLM_MODEL', 'openai/MiniMax-M2.7')
    model_name = model.split('/')[-1] if '/' in model else model
    
    messages = []
    if system_prompt:
        messages.append({"role": "system", "content": system_prompt})
    messages.append({"role": "user", "content": prompt})
    
    resp = httpx.post(
        f"{base_url}/chat/completions",
        headers={
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
        },
        json={
            "model": model_name,
            "messages": messages,
            "temperature": 0.3,
            "max_tokens": max_tokens,
        },
        timeout=120.0,
    )
    
    if resp.status_code != 200:
        try:
            data = resp.json()
            msg = data.get('base_resp', {}).get('status_msg', '') or data.get('error', {}).get('message', resp.text[:200])
        except:
            msg = resp.text[:200]
        raise Exception(f"LLM HTTP {resp.status_code}: {msg}")
    
    data = resp.json()
    choices = data.get('choices', [])
    if not choices:
        raise Exception(f"Empty choices")
    
    content = choices[0].get('message', {}).get('content', '')
    usage = data.get('usage', {})
    
    return content, {
        'prompt_tokens': usage.get('prompt_tokens', 0),
        'completion_tokens': usage.get('completion_tokens', 0),
        'total_tokens': usage.get('total_tokens', 0),
    }


# ============================================================
# 数据获取（DataFetcherManager 并行）
# ============================================================
def get_data_for_code(code: str) -> Dict[str, Any]:
    """获取单只股票的全部数据（使用DataFetcherManager）"""
    fm = _get_fm()
    
    result = {'code': code, 'name': fm.get_stock_name(code) or f'股票{code}'}
    
    # 并行获取：日线 + 实时
    with concurrent.futures.ThreadPoolExecutor(max_workers=2) as executor:
        f_daily = executor.submit(_get_daily, fm, code)
        f_realtime = executor.submit(_get_realtime, fm, code)
        f_chip = executor.submit(_get_chip, fm, code)
        
        daily = f_daily.result()
        realtime = f_realtime.result()
        chip = f_chip.result()
    
    result.update(daily)
    result.update(realtime)
    result.update(chip)
    
    return result

def _get_daily(fm, code):
    """获取日线数据（DataFetcherManager返回已处理好的DataFrame）"""
    import pandas as pd
    try:
        df, source = fm.get_daily_data(code, days=60)
        if df is None or df.empty:
            return {}
        
        # DataFetcherManager 返回的 DataFrame 列名：code, date, open, high, low, close, volume, amount, pct_chg, ma5, ma10, ma20, volume_ratio
        # 数据按日期升序排列（最旧在前，最新在后）
        latest = float(df['close'].iloc[-1])
        
        ma5 = float(df['ma5'].iloc[-1]) if pd.notna(df['ma5'].iloc[-1]) else None
        ma10 = float(df['ma10'].iloc[-1]) if pd.notna(df['ma10'].iloc[-1]) else None
        ma20 = float(df['ma20'].iloc[-1]) if pd.notna(df['ma20'].iloc[-1]) else None
        vol_ratio = float(df['volume_ratio'].iloc[-1]) if pd.notna(df['volume_ratio'].iloc[-1]) else None
        
        return {
            'close': latest,
            'ma5': round(ma5, 2) if ma5 else None,
            'ma10': round(ma10, 2) if ma10 else None,
            'ma20': round(ma20, 2) if ma20 else None,
            'volume_ratio': round(vol_ratio, 2) if vol_ratio else None,
        }
    except Exception as e:
        logger.warning(f"日线数据失败 {code}: {e}")
        return {}

def _get_realtime(fm, code):
    """获取实时行情"""
    try:
        quote = fm.get_realtime_quote(code)
        if not quote:
            return {}
        return {
            'realtime_price': float(quote.price),
            'realtime_change_pct': float(quote.change_pct),
            'turnover_rate': float(quote.turnover_rate) if quote.turnover_rate else None,
        }
    except Exception as e:
        return {}

def _get_chip(fm, code):
    """获取筹码分布"""
    try:
        chip = fm.get_chip_distribution(code)
        if not chip:
            return {}
        return {
            'profit_ratio': round(float(chip.profit_ratio), 4) if chip.profit_ratio else None,
            'avg_cost': round(float(chip.avg_cost), 2) if chip.avg_cost else None,
            'concentration_90': round(float(chip.concentration_90), 4) if hasattr(chip, 'concentration_90') and chip.concentration_90 else None,
        }
    except Exception as e:
        return {}


# ============================================================
# Prompt 构建
# ============================================================
SYSTEM_PROMPT = """你是一位专业的A股技术分析师。请根据提供的股票数据，给出专业、简洁、有价值的分析判断。

输出格式（严格JSON，只输出JSON不要其他文字）：
{
  "sentiment_score": 50,
  "trend_prediction": "看多|震荡|看空",
  "operation_advice": "买入|观望|卖出",
  "confidence_level": "高|中|低",
  "analysis_summary": "2-3句话的简洁分析摘要",
  "ideal_buy": 17.50,
  "secondary_buy": null,
  "stop_loss": 16.20,
  "take_profit": 19.00,
  "risk_warning": "主要风险提示"
}

要求：
- sentiment_score: 0-100整数，50中性，>60偏多，<40偏空
- operation_advice: 买入=明确看多，观望=中性或不确定，卖出=明确看空
- 所有价格为小数点后2位
- 分析要具体有依据，不要废话"""

def build_prompt(code: str, data: Dict) -> str:
    name = data.get('name', f'股票{code}')
    
    # 优先用实时价格
    price = data.get('realtime_price') or data.get('close', 0)
    pct = data.get('realtime_change_pct', 0)
    ma5 = data.get('ma5')
    ma10 = data.get('ma10')
    ma20 = data.get('ma20')
    vol_ratio = data.get('volume_ratio')
    profit_ratio = data.get('profit_ratio')
    avg_cost = data.get('avg_cost')
    
    ma5_str = f"{ma5:.2f}" if ma5 else "N/A"
    ma10_str = f"{ma10:.2f}" if ma10 else "N/A"
    ma20_str = f"{ma20:.2f}" if ma20 else "N/A"
    vol_str = f"{vol_ratio:.2f}" if vol_ratio else "N/A"
    pr_str = f"{profit_ratio*100:.1f}%" if profit_ratio else "N/A"
    ac_str = f"{avg_cost:.2f}" if avg_cost else "N/A"
    
    return f"""分析股票：{name}（{code}）

当前行情：
- 现价：{price:.2f}元（{'+' if pct >= 0 else ''}{pct:.2f}%）
- MA5={ma5_str} MA10={ma10_str} MA20={ma20_str}
- 量比：{vol_str}倍
- 换手率：{data.get('turnover_rate', 'N/A')}%

筹码分布：
- 盈利比例：{pr_str}
- 平均成本：{ac_str}元

请输出JSON格式分析结果。"""


# ============================================================
# 结果解析与存储
# ============================================================
def parse_response(text: str) -> Dict:
    import re
    text = text.strip()
    
    for pattern in [
        r'```json\s*(\{[\s\S]*?\})\s*```',
        r'```\s*(\{[\s\S]*?\})\s*```',
        r'(\{[\s\S]*\})',
    ]:
        m = re.search(pattern, text)
        if m:
            try:
                return json.loads(m.group(1))
            except:
                pass
    
    try:
        return json.loads(text)
    except:
        raise ValueError(f"无法解析JSON: {text[:200]}")

def save_result(code: str, name: str, result: Dict, raw: str, usage: Dict) -> bool:
    try:
        conn = sqlite3.connect(DB_PATH)
        cur = conn.cursor()
        cur.execute('''
            INSERT INTO analysis_history 
            (query_id, code, name, report_type, sentiment_score, operation_advice,
             trend_prediction, analysis_summary, raw_result, ideal_buy, secondary_buy,
             stop_loss, take_profit, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        ''', (
            f"fast_v3_{int(time.time()*1000)}",
            code, name, 'fast_v3',
            result.get('sentiment_score', 50),
            result.get('operation_advice', '观望'),
            result.get('trend_prediction', '震荡'),
            result.get('analysis_summary', ''),
            json.dumps({'success': True, **result}, ensure_ascii=False),
            result.get('ideal_buy'),
            result.get('secondary_buy'),
            result.get('stop_loss'),
            result.get('take_profit'),
            datetime.now().strftime('%Y-%m-%d %H:%M:%S.%f'),
        ))
        conn.commit()
        conn.close()
        return True
    except Exception as e:
        logger.error(f"保存失败 {code}: {e}")
        return False


# ============================================================
# 单只股票快速分析
# ============================================================
def analyze_one(code: str) -> Optional[Dict]:
    start = time.time()
    
    # 获取数据
    data = get_data_for_code(code)
    
    if not data.get('close') and not data.get('realtime_price'):
        logger.warning(f"[{code}] 无法获取行情数据，跳过")
        return None
    
    name = data.get('name', f'股票{code}')
    
    # 构建prompt
    prompt = build_prompt(code, data)
    
    # LLM调用
    try:
        response_text, usage = call_llm(prompt, SYSTEM_PROMPT)
    except Exception as e:
        logger.error(f"[{code}] LLM失败: {e}")
        return None
    
    # 解析
    try:
        result = parse_response(response_text)
    except Exception as e:
        logger.error(f"[{code}] 解析失败: {e}")
        return None
    
    # 保存
    save_result(code, name, result, response_text, usage)
    
    elapsed = time.time() - start
    logger.info(f"[{code}] {name} 完成 {elapsed:.1f}s | 评分={result.get('sentiment_score')} 建议={result.get('operation_advice')} 趋势={result.get('trend_prediction')}")
    
    return result


# ============================================================
# 队列管理
# ============================================================
def load_queue() -> List[Tuple[str, str]]:
    if os.path.exists(QUEUE_FILE):
        with open(QUEUE_FILE) as f:
            items = json.load(f)
            return [(x['code'], x['name']) for x in items]
    return []

def save_queue(queue: List[Tuple[str, str]]):
    with open(QUEUE_FILE, 'w') as f:
        json.dump([{'code': c, 'name': n} for c, n in queue], f, ensure_ascii=False)

def build_queue() -> List[Tuple[str, str]]:
    """获取待分析股票列表"""
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    
    cur.execute('''
        SELECT DISTINCT code FROM analysis_history 
        WHERE analysis_summary IS NOT NULL AND analysis_summary != '待补充' 
        AND analysis_summary != '' AND name NOT LIKE '股票%'
    ''')
    done = {row[0] for row in cur.fetchall()}
    conn.close()
    
    # 生成所有可能的A股代码
    all_codes = []
    for prefix in ['600', '601', '603', '688']:
        for i in range(1000):
            code = f'{prefix}{i:03d}'
            if code not in done:
                all_codes.append(code)
    
    pending = [(code, f'股票{code}') for code in all_codes]
    logger.info(f"待分析: {len(pending)} 只")
    save_queue(pending)
    return pending


# ============================================================
# 主入口
# ============================================================
def main():
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument('--codes', type=str, help='指定股票如 600188,603993')
    parser.add_argument('--limit', type=int, default=0, help='限制数量，0=全部')
    parser.add_argument('--resume', action='store_true', help='断点续跑')
    args = parser.parse_args()
    
    # 加载.env
    env_path = os.path.join(os.path.dirname(__file__), '.env')
    if os.path.exists(env_path):
        for line in open(env_path):
            line = line.strip()
            if line and not line.startswith('#') and '=' in line:
                k, v = line.split('=', 1)
                os.environ[k.strip()] = v.strip()
    
    logger.info(f"Model: {os.getenv('LITELLM_MODEL')} | URL: {os.getenv('OPENAI_BASE_URL')}")
    
    if args.codes:
        pending = [(c.strip(), f'股票{c.strip()}') for c in args.codes.split(',')]
    elif args.resume:
        pending = load_queue()
        if not pending:
            logger.warning("队列为空，重新构建...")
            pending = build_queue()
        logger.info(f"断点续跑: {len(pending)} 只")
    else:
        pending = build_queue()
    
    if args.limit > 0:
        pending = pending[:args.limit]
    
    total = len(pending)
    logger.info(f"开始分析 {total} 只")
    
    for i, (code, name) in enumerate(pending):
        logger.info(f"[{i+1}/{total}] {code} {name}...")
        result = analyze_one(code)
        
        # 保存进度
        pending = pending[i+1:]
        save_queue(pending)
        
        if i < total - 1:
            time.sleep(2)
    
    logger.info(f"=== 完成 {total} 只 ===")

if __name__ == '__main__':
    main()
