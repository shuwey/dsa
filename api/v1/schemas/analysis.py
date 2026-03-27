# -*- coding: utf-8 -*-
"""
Analysis Schemas - Stub for DSA compatibility
"""
from datetime import datetime
from typing import Optional, List, Dict, Any
from pydantic import BaseModel


class AnalyzeRequest(BaseModel):
    stocks: List[str]
    reason: Optional[str] = None


class AnalysisResultResponse(BaseModel):
    pass  # Stub


class TaskAccepted(BaseModel):
    task_id: str
    status: str = "accepted"


class BatchTaskAcceptedItem(BaseModel):
    stock: str
    task_id: str


class BatchTaskAcceptedResponse(BaseModel):
    items: List[BatchTaskAcceptedItem]
    duplicates: List[str] = []


class BatchDuplicateTaskItem(BaseModel):
    stock: str
    reason: str


class DuplicateTaskErrorResponse(BaseModel):
    duplicates: List[BatchDuplicateTaskItem]


class TaskStatus(BaseModel):
    task_id: str
    status: str
    progress: Optional[float] = None
    message: Optional[str] = None


class TaskInfo(BaseModel):
    task_id: str
    stock: str
    status: str
    created_at: Optional[str] = None


class TaskListResponse(BaseModel):
    tasks: List[TaskInfo]
    total: int
