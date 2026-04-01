# -*- coding: utf-8 -*-
"""
===================================
TencentFetcher - 腾讯财经数据源
===================================

数据来源：腾讯财经
特点：K线数据可访问（东财被屏蔽时备选）

腾讯K线接口：web.ifzq.gtimg.cn（可访问）
腾讯实时接口：qt.gtimg.cn（可访问）

注意：腾讯K线接口返回的数据格式较为特殊，需要特殊处理
"""

import logging
import random
import re
import time
from datetime import datetime
from typing import Optional, List, Dict, Any

import pandas as pd
import requests

from .base import BaseFetcher, DataFetchError, normalize_stock_code
from .realtime_types import (
    UnifiedRealtimeQuote, RealtimeSource,
    get_realtime_circuit_breaker,
    safe_float, safe_int
)

logger = logging.getLogger(__name__)

# 腾讯接口地址
TENCENT_KLINE_ENDPOINT = "web.ifzq.gtimg.cn"
TENCENT_REALTIME_ENDPOINT = "qt.gtimg.cn"

# 指数代码列表（需要用 sh 前缀）
INDEX_CODES = {
    '000001',  # 上证指数
    '399001',  # 深证成指
    '399006',  # 创业板指
    '000300',  # 沪深300
    '000016',  # 上证50
    '000010',  # 上证180
    '000009',  # 上证380
    '000002',  # A股指数
}

USER_AGENTS = [
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:109.0) Gecko/20100101 Firefox/121.0",
]


def _to_tx_symbol(code: str) -> str:
    """将标准股票代码转换为腾讯股票代码前缀"""
    code = normalize_stock_code(code)
    # 指数用 sh 前缀
    if code in INDEX_CODES:
        return f'sh{code}'
    if code.startswith('6'):
        return f'sh{code}'
    elif code.startswith(('0', '3')):
        return f'sz{code}'
    elif code.startswith(('4', '8')):
        return f'bj{code}'
    return code


def _to_tx_symbol_for_kline(code: str) -> str:
    """将标准股票代码转换为腾讯K线接口所需的代码格式
    
    指数（000001等）需要用 sh 前缀
    """
    return _to_tx_symbol(code)


class TencentFetcher(BaseFetcher):
    """
    腾讯财经数据源
    
    用于获取A股K线数据（东财不可用时的备选）
    """
    
    name: str = "TencentFetcher"
    priority: int = 1  # 与EfinanceFetcher同优先级，故障时备用
    
    def _fetch_raw_data(self, stock_code: str, start_date: str, end_date: str) -> pd.DataFrame:
        """
        通过腾讯财经获取K线数据
        
        接口：https://web.ifzq.gtimg.cn/appstock/app/fqkline/get?param={code},{period},,,,{count},fqk
        """
        symbol = _to_tx_symbol_for_kline(stock_code)
        
        # 计算需要获取的天数（按交易日估算）
        try:
            start_dt = datetime.strptime(start_date, '%Y-%m-%d')
            end_dt = datetime.strptime(end_date, '%Y-%m-%d')
            days = max(1, (end_dt - start_dt).days)
        except Exception:
            days = 30
        
        # 日K线
        url = f"https://{TENCENT_KLINE_ENDPOINT}/appstock/app/fqkline/get"
        params = {
            'param': f'{symbol},day,,,{days},fqk'
        }
        
        headers = {
            'Referer': 'http://finance.qq.com',
            'User-Agent': random.choice(USER_AGENTS)
        }
        
        logger.info(f"[腾讯K线] 获取 {stock_code} ({symbol}) 日线数据，天数={days}")
        
        try:
            response = requests.get(url, params=params, headers=headers, timeout=15)
            response.raise_for_status()
            
            # 腾讯返回格式：var kline_dayfqk={...}
            text = response.text
            # 去掉变量名前缀
            if '=' in text:
                text = text.split('=', 1)[1]
            
            import json
            data = json.loads(text)
            
            # 提取日K线数据
            day_data = data.get('data', {}).get(symbol, {}).get('day', [])
            
            if not day_data:
                raise DataFetchError(f"[腾讯K线] {stock_code} 无日线数据")
            
            # 转换为DataFrame
            columns = ['date', 'open', 'close', 'high', 'low', 'volume']
            df = pd.DataFrame(day_data, columns=columns)
            
            return df
            
        except requests.exceptions.RequestException as e:
            logger.warning(f"[腾讯K线] {stock_code} 请求失败: {e}")
            raise DataFetchError(f"[腾讯K线] 请求失败: {e}")
        except json.JSONDecodeError as e:
            logger.warning(f"[腾讯K线] {stock_code} JSON解析失败: {e}")
            raise DataFetchError(f"[腾讯K线] JSON解析失败: {e}")
    
    def _normalize_data(self, df: pd.DataFrame, stock_code: str) -> pd.DataFrame:
        """
        标准化数据列名
        腾讯数据格式：['date', 'open', 'close', 'high', 'low', 'volume']
        目标格式：['date', 'open', 'high', 'low', 'close', 'volume', 'amount', 'pct_chg']
        """
        df = df.copy()
        
        # 确保列顺序正确（腾讯是：date, open, close, high, low, volume）
        df.columns = ['date', 'open', 'close', 'high', 'low', 'volume']
        
        # 转换数值列
        for col in ['open', 'close', 'high', 'low', 'volume']:
            df[col] = pd.to_numeric(df[col], errors='coerce')
        
        # 计算涨跌幅
        df['pct_chg'] = df['close'].pct_change() * 100
        df['pct_chg'] = df['pct_chg'].fillna(0)
        
        # amount 用 volume * close 估算（腾讯数据无amount字段）
        df['amount'] = df['volume'] * df['close']
        
        # 添加标准列
        df['date'] = pd.to_datetime(df['date'])
        
        return df[['date', 'open', 'high', 'low', 'close', 'volume', 'amount', 'pct_chg']]
    
    def get_realtime_quote(self, stock_code: str) -> Optional[UnifiedRealtimeQuote]:
        """
        获取实时行情（腾讯财经接口）
        
        接口：http://qt.gtimg.cn/q={symbol}
        """
        circuit_breaker = get_realtime_circuit_breaker()
        source_key = "tencent_realtime"
        symbol = _to_tx_symbol(stock_code)
        url = f"http://{TENCENT_REALTIME_ENDPOINT}/q={symbol}"
        
        try:
            headers = {
                'Referer': 'http://finance.qq.com',
                'User-Agent': random.choice(USER_AGENTS)
            }
            
            response = requests.get(url, headers=headers, timeout=10)
            response.encoding = 'gbk'
            
            if response.status_code != 200:
                circuit_breaker.record_failure(source_key, f"HTTP {response.status_code}")
                return None
            
            text = response.text.strip()
            if '=""' in text or not text:
                circuit_breaker.record_failure(source_key, "empty response")
                return None
            
            # 解析腾讯数据格式
            # v_sh600519="1~平安银行~000001~18.99~19.10~18.95~19.05~299098~18600~..."
            match = re.search(r'="([^"]+)"', text)
            if not match:
                circuit_breaker.record_failure(source_key, "malformed payload")
                return None
            
            fields = match.group(1).split('~')
            if len(fields) < 32:
                circuit_breaker.record_failure(source_key, f"insufficient fields: {len(fields)}")
                return None
            
            # 字段说明（平安银行示例）：
            # 0: 未知  1: 名称  2: 代码  3: 当前价  4: 昨收  5: 开盘  6: 成交量(手)  7: 外盘  8: 内盘
            # 9: 涨跌额  10: 涨跌幅  11: 最高  12: 最低  13: 成交额（元）
            name = fields[1] if fields[1] else stock_code
            price = safe_float(fields[3], 0)
            pre_close = safe_float(fields[4], 0)
            open_price = safe_float(fields[5], 0)
            volume = safe_int(fields[6], 0) * 100  # 转换为股数
            amount = safe_float(fields[37], 0) if len(fields) > 37 else 0  # 成交额
            change_amount = safe_float(fields[9], 0)
            change_pct = safe_float(fields[10], 0)
            high = safe_float(fields[11], 0)
            low = safe_float(fields[12], 0)
            
            quote = UnifiedRealtimeQuote(
                code=stock_code,
                name=name,
                source=RealtimeSource.TENCENT,
                price=price,
                change_pct=change_pct,
                change_amount=change_amount,
                volume=volume,
                amount=amount,
                open_price=open_price,
                high=high,
                low=low,
                pre_close=pre_close,
            )
            
            circuit_breaker.record_success(source_key)
            logger.info(f"[腾讯实时] {stock_code} {name} 获取成功: {price} ({change_pct:+.2f}%)")
            return quote
            
        except Exception as e:
            logger.warning(f"[腾讯实时] {stock_code} 获取失败: {e}")
            circuit_breaker.record_failure(source_key, str(e))
            return None
