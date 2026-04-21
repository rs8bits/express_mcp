from __future__ import annotations

QUERY_TRACKING_TOOL = {
    "name": "query_tracking",
    "description": "通过百度搜索结果页查询快递单号，并返回可见物流摘要信息。若页面无法稳定解析，会返回失败状态和调试信息。",
    "inputSchema": {
        "type": "object",
        "properties": {
            "tracking_no": {
                "type": "string",
                "description": "快递单号，仅支持字母、数字和中划线，长度 6 到 32。",
            }
        },
        "required": ["tracking_no"],
        "additionalProperties": False,
    },
}

