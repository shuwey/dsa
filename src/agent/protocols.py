# -*- coding: utf-8 -*-
"""
Agent Protocols - Utility functions for agent communication
"""


def normalize_decision_signal(decision: str) -> str:
    """Normalize decision signal to standard format.
    
    Args:
        decision: Raw decision string (e.g., "hold", "buy", "sell")
    
    Returns:
        Normalized decision: "buy", "sell", "hold", "watch"
    """
    if not decision:
        return "hold"
    
    decision = decision.lower().strip()
    
    # Map common variations
    buy_signals = ["buy", "long", "做多", "买入", "做多", "多", "建仓", "加仓"]
    sell_signals = ["sell", "short", "做空", "卖出", "平仓", "清仓", "空"]
    hold_signals = ["hold", "持仓", "持有", "观望"]
    watch_signals = ["watch", "observe", "关注", "等待", "观望"]
    
    if decision in buy_signals:
        return "buy"
    elif decision in sell_signals:
        return "sell"
    elif decision in hold_signals:
        return "hold"
    elif decision in watch_signals:
        return "watch"
    else:
        return "hold"
