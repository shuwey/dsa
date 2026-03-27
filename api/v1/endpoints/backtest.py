# -*- coding: utf-8 -*-
"""Backtest endpoint - backtest results and summary"""
import logging

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from api.deps import get_database_manager, get_config_dep
from src.storage import DatabaseManager
from src.config import Config

logger = logging.getLogger(__name__)
router = APIRouter()


class BacktestSummaryResponse(BaseModel):
    enabled: bool
    message: str


@router.get("/summary", response_model=BacktestSummaryResponse, summary="获取回测汇总")
def get_backtest_summary(
    db: DatabaseManager = Depends(get_database_manager),
    config: Config = Depends(get_config_dep),
) -> BacktestSummaryResponse:
    """Return backtest configuration and a placeholder summary."""
    return BacktestSummaryResponse(
        enabled=config.backtest_enabled,
        message="Backtest summary endpoint - use /results for detailed data",
    )


@router.get("/results", summary="获取回测结果列表")
def get_backtest_results(
    code: str | None = None,
    limit: int = 50,
    db: DatabaseManager = Depends(get_database_manager),
) -> dict:
    """Return backtest results, optionally filtered by stock code."""
    # Placeholder - actual backtest results would require BacktestResult model queries
    return {
        "code": code,
        "results": [],
        "total": 0,
        "message": "Backtest results placeholder - implement with BacktestResult table queries",
    }
