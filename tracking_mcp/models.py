from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional


@dataclass
class TrackingEvent:
    time: Optional[str]
    status: str
    detail: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        return {
            "time": self.time,
            "status": self.status,
            "detail": self.detail,
        }


@dataclass
class LatestTracking:
    time: Optional[str]
    status: str
    detail: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        return {
            "time": self.time,
            "status": self.status,
            "detail": self.detail,
        }


@dataclass
class QueryError:
    code: str
    detail: str
    exception_type: Optional[str] = None
    debug_dir: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        return {
            "code": self.code,
            "detail": self.detail,
            "exception_type": self.exception_type,
            "debug_dir": self.debug_dir,
        }


@dataclass
class DebugInfo:
    screenshot_path: Optional[str] = None
    snippet_path: Optional[str] = None
    meta_path: Optional[str] = None
    final_url: Optional[str] = None
    page_title: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        return {
            "screenshot_path": self.screenshot_path,
            "snippet_path": self.snippet_path,
            "meta_path": self.meta_path,
            "final_url": self.final_url,
            "page_title": self.page_title,
        }


@dataclass
class TrackingQueryResult:
    ok: bool
    status: str
    source: str
    tracking_no: str
    carrier: Optional[str]
    latest: Optional[LatestTracking]
    timeline: List[TrackingEvent] = field(default_factory=list)
    raw_snippet: str = ""
    message: str = ""
    error: Optional[QueryError] = None
    debug: Optional[DebugInfo] = None

    def to_dict(self) -> Dict[str, Any]:
        return {
            "ok": self.ok,
            "status": self.status,
            "source": self.source,
            "tracking_no": self.tracking_no,
            "carrier": self.carrier,
            "latest": None if self.latest is None else self.latest.to_dict(),
            "timeline": [item.to_dict() for item in self.timeline],
            "raw_snippet": self.raw_snippet,
            "message": self.message,
            "error": None if self.error is None else self.error.to_dict(),
            "debug": None if self.debug is None else self.debug.to_dict(),
        }


@dataclass
class BaiduPageSnapshot:
    tracking_no: str
    final_url: str
    page_title: str
    visible_text: str
    screenshot_bytes: Optional[bytes] = None

