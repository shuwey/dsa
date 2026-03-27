# -*- coding: utf-8 -*-
"""Data tools for agent"""
from typing import Dict, Any, List, Optional


def get_realtime_quote(stock_code: str) -> Dict[str, Any]:
    """获取A股股票的实时行情数据"""
    from data_provider import DataFetcherManager
    fm = DataFetcherManager()
    quote = fm.get_realtime_quote(stock_code)
    if quote is None:
        return {"error": f"无法获取 {stock_code} 的行情数据"}
    return {"stock_code": stock_code, "quote": str(quote)}


def get_daily_history(stock_code: str, days: int = 60) -> Dict[str, Any]:
    """获取A股股票的历史K线数据"""
    from data_provider import DataFetcherManager
    from datetime import datetime, timedelta
    fm = DataFetcherManager()
    end = datetime.now()
    start = end - timedelta(days=days)
    start_str = start.strftime("%Y-%m-%d")
    end_str = end.strftime("%Y-%m-%d")
    result = fm.get_daily_data(stock_code, start_date=start_str, end_date=end_str, days=days)
    if isinstance(result, tuple):
        df = result[0]
    else:
        df = result
    if df is None or df.empty:
        return {"error": f"无法获取 {stock_code} 的历史数据"}
    return {"stock_code": stock_code, "data": df.to_dict()}


def get_chip_distribution(stock_code: str) -> Dict[str, Any]:
    """获取A股股票的筹码分布数据"""
    from data_provider import DataFetcherManager
    fm = DataFetcherManager()
    chips = fm.get_chip_distribution(stock_code)
    if chips is None:
        return {"error": f"无法获取 {stock_code} 的筹码数据"}
    return {"stock_code": stock_code, "chips": chips}


def get_stock_name(stock_code: str) -> Dict[str, Any]:
    """根据股票代码获取股票名称"""
    from data_provider import DataFetcherManager
    fm = DataFetcherManager()
    name = fm.get_stock_name(stock_code)
    if not name:
        return {"error": f"无法获取 {stock_code} 的名称"}
    return {"stock_code": stock_code, "name": name}


def get_belong_boards(stock_code: str) -> Dict[str, Any]:
    """获取股票所属的概念板块"""
    from data_provider import DataFetcherManager
    fm = DataFetcherManager()
    boards = fm.get_belong_boards(stock_code)
    return {"stock_code": stock_code, "boards": boards}


def get_capital_flow(stock_code: str) -> Dict[str, Any]:
    """获取股票的资金流向数据"""
    from data_provider import DataFetcherManager
    fm = DataFetcherManager()
    try:
        flow = fm.get_capital_flow_context(stock_code)
        return {"stock_code": stock_code, "capital_flow": flow}
    except Exception as e:
        return {"stock_code": stock_code, "capital_flow": {}}


def get_fundamental(stock_code: str) -> Dict[str, Any]:
    """获取股票的基本面数据"""
    from data_provider import DataFetcherManager
    fm = DataFetcherManager()
    try:
        ctx = fm.get_fundamental_context(stock_code)
        return {"stock_code": stock_code, "fundamental": ctx}
    except Exception as e:
        return {"stock_code": stock_code, "fundamental": {}}


def get_dragon_tiger(stock_code: str) -> Dict[str, Any]:
    """获取股票龙虎榜数据"""
    from data_provider import DataFetcherManager
    fm = DataFetcherManager()
    try:
        data = fm.get_dragon_tiger_context(stock_code)
        return {"stock_code": stock_code, "dragon_tiger": data}
    except Exception as e:
        return {"stock_code": stock_code, "dragon_tiger": {}}


ALL_DATA_TOOLS = [
    get_realtime_quote,
    get_daily_history,
    get_chip_distribution,
    get_stock_name,
    get_belong_boards,
    get_capital_flow,
    get_fundamental,
    get_dragon_tiger,
]
