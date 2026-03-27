# -*- coding: utf-8 -*-
"""Market tools for agent"""
from typing import Dict, Any


def get_market_indices() -> Dict[str, Any]:
    """获取市场指数"""
    from data_provider import DataFetcherManager
    try:
        fm = DataFetcherManager()
        indices = fm.get_market_indices()
        return {"indices": indices}
    except Exception as e:
        return {"error": str(e)}


def get_sector_rankings() -> Dict[str, Any]:
    """分析行业板块"""
    from data_provider import DataFetcherManager
    try:
        fm = DataFetcherManager()
        sectors = fm.get_sector_rankings()
        return {"sectors": sectors}
    except Exception as e:
        return {"error": str(e)}


ALL_MARKET_TOOLS = [
    get_market_indices,
    get_sector_rankings,
]
