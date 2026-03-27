# -*- coding: utf-8 -*-
"""Stocks endpoint - stock data and analysis"""
import logging
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel

from api.deps import get_database_manager, get_config_dep
from src.storage import DatabaseManager
from src.config import Config

logger = logging.getLogger(__name__)
router = APIRouter()


class StockInfo(BaseModel):
    code: str
    name: Optional[str] = None


class StockListResponse(BaseModel):
    stocks: list[StockInfo]


@router.get("", response_model=StockListResponse, summary="获取自选股列表")
def get_stock_list(config: Config = Depends(get_config_dep)) -> StockListResponse:
    """Return the configured watchlist of stock codes."""
    stocks = [
        StockInfo(code=c, name=None)
        for c in config.stock_list
    ]
    return StockListResponse(stocks=stocks)
