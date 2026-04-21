from __future__ import annotations

import io
import json
import unittest

from tracking_mcp.mcp.stdio import StdioTransport


class StdioTransportTestCase(unittest.TestCase):
    def test_read_message_supports_line_delimited_json(self) -> None:
        stream = io.BytesIO(b'{"jsonrpc":"2.0","id":1,"method":"ping"}\n')
        transport = StdioTransport(input_stream=stream, output_stream=io.BytesIO())

        message = transport.read_message()

        self.assertEqual(message, {"jsonrpc": "2.0", "id": 1, "method": "ping"})

    def test_read_message_supports_content_length_fallback(self) -> None:
        payload = {"jsonrpc": "2.0", "id": 2, "method": "tools/list"}
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        stream = io.BytesIO(
            f"Content-Length: {len(body)}\r\nContent-Type: application/json\r\n\r\n".encode("utf-8")
            + body
        )
        transport = StdioTransport(input_stream=stream, output_stream=io.BytesIO())

        message = transport.read_message()

        self.assertEqual(message, payload)

    def test_write_message_uses_line_delimited_json(self) -> None:
        output = io.BytesIO()
        transport = StdioTransport(input_stream=io.BytesIO(), output_stream=output)

        transport.write_message({"jsonrpc": "2.0", "id": 3, "result": {"ok": True}})

        self.assertEqual(
            output.getvalue(),
            b'{"jsonrpc":"2.0","id":3,"result":{"ok":true}}\n',
        )


if __name__ == "__main__":
    unittest.main()
