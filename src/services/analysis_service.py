# -*- coding: utf-8 -*-
"""
Analysis Service - High-level analysis orchestration
"""
import logging
from typing import Any, Dict, Optional

from src.core.pipeline import StockAnalysisPipeline
from src.enums import ReportType

logger = logging.getLogger(__name__)


class AnalysisService:
    """
    High-level analysis service wrapping StockAnalysisPipeline.

    Provides a simplified interface for the API layer while
    delegating actual analysis to the core pipeline.
    """

    def __init__(self):
        self._pipeline: Optional[StockAnalysisPipeline] = None

    def _get_pipeline(self) -> StockAnalysisPipeline:
        if self._pipeline is None:
            self._pipeline = StockAnalysisPipeline()
        return self._pipeline

    def analyze_stock(
        self,
        stock_code: str,
        report_type: str = "detailed",
        force_refresh: bool = False,
        query_id: str = "",
        send_notification: bool = True,
    ) -> Optional[Dict[str, Any]]:
        """
        Run a full analysis for a single stock.

        Args:
            stock_code: Stock code to analyze
            report_type: Report type (detailed/brief)
            force_refresh: Force refresh cached data
            query_id: Query identifier for tracking
            send_notification: Whether to send notification on completion

        Returns:
            Dict containing stock_code, stock_name, and report data,
            or None if analysis failed.
        """
        try:
            pipeline = self._get_pipeline()
            rt = ReportType.BRIEF if report_type == "brief" else ReportType.FULL

            result = pipeline.analyze_stock(
                code=stock_code,
                report_type=rt,
                query_id=query_id,
            )

            if result is None:
                return None

            # Convert AnalysisResult to dict format expected by API
            return {
                "stock_code": getattr(result, "stock_code", stock_code),
                "stock_name": getattr(result, "stock_name", ""),
                "report": getattr(result, "to_dict", lambda: {result})(),
            }
        except Exception as e:
            logger.error(f"AnalysisService.analyze_stock failed: {e}")
            logger.exception("analysis error details:")
            return None
