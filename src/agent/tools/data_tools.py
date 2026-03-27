# -*- coding: utf-8 -*-
"""Data tools for agent"""
from typing import Optional, Dict, Any


def _get_fetcher_manager():
    from data_provider import DataFetcherManager
    return DataFetcherManager()


def get_realtime_quote(stock_code: str) -> Dict[str, Any]:
    """获取实时行情"""
    fm = _get_fetcher_manager()
    quote = fm.get_realtime_quote(stock_code)
    if quote is None:
        return {"error": f"无法获取 {stock_code} 的行情数据"}
    return {"stock_code": stock_code, "quote": quote}


def get_daily_history(stock_code: str, days: int = 60) -> Dict[str, Any]:
    """获取历史K线"""
    fm = _get_fetcher_manager()
    df = fm.get_daily_history(stock_code, days=days)
    if df is None or df.empty:
        return {"error": f"无法获取 {stock_code} 的历史数据"}
    return {"stock_code": stock_code, "data": df.to_dict()}


def get_chip_distribution(stock_code: str) -> Dict[str, Any]:
    """获取筹码分布"""
    fm = _get_fetcher_manager()
    chips = fm.get_chip_distribution(stock_code)
    if chips is None:
        return {"error": f"无法获取 {stock_code} 的筹码数据"}
    return {"stock_code": stock_code, "chips": chips}


def get_stock_info(stock_code: str) -> Dict[str, Any]:
    """获取股票基本信息"""
    fm = _get_fetcher_manager()
    info = fm.get_stock_info(stock_code)
    if info is None:
        return {"error": f"无法获取 {stock_code} 的基本信息"}
    return {"stock_code": stock_code, "info": info}


def get_analysis_context(stock_code: str) -> Dict[str, Any]:
    """获取分析上下文（市场概览）"""
    from src.market_context import MarketContext
    try:
        ctx = MarketContext()
        return ctx.get_context_for_stock(stock_code)
    except Exception as e:
        return {"error": str(e)}


ALL_DATA_TOOLS = [
    get_realtime_quote,
    get_daily_history,
    get_chip_distribution,
    get_stock_info,
    get_analysis_context,
]
