# -*- coding: utf-8 -*-
"""
Analysis Schemas - DSA API v1
"""
from datetime import datetime
from typing import Optional, List, Dict, Any, Union
from pydantic import BaseModel, Field


class AnalyzeRequest(BaseModel):
    """分析请求体"""
    stock_code: Optional[str] = Field(default=None, description="单只股票代码或名称")
    stock_codes: Optional[List[str]] = Field(default=None, description="批量股票代码列表")
    async_mode: bool = Field(default=True, description="true=异步任务队列, false=同步阻塞")
    report_type: str = Field(default="detailed", description="报告类型: detailed/brief")
    stock_name: Optional[str] = Field(default=None, description="股票名称")
    original_query: Optional[str] = Field(default=None, description="原始查询文本")
    selection_source: Optional[str] = Field(default=None, description="来源: import/image/manual")
    force_refresh: bool = Field(default=False, description="强制刷新缓存数据")
    reason: Optional[str] = Field(default=None, description="分析原因/关注点")
    notify: bool = Field(default=True, description="分析完成后发送通知")

    @property
    def stocks(self) -> List[str]:
        result = []
        if self.stock_code:
            result.append(self.stock_code)
        if self.stock_codes:
            result.extend(self.stock_codes)
        return result


class AnalysisResultResponse(BaseModel):
    """同步分析响应"""
    query_id: str
    stock_code: str
    stock_name: Optional[str] = None
    report: Optional[Any] = None
    created_at: Optional[str] = None


class TaskAccepted(BaseModel):
    task_id: str
    status: str = "accepted"
    stock_code: Optional[str] = None
    message: Optional[str] = None


class BatchTaskAcceptedItem(BaseModel):
    task_id: str
    stock_code: Optional[str] = None
    status: str = "pending"
    message: Optional[str] = None


class BatchTaskAcceptedResponse(BaseModel):
    items: List[BatchTaskAcceptedItem]
    duplicates: List[Any] = []


class BatchDuplicateTaskItem(BaseModel):
    stock_code: str
    existing_task_id: str
    message: Optional[str] = None


class DuplicateTaskErrorResponse(BaseModel):
    error: Optional[str] = None
    message: Optional[str] = None
    stock_code: Optional[str] = None
    existing_task_id: Optional[str] = None


class TaskStatus(BaseModel):
    task_id: str
    status: str
    progress: Optional[float] = None
    message: Optional[str] = None


class TaskInfo(BaseModel):
    task_id: str
    stock_code: Optional[str] = None
    stock_name: Optional[str] = None
    status: str
    progress: Optional[float] = None
    message: Optional[str] = None
    report_type: Optional[str] = None
    created_at: Optional[str] = None
    started_at: Optional[str] = None
    completed_at: Optional[str] = None
    error: Optional[str] = None
    original_query: Optional[str] = None
    selection_source: Optional[str] = None


class TaskListResponse(BaseModel):
    total: int
    pending: int
    processing: int
    tasks: List[TaskInfo]
