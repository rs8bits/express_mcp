from __future__ import annotations

import asyncio
import json
import logging
from typing import Any, Dict, Optional

from tracking_mcp import __version__
from tracking_mcp.app import build_service
from tracking_mcp.config import get_settings
from tracking_mcp.mcp.stdio import StdioTransport
from tracking_mcp.mcp.tools import ToolDispatcher


class LocalMcpServer:
    """最小可用的本地 STDIO MCP Server。"""

    def __init__(
        self,
        transport: StdioTransport,
        dispatcher: ToolDispatcher,
        logger: logging.Logger,
    ) -> None:
        self.transport = transport
        self.dispatcher = dispatcher
        self.logger = logger
        self.protocol_version = "2024-11-05"
        self._should_exit = False
        self._shutdown_requested = False

    def serve(self) -> None:
        self.logger.info("MCP Server 已启动，等待客户端连接。")
        while not self._should_exit:
            message = self.transport.read_message()
            if message is None:
                break
            response = asyncio.run(self._handle_message(message))
            if response is not None:
                self.transport.write_message(response)
        self.logger.info("MCP Server 已停止。")

    async def _handle_message(
        self,
        message: Dict[str, Any],
    ) -> Optional[Dict[str, Any]]:
        if not isinstance(message, dict):
            return self._error_response(None, -32600, "无效请求。")

        request_id = message.get("id")
        method = message.get("method")
        params = message.get("params") or {}

        if not method:
            return self._error_response(request_id, -32600, "请求缺少 method。")

        if method == "initialize":
            protocol_version = params.get("protocolVersion") or self.protocol_version
            return self._result_response(
                request_id,
                {
                    "protocolVersion": protocol_version,
                    "capabilities": {
                        "tools": {
                            "listChanged": False,
                        }
                    },
                    "serverInfo": {
                        "name": "tracking-mcp",
                        "version": __version__,
                    },
                },
            )

        if method == "notifications/initialized":
            self.logger.info("客户端已完成初始化。")
            return None

        if method == "ping":
            return self._result_response(request_id, {})

        if method == "resources/list":
            return self._result_response(request_id, {"resources": []})

        if method == "prompts/list":
            return self._result_response(request_id, {"prompts": []})

        if method == "logging/setLevel":
            level_name = str(params.get("level", "INFO")).upper()
            self.logger.setLevel(getattr(logging, level_name, logging.INFO))
            return self._result_response(request_id, {})

        if method == "tools/list":
            return self._result_response(
                request_id,
                {
                    "tools": self.dispatcher.list_tools(),
                },
            )

        if method == "tools/call":
            name = params.get("name")
            arguments = params.get("arguments")
            return self._result_response(
                request_id,
                await self._handle_tool_call(name, arguments),
            )

        if method == "shutdown":
            self._shutdown_requested = True
            return self._result_response(request_id, {})

        if method == "exit":
            self._should_exit = True
            return None

        if method.startswith("notifications/"):
            return None

        return self._error_response(request_id, -32601, "不支持的方法。")

    async def _handle_tool_call(
        self,
        name: str,
        arguments: Optional[Dict[str, Any]],
    ) -> Dict[str, Any]:
        try:
            structured = await self.dispatcher.call_tool(name, arguments)
        except Exception as exc:
            self.logger.exception("工具调用失败，tool=%s", name)
            structured = {
                "ok": False,
                "status": "tool_call_failed",
                "source": get_settings().source,
                "tracking_no": str((arguments or {}).get("tracking_no", "")),
                "carrier": None,
                "latest": None,
                "timeline": [],
                "raw_snippet": "",
                "message": "MCP 工具调用失败。",
                "error": {
                    "code": "TOOL_CALL_FAILED",
                    "detail": str(exc),
                    "exception_type": type(exc).__name__,
                    "debug_dir": None,
                },
                "debug": None,
            }

        return {
            "content": [
                {
                    "type": "text",
                    "text": json.dumps(structured, ensure_ascii=False, indent=2),
                }
            ],
            "structuredContent": structured,
            "isError": not bool(structured.get("ok", False)),
        }

    def _result_response(self, request_id: Any, result: Dict[str, Any]) -> Dict[str, Any]:
        return {
            "jsonrpc": "2.0",
            "id": request_id,
            "result": result,
        }

    def _error_response(
        self,
        request_id: Any,
        code: int,
        message: str,
    ) -> Dict[str, Any]:
        return {
            "jsonrpc": "2.0",
            "id": request_id,
            "error": {
                "code": code,
                "message": message,
            },
        }


def run() -> None:
    settings = get_settings()
    service = build_service(settings)
    server = LocalMcpServer(
        transport=StdioTransport(),
        dispatcher=ToolDispatcher(service),
        logger=service.logger,
    )
    server.serve()


if __name__ == "__main__":
    run()

