from __future__ import annotations

from typing import Optional

from tracking_mcp.business.baidu_client import BaiduTrackingClient
from tracking_mcp.business.service import TrackingQueryService
from tracking_mcp.cache import TTLCache
from tracking_mcp.config import Settings, get_settings
from tracking_mcp.debug_artifacts import DebugArtifactManager
from tracking_mcp.logging_utils import configure_logging
from tracking_mcp.models import TrackingQueryResult


def build_service(settings: Optional[Settings] = None) -> TrackingQueryService:
    """按统一配置构造查询服务。"""

    resolved_settings = settings or get_settings()
    logger = configure_logging(resolved_settings)
    cache = TTLCache[TrackingQueryResult](
        ttl_seconds=resolved_settings.cache_ttl_seconds,
        max_entries=resolved_settings.cache_max_entries,
    )
    debug_manager = DebugArtifactManager(resolved_settings.debug_dir)
    baidu_client = BaiduTrackingClient(resolved_settings, logger)
    return TrackingQueryService(
        settings=resolved_settings,
        logger=logger,
        cache=cache,
        baidu_client=baidu_client,
        debug_manager=debug_manager,
    )
