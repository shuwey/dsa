# -*- coding: utf-8 -*-
"""
History Schemas - Stub for DSA compatibility
"""
from datetime import datetime
from typing import Optional, List, Dict, Any
from pydantic import BaseModel


class ReportMeta(BaseModel):
    stock_code: str
    stock_name: str
    report_date: str
    report_type: str


class ReportStrategy(BaseModel):
    name: str
    signal: Optional[str] = None


class ReportDetails(BaseModel):
    trend: Optional[str] = None
    chips: Optional[str] = None
    operation: Optional[str] = None


class ReportSummary(BaseModel):
    title: str
    signal_level: Optional[str] = None
    score: Optional[float] = None
    strategies: List[ReportStrategy] = []


class AnalysisReport(BaseModel):
    meta: ReportMeta
    summary: ReportSummary
    details: Optional[ReportDetails] = None
    raw_report: Optional[str] = None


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
    page_size: int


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
