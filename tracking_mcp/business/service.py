from __future__ import annotations

import copy
import traceback
from logging import Logger
from pathlib import Path
from typing import Optional

from tracking_mcp.business.baidu_client import BaiduFetchError, BaiduTrackingClient
from tracking_mcp.business.parser import parse_baidu_tracking
from tracking_mcp.business.text_utils import build_raw_snippet
from tracking_mcp.business.validation import normalize_tracking_no, validate_tracking_no
from tracking_mcp.cache import TTLCache
from tracking_mcp.config import Settings
from tracking_mcp.debug_artifacts import DebugArtifactManager
from tracking_mcp.models import DebugInfo, QueryError, TrackingQueryResult


class TrackingQueryService:
    """查询编排层，负责校验、缓存、抓取、解析和失败调试信息整理。"""

    def __init__(
        self,
        settings: Settings,
        logger: Logger,
        cache: TTLCache[TrackingQueryResult],
        baidu_client: BaiduTrackingClient,
        debug_manager: DebugArtifactManager,
    ) -> None:
        self.settings = settings
        self.logger = logger
        self.cache = cache
        self.baidu_client = baidu_client
        self.debug_manager = debug_manager

    async def query_tracking(self, tracking_no: str) -> TrackingQueryResult:
        normalized_tracking_no = normalize_tracking_no(tracking_no)
        is_valid, validation_message = validate_tracking_no(normalized_tracking_no)

        if not is_valid:
            self.logger.info(
                "单号校验失败，tracking_no=%s, message=%s",
                normalized_tracking_no,
                validation_message,
            )
            return TrackingQueryResult(
                ok=False,
                status="invalid_tracking_no",
                source=self.settings.source,
                tracking_no=normalized_tracking_no,
                carrier=None,
                latest=None,
                timeline=[],
                raw_snippet="",
                message=validation_message,
                error=QueryError(
                    code="INVALID_TRACKING_NO",
                    detail=validation_message,
                ),
            )

        cached_result = self.cache.get(normalized_tracking_no)
        if cached_result is not None:
            result = copy.deepcopy(cached_result)
            result.message = "命中缓存，返回最近一次查询结果。"
            self.logger.info(
                "命中缓存，tracking_no=%s, status=%s, carrier=%s",
                normalized_tracking_no,
                result.status,
                result.carrier,
            )
            return result

        try:
            snapshot = await self.baidu_client.fetch_snapshot(normalized_tracking_no)
        except BaiduFetchError as exc:
            self.logger.exception("百度页面访问失败，tracking_no=%s", normalized_tracking_no)
            result = self._build_fetch_failure_result(normalized_tracking_no, exc)
            self.cache.set(normalized_tracking_no, copy.deepcopy(result))
            return result
        except Exception as exc:  # pragma: no cover - 防御性逻辑
            self.logger.exception("查询流程发生未预期异常，tracking_no=%s", normalized_tracking_no)
            raw_snippet = ""
            debug = self.debug_manager.save_failure(
                tracking_no=normalized_tracking_no,
                reason="unexpected_exception",
                raw_snippet=raw_snippet,
                extra={
                    "exception_type": type(exc).__name__,
                    "traceback": traceback.format_exc(),
                },
            )
            result = TrackingQueryResult(
                ok=False,
                status="unexpected_error",
                source=self.settings.source,
                tracking_no=normalized_tracking_no,
                carrier=None,
                latest=None,
                timeline=[],
                raw_snippet=raw_snippet,
                message="查询过程中发生未预期异常。",
                error=QueryError(
                    code="UNEXPECTED_ERROR",
                    detail=str(exc),
                    exception_type=type(exc).__name__,
                    debug_dir=self._debug_dir_from_info(debug),
                ),
                debug=debug,
            )
            self.cache.set(normalized_tracking_no, copy.deepcopy(result))
            return result

        result = parse_baidu_tracking(
            text=snapshot.visible_text,
            tracking_no=normalized_tracking_no,
            source=self.settings.source,
            timeline_limit=self.settings.timeline_limit,
            raw_snippet_limit=self.settings.raw_snippet_limit,
        )
        result.debug = DebugInfo(
            final_url=snapshot.final_url,
            page_title=snapshot.page_title,
        )

        if result.ok:
            self.logger.info(
                "查询成功，tracking_no=%s, carrier=%s, latest_time=%s, latest_status=%s, timeline_count=%s",
                normalized_tracking_no,
                result.carrier,
                None if result.latest is None else result.latest.time,
                None if result.latest is None else result.latest.status,
                len(result.timeline),
            )
            self.cache.set(normalized_tracking_no, copy.deepcopy(result))
            return result

        self.logger.warning(
            "查询未能稳定解析，tracking_no=%s, status=%s, carrier=%s, latest=%s",
            normalized_tracking_no,
            result.status,
            result.carrier,
            None if result.latest is None else result.latest.status,
        )
        debug = self.debug_manager.save_failure(
            tracking_no=normalized_tracking_no,
            reason=result.status,
            raw_snippet=result.raw_snippet,
            screenshot_bytes=snapshot.screenshot_bytes,
            extra={
                "final_url": snapshot.final_url,
                "page_title": snapshot.page_title,
            },
        )
        result.error = QueryError(
            code=self._status_to_error_code(result.status),
            detail=result.message,
            debug_dir=self._debug_dir_from_info(debug),
        )
        result.debug = DebugInfo(
            screenshot_path=debug.screenshot_path,
            snippet_path=debug.snippet_path,
            meta_path=debug.meta_path,
            final_url=snapshot.final_url,
            page_title=snapshot.page_title,
        )
        self.cache.set(normalized_tracking_no, copy.deepcopy(result))
        return result

    def _build_fetch_failure_result(
        self,
        tracking_no: str,
        exc: BaiduFetchError,
    ) -> TrackingQueryResult:
        snapshot = exc.snapshot
        raw_text = "" if snapshot is None else snapshot.visible_text
        raw_snippet = build_raw_snippet(raw_text, self.settings.raw_snippet_limit)
        debug = self.debug_manager.save_failure(
            tracking_no=tracking_no,
            reason="fetch_failed",
            raw_snippet=raw_snippet,
            screenshot_bytes=None if snapshot is None else snapshot.screenshot_bytes,
            extra={
                "final_url": None if snapshot is None else snapshot.final_url,
                "page_title": None if snapshot is None else snapshot.page_title,
                "exception_type": None if exc.original_exc is None else type(exc.original_exc).__name__,
                "traceback": traceback.format_exc(),
            },
        )
        return TrackingQueryResult(
            ok=False,
            status="fetch_failed",
            source=self.settings.source,
            tracking_no=tracking_no,
            carrier=None,
            latest=None,
            timeline=[],
            raw_snippet=raw_snippet,
            message=str(exc),
            error=QueryError(
                code="FETCH_FAILED",
                detail=str(exc),
                exception_type=None if exc.original_exc is None else type(exc.original_exc).__name__,
                debug_dir=self._debug_dir_from_info(debug),
            ),
            debug=DebugInfo(
                screenshot_path=debug.screenshot_path,
                snippet_path=debug.snippet_path,
                meta_path=debug.meta_path,
                final_url=None if snapshot is None else snapshot.final_url,
                page_title=None if snapshot is None else snapshot.page_title,
            ),
        )

    def _status_to_error_code(self, status: str) -> str:
        mapping = {
            "blocked": "PAGE_BLOCKED",
            "empty_page": "EMPTY_PAGE",
            "parse_failed": "PARSE_FAILED",
        }
        return mapping.get(status, "QUERY_FAILED")

    def _debug_dir_from_info(self, debug: DebugInfo) -> Optional[str]:
        reference = debug.meta_path or debug.screenshot_path or debug.snippet_path
        if not reference:
            return None
        return str(Path(reference).parent)
