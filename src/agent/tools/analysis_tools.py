# -*- coding: utf-8 -*-
"""Analysis tools for agent - stubs using DataFetcherManager"""
from typing import Dict, Any


def analyze_trend(stock_code: str) -> Dict[str, Any]:
    """分析A股股票的技术趋势（基于均线和成交量）"""
    from data_provider import DataFetcherManager
    from datetime import datetime, timedelta
    fm = DataFetcherManager()
    try:
        # 获取日线数据
        end = datetime.now()
        start = end - timedelta(days=60)
        start_str = start.strftime("%Y-%m-%d")
        end_str = end.strftime("%Y-%m-%d")
        result = fm.get_daily_data(stock_code, start_date=start_str, end_date=end_str, days=60)
        if isinstance(result, tuple):
            df = result[0]
        else:
            df = result
        if df is None or df.empty:
            return {"error": f"无法获取 {stock_code} 的数据"}
        # 简单趋势判断
        latest = df.iloc[-1]
        ma5 = df['close'].rolling(5).mean().iloc[-1]
        ma10 = df['close'].rolling(10).mean().iloc[-1]
        ma20 = df['close'].rolling(20).mean().iloc[-1]
        close = latest['close']
        if ma5 > ma10 > ma20:
            trend = "多头排列（上升趋势）"
        elif ma5 < ma10 < ma20:
            trend = "空头排列（下降趋势）"
        else:
            trend = "震荡整理"
        return {
            "stock_code": stock_code,
            "close": float(close),
            "ma5": float(ma5),
            "ma10": float(ma10),
            "ma20": float(ma20),
            "trend": trend,
        }
    except Exception as e:
        return {"error": str(e)}


def calculate_ma(stock_code: str, periods: str = "5,10,20,60") -> Dict[str, Any]:
    """计算A股股票的均线系统"""
    from data_provider import DataFetcherManager
    from datetime import datetime, timedelta
    fm = DataFetcherManager()
    try:
        period_list = [int(p.strip()) for p in periods.split(",")]
        max_days = max(period_list) * 3
        end = datetime.now()
        start = end - timedelta(days=max_days)
        df = fm.get_daily_data(stock_code, start=start, end=end)
        if df is None or df.empty:
            return {"error": f"无法获取 {stock_code} 的数据"}
        result = {}
        for p in period_list:
            if len(df) >= p:
                result[f"MA{p}"] = round(float(df['close'].rolling(p).mean().iloc[-1]), 2)
        return {"stock_code": stock_code, "ma": result}
    except Exception as e:
        return {"error": str(e)}


def get_volume_analysis(stock_code: str) -> Dict[str, Any]:
    """分析A股股票的量能变化"""
    from data_provider import DataFetcherManager
    from datetime import datetime, timedelta
    fm = DataFetcherManager()
    try:
        end = datetime.now()
        start = end - timedelta(days=20)
        start_str = start.strftime("%Y-%m-%d")
        end_str = end.strftime("%Y-%m-%d")
        result = fm.get_daily_data(stock_code, start_date=start_str, end_date=end_str, days=20)
        if isinstance(result, tuple):
            df = result[0]
        else:
            df = result
        if df is None or df.empty:
            return {"error": f"无法获取 {stock_code} 的数据"}
        avg_vol = df['volume'].rolling(5).mean().iloc[-1]
        today_vol = df['volume'].iloc[-1]
        vol_ratio = float(today_vol / avg_vol) if avg_vol > 0 else 0
        return {
            "stock_code": stock_code,
            "volume_ratio": round(vol_ratio, 2),
            "today_volume": int(today_vol),
            "avg_5day_volume": int(avg_vol),
        }
    except Exception as e:
        return {"error": str(e)}


ALL_ANALYSIS_TOOLS = [
    analyze_trend,
    calculate_ma,
    get_volume_analysis,
]
