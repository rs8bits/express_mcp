from __future__ import annotations

import re
from typing import Dict, List, Optional, Sequence, Tuple

from tracking_mcp.business.text_utils import build_raw_snippet, detect_challenge_text, split_visible_lines
from tracking_mcp.models import LatestTracking, TrackingEvent, TrackingQueryResult

CARRIER_ALIASES: Dict[str, Tuple[str, ...]] = {
    "顺丰速运": ("顺丰速运", "顺丰", "SF Express", "SF"),
    "中通快递": ("中通快递", "中通"),
    "圆通速递": ("圆通速递", "圆通"),
    "韵达快递": ("韵达快递", "韵达"),
    "申通快递": ("申通快递", "申通"),
    "京东物流": ("京东物流", "京东快递", "京东"),
    "中国邮政 EMS": ("EMS", "邮政 EMS", "中国邮政", "邮政快递"),
    "极兔速递": ("极兔速递", "极兔"),
    "德邦快递": ("德邦快递", "德邦"),
    "百世快递": ("百世快递", "百世"),
    "菜鸟速递": ("菜鸟速递", "菜鸟"),
    "丰网速运": ("丰网速运", "丰网"),
}

STATUS_KEYWORDS = [
    "已签收",
    "派送中",
    "派件中",
    "正在派件",
    "正在为您派件",
    "运输中",
    "在途",
    "已揽收",
    "已收件",
    "已发出",
    "转运中",
    "到达",
    "离开",
    "发往",
    "疑难件",
    "妥投",
    "待取件",
    "代签收",
]

TIME_PATTERN = re.compile(
    r"(?P<time>"
    r"(?:20\d{2}[./年-]\d{1,2}[./月-]\d{1,2}(?:日)?(?:\s+(?:上午|下午|中午|凌晨)?)?\s*\d{1,2}:\d{2}(?::\d{2})?)"
    r"|"
    r"(?:\d{1,2}[./月-]\d{1,2}(?:日)?(?:\s+(?:上午|下午|中午|凌晨)?)?\s*\d{1,2}:\d{2}(?::\d{2})?)"
    r")"
)

TIME_ONLY_MARKERS = {"最新", "物流", "轨迹", "最近", "更新时间"}


def parse_baidu_tracking(
    text: str,
    tracking_no: str,
    source: str,
    timeline_limit: int = 5,
    raw_snippet_limit: int = 4000,
) -> TrackingQueryResult:
    """从百度搜索页可见文本中提取物流摘要。"""

    raw_snippet = build_raw_snippet(text, raw_snippet_limit)
    lines = split_visible_lines(text)

    if not lines:
        return TrackingQueryResult(
            ok=False,
            status="empty_page",
            source=source,
            tracking_no=tracking_no,
            carrier=None,
            latest=None,
            timeline=[],
            raw_snippet=raw_snippet,
            message="页面没有提取到可见文本。",
            error=None,
        )

    if detect_challenge_text(text):
        return TrackingQueryResult(
            ok=False,
            status="blocked",
            source=source,
            tracking_no=tracking_no,
            carrier=None,
            latest=None,
            timeline=[],
            raw_snippet=raw_snippet,
            message="百度页面疑似返回了验证页或异常页，已停止解析。",
            error=None,
        )

    carrier = extract_carrier(lines)
    timeline = extract_timeline(lines, limit=timeline_limit)
    latest = build_latest(timeline, lines)

    if latest is None and carrier is None:
        return TrackingQueryResult(
            ok=False,
            status="parse_failed",
            source=source,
            tracking_no=tracking_no,
            carrier=None,
            latest=None,
            timeline=[],
            raw_snippet=raw_snippet,
            message="未能从百度页面中稳定提取到物流摘要。",
            error=None,
        )

    status = "success" if latest is not None and len(timeline) > 0 else "partial"
    message = (
        "已提取到百度页中的物流摘要信息。"
        if status == "success"
        else "已提取到部分物流信息，但结果可能不完整。"
    )

    return TrackingQueryResult(
        ok=True,
        status=status,
        source=source,
        tracking_no=tracking_no,
        carrier=carrier,
        latest=latest,
        timeline=timeline,
        raw_snippet=raw_snippet,
        message=message,
        error=None,
    )


def extract_carrier(lines: Sequence[str]) -> Optional[str]:
    """从文本中尽量识别快递公司。"""

    scored: List[Tuple[int, str]] = []
    for canonical_name, aliases in CARRIER_ALIASES.items():
        for alias in aliases:
            for line in lines:
                if alias in line:
                    score = 1
                    if "快递" in line or "物流" in line or "承运" in line:
                        score += 2
                    if "公司" in line or "官方" in line:
                        score += 1
                    scored.append((score, canonical_name))
    if not scored:
        return None
    scored.sort(key=lambda item: item[0], reverse=True)
    return scored[0][1]


def extract_timeline(lines: Sequence[str], limit: int) -> List[TrackingEvent]:
    """提取最近几条时间线。"""

    timeline: List[TrackingEvent] = []
    seen = set()

    for index, line in enumerate(lines):
        event = _parse_timeline_line(line)
        if event is None:
            event = _parse_time_then_next_status(line, lines, index)

        if event is None:
            continue

        key = (event.time, event.status, event.detail)
        if key in seen:
            continue
        seen.add(key)
        timeline.append(event)
        if len(timeline) >= limit:
            break

    return timeline


def build_latest(
    timeline: Sequence[TrackingEvent],
    lines: Sequence[str],
) -> Optional[LatestTracking]:
    """构造最新状态字段。"""

    if timeline:
        first = timeline[0]
        return LatestTracking(
            time=first.time,
            status=first.status,
            detail=first.detail,
        )

    for line in lines:
        if _looks_like_status_line(line):
            time_text = _extract_time(line)
            status_text = line
            if time_text:
                suffix = line.split(time_text, 1)[1].strip(" ：:|-")
                status_text = suffix or line
            status, detail = _split_status_and_detail(status_text)
            return LatestTracking(
                time=_normalize_time(time_text) if time_text else None,
                status=status,
                detail=detail,
            )
    return None


def _parse_timeline_line(line: str) -> Optional[TrackingEvent]:
    time_text = _extract_time(line)
    if not time_text:
        return None

    suffix = line.split(time_text, 1)[1].strip(" ：:|-")
    if not suffix:
        return None
    if not _looks_like_status_line(suffix):
        return None

    status, detail = _split_status_and_detail(suffix)
    return TrackingEvent(
        time=_normalize_time(time_text),
        status=status,
        detail=detail,
    )


def _parse_time_then_next_status(
    line: str,
    lines: Sequence[str],
    index: int,
) -> Optional[TrackingEvent]:
    time_text = _extract_time(line)
    if not time_text or index + 1 >= len(lines):
        return None

    suffix = line.split(time_text, 1)[1].strip(" ：:|-")
    if suffix and suffix not in TIME_ONLY_MARKERS and _looks_like_status_line(suffix):
        status, detail = _split_status_and_detail(suffix)
        return TrackingEvent(
            time=_normalize_time(time_text),
            status=status,
            detail=detail,
        )

    if suffix and suffix not in TIME_ONLY_MARKERS:
        return None

    candidate_status = lines[index + 1]
    if not _looks_like_status_line(candidate_status):
        return None

    status, detail = _split_status_and_detail(candidate_status)
    return TrackingEvent(
        time=_normalize_time(time_text),
        status=status,
        detail=detail,
    )


def _extract_time(line: str) -> Optional[str]:
    match = TIME_PATTERN.search(line)
    if match is None:
        return None
    return match.group("time")


def _normalize_time(time_text: str) -> str:
    normalized = time_text.strip()
    normalized = normalized.replace("年", "-").replace("月", "-").replace("日", "")
    normalized = normalized.replace("/", "-").replace(".", "-")
    normalized = re.sub(r"\s+", " ", normalized)
    return normalized


def _looks_like_status_line(line: str) -> bool:
    return any(keyword in line for keyword in STATUS_KEYWORDS)


def _split_status_and_detail(text: str) -> Tuple[str, Optional[str]]:
    parts = re.split(r"[，,；;]", text, maxsplit=1)
    status = parts[0].strip()
    detail = parts[1].strip() if len(parts) > 1 else None
    return status, detail
