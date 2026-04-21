from __future__ import annotations

import os
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path


def _read_bool(name: str, default: bool) -> bool:
    raw = os.getenv(name)
    if raw is None:
        return default
    return raw.strip().lower() not in {"0", "false", "no", "off"}


def _read_int(name: str, default: int) -> int:
    raw = os.getenv(name)
    if raw is None:
        return default
    try:
        return int(raw)
    except ValueError:
        return default


@dataclass(frozen=True)
class Settings:
    source: str
    timeout_ms: int
    settle_timeout_ms: int
    settle_delay_ms: int
    settle_poll_interval_ms: int
    stable_rounds_required: int
    cache_ttl_seconds: int
    cache_max_entries: int
    headless: bool
    raw_snippet_limit: int
    timeline_limit: int
    log_level: str
    stderr_log_enabled: bool
    log_dir: Path
    debug_dir: Path
    search_suffix: str


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    project_root = Path(__file__).resolve().parents[1]
    return Settings(
        source="baidu_search_result_page",
        timeout_ms=_read_int("TRACKING_MCP_TIMEOUT_MS", 15000),
        settle_timeout_ms=_read_int("TRACKING_MCP_SETTLE_TIMEOUT_MS", 10000),
        settle_delay_ms=_read_int("TRACKING_MCP_SETTLE_DELAY_MS", 1500),
        settle_poll_interval_ms=_read_int("TRACKING_MCP_SETTLE_POLL_INTERVAL_MS", 500),
        stable_rounds_required=_read_int("TRACKING_MCP_STABLE_ROUNDS_REQUIRED", 2),
        cache_ttl_seconds=_read_int("TRACKING_MCP_CACHE_TTL_SECONDS", 300),
        cache_max_entries=_read_int("TRACKING_MCP_CACHE_MAX_ENTRIES", 128),
        headless=_read_bool("TRACKING_MCP_HEADLESS", True),
        raw_snippet_limit=_read_int("TRACKING_MCP_RAW_SNIPPET_LIMIT", 4000),
        timeline_limit=_read_int("TRACKING_MCP_TIMELINE_LIMIT", 5),
        log_level=os.getenv("TRACKING_MCP_LOG_LEVEL", "INFO").upper(),
        stderr_log_enabled=_read_bool("TRACKING_MCP_STDERR_LOG_ENABLED", False),
        log_dir=project_root / "logs",
        debug_dir=project_root / os.getenv("TRACKING_MCP_DEBUG_DIR", "debug_artifacts"),
        search_suffix=os.getenv("TRACKING_MCP_SEARCH_SUFFIX", "").strip(),
    )


def reset_settings_cache() -> None:
    get_settings.cache_clear()
