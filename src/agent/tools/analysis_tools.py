# -*- coding: utf-8 -*-
"""Analysis tools for agent"""
from typing import Dict, Any


def analyze_trend(stock_code: str) -> Dict[str, Any]:
    """分析技术趋势"""
    from src.stock_analyzer import StockTrendAnalyzer
    try:
        analyzer = StockTrendAnalyzer()
        result = analyzer.analyze(stock_code)
        return {"stock_code": stock_code, "trend": result}
    except Exception as e:
        return {"error": str(e)}


def calculate_ma(stock_code: str, periods: str = "5,10,20,60") -> Dict[str, Any]:
    """计算均线系统"""
    from src.stock_analyzer import StockTrendAnalyzer
    try:
        analyzer = StockTrendAnalyzer()
        period_list = [int(p.strip()) for p in periods.split(",")]
        result = analyzer.calculate_ma(stock_code, period_list)
        return {"stock_code": stock_code, "ma": result}
    except Exception as e:
        return {"error": str(e)}


def get_volume_analysis(stock_code: str) -> Dict[str, Any]:
    """分析量能变化"""
    from src.stock_analyzer import StockTrendAnalyzer
    try:
        analyzer = StockTrendAnalyzer()
        result = analyzer.analyze_volume(stock_code)
        return {"stock_code": stock_code, "volume": result}
    except Exception as e:
        return {"error": str(e)}


def analyze_pattern(stock_code: str) -> Dict[str, Any]:
    """识别K线形态"""
    from src.stock_analyzer import StockTrendAnalyzer
    try:
        analyzer = StockTrendAnalyzer()
        result = analyzer.recognize_pattern(stock_code)
        return {"stock_code": stock_code, "pattern": result}
    except Exception as e:
        return {"error": str(e)}


ALL_ANALYSIS_TOOLS = [
    analyze_trend,
    calculate_ma,
    get_volume_analysis,
    analyze_pattern,
]
