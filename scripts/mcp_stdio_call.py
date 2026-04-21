from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path
from typing import Any, Dict, Optional

PROJECT_ROOT = Path(__file__).resolve().parents[1]


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="通过 STDIO 与本地 MCP Server 联调。")
    parser.add_argument("tracking_no", help="要查询的快递单号。")
    return parser.parse_args()


def encode_message(payload: Dict[str, Any]) -> bytes:
    body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    header = f"Content-Length: {len(body)}\r\n\r\n".encode("utf-8")
    return header + body


def read_message(stream) -> Optional[Dict[str, Any]]:
    headers: Dict[str, str] = {}
    while True:
        line = stream.readline()
        if not line:
            return None
        if line in (b"\r\n", b"\n"):
            break
        key, _, value = line.decode("utf-8").partition(":")
        headers[key.strip().lower()] = value.strip()

    content_length = int(headers.get("content-length", "0"))
    if content_length <= 0:
        return None
    body = stream.read(content_length)
    return json.loads(body.decode("utf-8"))


def send_message(stream, payload: Dict[str, Any]) -> None:
    stream.write(encode_message(payload))
    stream.flush()


def main() -> None:
    args = parse_args()
    command = [sys.executable, "-m", "tracking_mcp.mcp.server"]
    process = subprocess.Popen(
        command,
        cwd=str(PROJECT_ROOT),
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
    )

    try:
        assert process.stdin is not None
        assert process.stdout is not None

        send_message(
            process.stdin,
            {
                "jsonrpc": "2.0",
                "id": 1,
                "method": "initialize",
                "params": {
                    "protocolVersion": "2024-11-05",
                    "clientInfo": {
                        "name": "local-debug-client",
                        "version": "0.1.0",
                    },
                    "capabilities": {},
                },
            },
        )
        initialize_result = read_message(process.stdout)

        send_message(
            process.stdin,
            {
                "jsonrpc": "2.0",
                "method": "notifications/initialized",
                "params": {},
            },
        )

        send_message(
            process.stdin,
            {
                "jsonrpc": "2.0",
                "id": 2,
                "method": "tools/list",
                "params": {},
            },
        )
        tools_result = read_message(process.stdout)

        send_message(
            process.stdin,
            {
                "jsonrpc": "2.0",
                "id": 3,
                "method": "tools/call",
                "params": {
                    "name": "query_tracking",
                    "arguments": {
                        "tracking_no": args.tracking_no,
                    },
                },
            },
        )
        call_result = read_message(process.stdout)

        print(
            json.dumps(
                {
                    "initialize": initialize_result,
                    "tools_list": tools_result,
                    "tool_call": call_result,
                },
                ensure_ascii=False,
                indent=2,
            )
        )

        send_message(
            process.stdin,
            {
                "jsonrpc": "2.0",
                "id": 4,
                "method": "shutdown",
                "params": {},
            },
        )
        read_message(process.stdout)
        send_message(
            process.stdin,
            {
                "jsonrpc": "2.0",
                "method": "exit",
                "params": {},
            },
        )
    finally:
        if process.poll() is None:
            process.terminate()
            process.wait(timeout=5)


if __name__ == "__main__":
    main()

