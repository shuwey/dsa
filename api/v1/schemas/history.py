# -*- coding: utf-8 -*-
"""
History Schemas - DSA API v1
"""
from datetime import datetime
from typing import Optional, List, Dict, Any
from pydantic import BaseModel, Field


class ReportMeta(BaseModel):
    query_id: str
    stock_code: str
    stock_name: str
    report_type: str = "detailed"
    report_language: str = "zh"
    created_at: Optional[str] = None
    current_price: Optional[float] = None
    change_pct: Optional[float] = None
    model_used: Optional[str] = None


class ReportSummary(BaseModel):
    analysis_summary: Optional[str] = None
    operation_advice: Optional[str] = None
    trend_prediction: Optional[str] = None
    sentiment_score: Optional[float] = None
    sentiment_label: Optional[str] = None


class ReportStrategy(BaseModel):
    ideal_buy: Optional[Any] = None
    secondary_buy: Optional[Any] = None
    stop_loss: Optional[Any] = None
    take_profit: Optional[Any] = None


class ReportDetails(BaseModel):
    news_content: Optional[str] = None
    raw_result: Optional[Dict[str, Any]] = None
    context_snapshot: Optional[Any] = None
    financial_report: Optional[Dict[str, Any]] = None
    dividend_metrics: Optional[Dict[str, Any]] = None
    belong_boards: Optional[List[Dict[str, Any]]] = None
    sector_rankings: Optional[List[Dict[str, Any]]] = None


class AnalysisReport(BaseModel):
    meta: ReportMeta
    summary: ReportSummary
    strategy: Optional[ReportStrategy] = None
    details: Optional[ReportDetails] = None


# Also used by history endpoint
class HistoryItem(BaseModel):
    id: int
    stock_code: str
    stock_name: str
    report_type: str
    created_at: Optional[str] = None


class HistoryListResponse(BaseModel):
    items: List[HistoryItem]
    total: int
    page: int
    limit: int = 20


class DeleteHistoryRequest(BaseModel):
    ids: List[int]


class DeleteHistoryResponse(BaseModel):
    deleted: int


class NewsIntelItem(BaseModel):
    title: str
    url: Optional[str] = None
    source: Optional[str] = None
    publish_time: Optional[str] = None


class NewsIntelResponse(BaseModel):
    items: List[NewsIntelItem]
    total: int


class MarkdownReportResponse(BaseModel):
    content: str
    stock_code: str
    stock_name: str
