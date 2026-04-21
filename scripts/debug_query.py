from __future__ import annotations

import argparse
import asyncio
import json
import os
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="本地调试百度快递查询逻辑。")
    parser.add_argument("tracking_no", help="要查询的快递单号。")
    parser.add_argument(
        "--headed",
        action="store_true",
        help="使用有头浏览器，便于人工观察页面。",
    )
    parser.add_argument(
        "--timeout-ms",
        type=int,
        default=None,
        help="临时覆盖页面访问超时时间。",
    )
    return parser.parse_args()


async def main_async(args: argparse.Namespace) -> None:
    if args.headed:
        os.environ["TRACKING_MCP_HEADLESS"] = "0"
    if args.timeout_ms is not None:
        os.environ["TRACKING_MCP_TIMEOUT_MS"] = str(args.timeout_ms)

    from tracking_mcp.app import build_service
    from tracking_mcp.config import get_settings, reset_settings_cache

    reset_settings_cache()
    settings = get_settings()
    service = build_service(settings)
    result = await service.query_tracking(args.tracking_no)
    print(json.dumps(result.to_dict(), ensure_ascii=False, indent=2))


def main() -> None:
    args = parse_args()
    asyncio.run(main_async(args))


if __name__ == "__main__":
    main()

