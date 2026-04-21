from __future__ import annotations

import json
import sys
from typing import Any, BinaryIO, Dict, Optional


class StdioTransport:
    """使用官方行分隔 JSON，并兼容旧 Content-Length 分帧。"""

    def __init__(
        self,
        input_stream: Optional[BinaryIO] = None,
        output_stream: Optional[BinaryIO] = None,
    ) -> None:
        self.input_stream = input_stream or sys.stdin.buffer
        self.output_stream = output_stream or sys.stdout.buffer

    def read_message(self) -> Optional[Dict[str, Any]]:
        while True:
            line = self.input_stream.readline()
            if not line:
                return None
            stripped = line.strip()
            if not stripped:
                continue
            if stripped.startswith((b"{", b"[")):
                return json.loads(stripped.decode("utf-8"))
            return self._read_content_length_message(line)

    def _read_content_length_message(self, first_line: bytes) -> Optional[Dict[str, Any]]:
        headers: Dict[str, str] = {}
        current_line = first_line

        while True:
            decoded = current_line.decode("utf-8").strip()
            if decoded:
                key, _, value = decoded.partition(":")
                headers[key.strip().lower()] = value.strip()
            current_line = self.input_stream.readline()
            if not current_line:
                break
            if current_line in (b"\r\n", b"\n"):
                break

        content_length = int(headers.get("content-length", "0"))
        if content_length <= 0:
            return None

        body = self.input_stream.read(content_length)
        if not body:
            return None
        return json.loads(body.decode("utf-8"))

    def write_message(self, payload: Dict[str, Any]) -> None:
        body = json.dumps(
            payload,
            ensure_ascii=False,
            separators=(",", ":"),
        ).encode("utf-8")
        self.output_stream.write(body)
        self.output_stream.write(b"\n")
        self.output_stream.flush()
