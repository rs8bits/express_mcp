from __future__ import annotations

import json
import re
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, Optional

from tracking_mcp.models import DebugInfo


class DebugArtifactManager:
    """保存失败调试产物，便于人工排查。"""

    def __init__(self, root_dir: Path) -> None:
        self.root_dir = root_dir
        self.root_dir.mkdir(parents=True, exist_ok=True)

    def save_failure(
        self,
        tracking_no: str,
        reason: str,
        raw_snippet: str,
        screenshot_bytes: Optional[bytes] = None,
        extra: Optional[Dict[str, Any]] = None,
    ) -> DebugInfo:
        timestamp = datetime.now().strftime("%Y%m%d-%H%M%S")
        safe_tracking_no = re.sub(r"[^A-Za-z0-9_-]+", "_", tracking_no) or "unknown"
        artifact_dir = self.root_dir / f"{safe_tracking_no}_{timestamp}"
        artifact_dir.mkdir(parents=True, exist_ok=True)

        screenshot_path = artifact_dir / "page.png"
        snippet_path = artifact_dir / "snippet.txt"
        meta_path = artifact_dir / "meta.json"

        snippet_path.write_text(raw_snippet, encoding="utf-8")

        if screenshot_bytes:
            screenshot_path.write_bytes(screenshot_bytes)

        payload: Dict[str, Any] = {
            "tracking_no": tracking_no,
            "reason": reason,
            "created_at": datetime.now().isoformat(),
        }
        if extra:
            payload.update(extra)
        meta_path.write_text(
            json.dumps(payload, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )

        return DebugInfo(
            screenshot_path=str(screenshot_path) if screenshot_path.exists() else None,
            snippet_path=str(snippet_path),
            meta_path=str(meta_path),
            final_url=payload.get("final_url"),
            page_title=payload.get("page_title"),
        )

