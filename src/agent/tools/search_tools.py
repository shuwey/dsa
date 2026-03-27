# -*- coding: utf-8 -*-
"""Search tools for agent"""
from typing import Dict, Any, Optional


def search_stock_news(stock_code: str, limit: int = 10) -> Dict[str, Any]:
    """搜索A股股票的最新新闻"""
    from src.search_service import SearchService
    try:
        svc = SearchService()
        news = svc.search_stock_news(stock_code, limit=limit)
        return {"stock_code": stock_code, "news": news}
    except Exception as e:
        return {"error": str(e)}


def search_comprehensive_intel(
    stock_code: str,
    query: Optional[str] = None
) -> Dict[str, Any]:
    """搜索A股股票的综合情报"""
    from src.search_service import SearchService
    try:
        svc = SearchService()
        q = query or f"{stock_code} 股票 分析"
        results = svc.search(q, stock_code=stock_code)
        return {"stock_code": stock_code, "intel": results}
    except Exception as e:
        return {"error": str(e)}


ALL_SEARCH_TOOLS = [
    search_stock_news,
    search_comprehensive_intel,
]
