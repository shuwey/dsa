# -*- coding: utf-8 -*-
"""
Bot Message Model - Stub for DSA compatibility

This module provides a minimal BotMessage model to satisfy
import dependencies in notification.py and pipeline.py
"""
from typing import Optional, Dict, Any


class BotMessage:
    """Minimal bot message model for notification system."""

    def __init__(
        self,
        raw_data: Optional[Dict[str, Any]] = None,
        platform: str = "",
        chat_id: str = "",
    ):
        self.raw_data = raw_data or {}
        self.platform = platform
        self.chat_id = chat_id
