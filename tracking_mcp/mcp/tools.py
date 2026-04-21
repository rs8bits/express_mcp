from __future__ import annotations

from typing import Any, Dict, List, Optional

from tracking_mcp.business.service import TrackingQueryService
from tracking_mcp.mcp.schema import QUERY_TRACKING_TOOL


class ToolDispatcher:
    """管理本地 MCP 工具列表和工具调用。"""

    def __init__(self, service: TrackingQueryService) -> None:
        self.service = service

    def list_tools(self) -> List[Dict[str, Any]]:
        return [QUERY_TRACKING_TOOL]

    async def call_tool(
        self,
        name: str,
        arguments: Optional[Dict[str, Any]],
    ) -> Dict[str, Any]:
        if name != "query_tracking":
            raise ValueError("未找到指定工具。")

        safe_arguments = arguments or {}
        tracking_no = str(safe_arguments.get("tracking_no", ""))
        result = await self.service.query_tracking(tracking_no)
        return result.to_dict()

