# -*- coding: utf-8 -*-
"""Usage endpoint - LLM token usage tracking"""
import logging
from datetime import datetime, timedelta

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel

from api.deps import get_database_manager
from src.storage import DatabaseManager

logger = logging.getLogger(__name__)
router = APIRouter()


class UsageSummaryResponse(BaseModel):
    total_calls: int
    total_tokens: int
    by_call_type: list[dict]
    by_model: list[dict]
    period_start: str
    period_end: str


@router.get("/summary", response_model=UsageSummaryResponse, summary="获取Token使用汇总")
def get_usage_summary(
    days: int = Query(default=7, ge=1, le=90, description="统计天数"),
    db: DatabaseManager = Depends(get_database_manager),
) -> UsageSummaryResponse:
    """Return LLM token usage summary for the past N days."""
    now = datetime.now()
    from_dt = now - timedelta(days=days)
    to_dt = now

    try:
        summary = db.get_llm_usage_summary(from_dt=from_dt, to_dt=to_dt)
        return UsageSummaryResponse(
            total_calls=summary.get("total_calls", 0),
            total_tokens=summary.get("total_tokens", 0),
            by_call_type=summary.get("by_call_type", []),
            by_model=summary.get("by_model", []),
            period_start=from_dt.isoformat(),
            period_end=to_dt.isoformat(),
        )
    except Exception as e:
        logger.error(f"get_usage_summary failed: {e}", exc_info=True)
        return UsageSummaryResponse(
            total_calls=0,
            total_tokens=0,
            by_call_type=[],
            by_model=[],
            period_start=from_dt.isoformat(),
            period_end=to_dt.isoformat(),
        )
