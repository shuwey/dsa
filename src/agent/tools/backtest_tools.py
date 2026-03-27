# -*- coding: utf-8 -*-
"""Backtest tools for agent"""
from typing import Dict, Any, Optional


def get_skill_backtest_summary(skill_id: str) -> Dict[str, Any]:
    """获取技能回测概览"""
    from src.storage import get_db
    try:
        db = get_db()
        result = db.get_backtest_summary_by_skill(skill_id)
        return {"skill_id": skill_id, "summary": result}
    except Exception as e:
        return {"error": str(e)}


def get_strategy_backtest_summary(strategy_id: str) -> Dict[str, Any]:
    """获取策略回测概览"""
    from src.storage import get_db
    try:
        db = get_db()
        result = db.get_backtest_summary_by_strategy(strategy_id)
        return {"strategy_id": strategy_id, "summary": result}
    except Exception as e:
        return {"error": str(e)}


def get_stock_backtest_summary(stock_code: str) -> Dict[str, Any]:
    """获取个股回测数据"""
    from src.storage import get_db
    try:
        db = get_db()
        result = db.get_backtest_for_stock(stock_code)
        return {"stock_code": stock_code, "backtest": result}
    except Exception as e:
        return {"error": str(e)}


ALL_BACKTEST_TOOLS = [
    get_skill_backtest_summary,
    get_strategy_backtest_summary,
    get_stock_backtest_summary,
]
