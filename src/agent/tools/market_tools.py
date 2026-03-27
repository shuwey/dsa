# -*- coding: utf-8 -*-
"""Market tools for agent"""
from typing import Dict, Any


def get_market_indices(region: str = "cn") -> Dict[str, Any]:
    """获取主要市场指数行情（A股默认cn）"""
    from data_provider import DataFetcherManager
    try:
        fm = DataFetcherManager()
        indices = fm.get_main_indices(region=region)
        return {"indices": indices}
    except Exception as e:
        return {"error": str(e)}


def get_sector_rankings(n: int = 10) -> Dict[str, Any]:
    """获取行业板块涨跌排名"""
    from data_provider import DataFetcherManager
    try:
        fm = DataFetcherManager()
        leaders, laggers = fm.get_sector_rankings(n=n)
        return {"leaders": leaders, "laggers": laggers}
    except Exception as e:
        return {"error": str(e)}


def get_market_stats() -> Dict[str, Any]:
    """获取市场整体统计信息"""
    from data_provider import DataFetcherManager
    try:
        fm = DataFetcherManager()
        stats = fm.get_market_stats()
        return {"market_stats": stats}
    except Exception as e:
        return {"error": str(e)}


ALL_MARKET_TOOLS = [
    get_market_indices,
    get_sector_rankings,
    get_market_stats,
]
