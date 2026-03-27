# -*- coding: utf-8 -*-
"""
History Service - DB-backed implementation for DSA
"""
import json
import logging
from datetime import date, datetime
from typing import Any, Dict, List, Optional

from sqlalchemy import and_, desc, func, select

from src.storage import DatabaseManager
from src.report_language import (
    get_sentiment_label,
    get_localized_stock_name,
    localize_operation_advice,
    localize_trend_prediction,
    normalize_report_language,
)

logger = logging.getLogger(__name__)


class MarkdownReportGenerationError(Exception):
    """Raised when markdown report generation fails."""

    def __init__(self, message: str):
        self.message = message
        super().__init__(self.message)


class HistoryService:
    """History service with real DB-backed implementation."""

    def __init__(self, db_manager: DatabaseManager):
        self.db = db_manager

    def get_history_list(
        self,
        stock_code: Optional[str] = None,
        start_date: Optional[str] = None,
        end_date: Optional[str] = None,
        page: int = 1,
        limit: int = 20,
    ) -> Dict[str, Any]:
        """
        List analysis history with pagination and filtering.
        """
        try:
            # Parse dates
            start: Optional[date] = None
            end: Optional[date] = None
            if start_date:
                try:
                    start = datetime.strptime(start_date, "%Y-%m-%d").date()
                except ValueError:
                    pass
            if end_date:
                try:
                    end = datetime.strptime(end_date, "%Y-%m-%d").date()
                except ValueError:
                    pass

            # Calculate offset
            offset = (page - 1) * limit

            # Query DB
            records, total = self.db.get_analysis_history_paginated(
                code=stock_code,
                start_date=start,
                end_date=end,
                offset=offset,
                limit=limit,
            )

            items = []
            for r in records:
                items.append({
                    "id": r.id,
                    "query_id": r.query_id,
                    "stock_code": r.code,
                    "stock_name": r.name,
                    "report_type": r.report_type,
                    "sentiment_score": r.sentiment_score,
                    "operation_advice": r.operation_advice,
                    "trend_prediction": r.trend_prediction,
                    "analysis_summary": r.analysis_summary,
                    "created_at": r.created_at.isoformat() if r.created_at else None,
                })

            return {
                "items": items,
                "total": total,
                "page": page,
                "page_size": limit,
            }

        except Exception as e:
            logger.error(f"get_history_list failed: {e}", exc_info=True)
            return {"items": [], "total": 0, "page": page, "page_size": limit}

    def delete_history_records(self, record_ids: List[int]) -> int:
        """Delete history records by IDs. Returns count deleted."""
        try:
            return self.db.delete_analysis_history_records(record_ids)
        except Exception as e:
            logger.error(f"delete_history_records failed: {e}", exc_info=True)
            return 0

    def resolve_and_get_detail(self, record_id: str) -> Optional[Dict[str, Any]]:
        """
        Get detail by record_id (integer PK) or query_id (string).

        Tries integer PK first, falls back to query_id string lookup.
        """
        try:
            # Try as integer PK first
            try:
                pk = int(record_id)
                record = self.db.get_analysis_history_by_id(pk)
                if record is not None:
                    return self._record_to_detail(record)
            except (ValueError, TypeError):
                pass

            # Fall back to query_id string lookup
            record = self.db.get_latest_analysis_by_query_id(record_id)
            if record is not None:
                return self._record_to_detail(record)

            return None

        except Exception as e:
            logger.error(f"resolve_and_get_detail failed for {record_id}: {e}", exc_info=True)
            return None

    def _record_to_detail(self, record) -> Dict[str, Any]:
        """Convert an AnalysisHistory ORM object to a detail dict."""
        # Parse JSON fields
        raw_result = self._parse_json_field(record.raw_result)
        context_snapshot = self._parse_json_field(record.context_snapshot)
        news_content = record.news_content

        # Parse news content if it's JSON
        if news_content:
            try:
                news_data = json.loads(news_content)
                if isinstance(news_data, dict):
                    news_content = news_data.get("content") or news_data.get("text")
            except (json.JSONDecodeError, TypeError):
                pass

        return {
            "id": record.id,
            "query_id": record.query_id,
            "stock_code": record.code,
            "stock_name": record.name,
            "report_type": record.report_type,
            "report_language": (
                raw_result.get("report_language")
                if isinstance(raw_result, dict)
                else None
            ),
            "sentiment_score": record.sentiment_score,
            "sentiment_label": record.sentiment_score is not None,
            "operation_advice": record.operation_advice,
            "trend_prediction": record.trend_prediction,
            "analysis_summary": record.analysis_summary,
            "news_content": news_content,
            "raw_result": raw_result,
            "context_snapshot": context_snapshot,
            "ideal_buy": record.ideal_buy,
            "secondary_buy": record.secondary_buy,
            "stop_loss": record.stop_loss,
            "take_profit": record.take_profit,
            "created_at": record.created_at.isoformat() if record.created_at else None,
            "model_used": (
                raw_result.get("model_used")
                if isinstance(raw_result, dict)
                else None
            ),
        }

    def _parse_json_field(self, value: Any) -> Any:
        """Parse a JSON string field, returning the dict or original value."""
        if value is None:
            return None
        if isinstance(value, dict):
            return value
        if isinstance(value, str):
            try:
                return json.loads(value)
            except (json.JSONDecodeError, TypeError):
                return None
        return None

    def resolve_and_get_news(
        self, record_id: str, limit: int = 10
    ) -> List[Dict[str, Any]]:
        """
        Get news items associated with a record.

        Resolves record_id to query_id first.
        """
        try:
            # Resolve record_id to query_id
            query_id = None

            # Try as integer PK
            try:
                pk = int(record_id)
                record = self.db.get_analysis_history_by_id(pk)
                if record:
                    query_id = record.query_id
            except (ValueError, TypeError):
                pass

            # Try as query_id string
            if not query_id:
                record = self.db.get_latest_analysis_by_query_id(record_id)
                if record:
                    query_id = record.query_id

            if not query_id:
                return []

            # Get news by query_id
            news_items = self.db.get_news_intel_by_query_id(query_id, limit=limit)

            return [
                {
                    "title": item.title or "",
                    "snippet": item.snippet,
                    "url": item.url or "",
                    "source": item.source,
                    "published_date": (
                        item.published_date.isoformat() if item.published_date else None
                    ),
                }
                for item in news_items
            ]

        except Exception as e:
            logger.error(f"resolve_and_get_news failed for {record_id}: {e}", exc_info=True)
            return []

    def get_markdown_report(self, record_id: str) -> str:
        """
        Generate a Markdown format report from a stored analysis record.
        """
        try:
            detail = self.resolve_and_get_detail(record_id)
            if detail is None:
                raise MarkdownReportGenerationError(
                    f"未找到 id/query_id={record_id} 的分析记录"
                )

            return self._build_markdown(detail)

        except MarkdownReportGenerationError:
            raise
        except Exception as e:
            logger.error(f"get_markdown_report failed for {record_id}: {e}", exc_info=True)
            raise MarkdownReportGenerationError(str(e))

    def _build_markdown(self, detail: Dict[str, Any]) -> str:
        """Build a Markdown report from a detail dict."""
        lang = normalize_report_language(detail.get("report_language"), default="zh")
        labels = self._get_labels(lang)

        stock_code = detail.get("stock_code", "")
        stock_name = get_localized_stock_name(
            detail.get("stock_name"), stock_code, lang
        )
        report_type = detail.get("report_type", "simple")
        created_at = detail.get("created_at", "")
        sentiment_score = detail.get("sentiment_score")
        sentiment_label = (
            get_sentiment_label(sentiment_score, lang)
            if sentiment_score is not None
            else labels["unknown"]
        )
        operation_advice = localize_operation_advice(
            detail.get("operation_advice"), lang
        )
        trend_prediction = localize_trend_prediction(
            detail.get("trend_prediction"), lang
        )
        analysis_summary = detail.get("analysis_summary") or labels["no_data"]

        lines = []

        # Title
        lines.append(f"# {labels['report_title']}")
        lines.append("")
        lines.append(f"**{stock_name}** ({stock_code})")
        lines.append("")

        # Meta info
        meta_items = [
            f"{labels['report_type_label']}: {report_type}",
            f"{labels['generated_at_label']}: {created_at}",
        ]
        lines.append(" | ".join(meta_items))
        lines.append("")

        # Sentiment & advice
        score_str = (
            f"{sentiment_score}/100"
            if sentiment_score is not None
            else labels["unknown"]
        )
        lines.append(f"### {labels['sentiment_summary_label']}")
        lines.append(f"- {labels['score_label']}: {score_str} ({sentiment_label})")
        lines.append(f"- {labels['action_advice_label']}: {operation_advice}")
        lines.append(f"- {labels['trend_label']}: {trend_prediction}")
        lines.append("")

        # Summary
        lines.append(f"### {labels['summary_heading']}")
        lines.append(analysis_summary)
        lines.append("")

        # Battle plan / strategy
        ideal_buy = detail.get("ideal_buy")
        secondary_buy = detail.get("secondary_buy")
        stop_loss = detail.get("stop_loss")
        take_profit = detail.get("take_profit")

        if any(v is not None for v in [ideal_buy, secondary_buy, stop_loss, take_profit]):
            lines.append(f"### {labels['battle_plan_heading']}")
            if ideal_buy is not None:
                lines.append(f"- {labels['ideal_buy_label']}: {ideal_buy}")
            if secondary_buy is not None:
                lines.append(f"- {labels['secondary_buy_label']}: {secondary_buy}")
            if stop_loss is not None:
                lines.append(f"- {labels['stop_loss_label']}: {stop_loss}")
            if take_profit is not None:
                lines.append(f"- {labels['take_profit_label']}: {take_profit}")
            lines.append("")

        # News content
        news_content = detail.get("news_content")
        if news_content:
            lines.append(f"### {labels['latest_news_label']}")
            lines.append(news_content)
            lines.append("")

        # Disclaimer
        lines.append(f"_{labels['not_investment_advice']}_")

        return "\n".join(lines)

    def _get_labels(self, lang: str) -> Dict[str, str]:
        """Get report labels for the given language."""
        from src.report_language import get_report_labels
        base = get_report_labels(lang)
        base.update({
            "unknown": "未知",
            "no_data": "数据缺失",
            "report_type_label": "报告类型",
            "generated_at_label": "生成时间",
            "score_label": "评分",
            "sentiment_summary_label": "舆情摘要",
            "action_advice_label": "操作建议",
            "trend_label": "趋势",
            "summary_heading": "分析摘要",
            "battle_plan_heading": "作战计划",
            "ideal_buy_label": "理想买入点",
            "secondary_buy_label": "次优买入点",
            "stop_loss_label": "止损位",
            "take_profit_label": "目标位",
            "latest_news_label": "最新动态",
            "report_title": "股票分析报告",
            "not_investment_advice": "AI生成，仅供参考，不构成投资建议",
        })
        return base
