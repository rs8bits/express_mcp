from __future__ import annotations

import re
from typing import List

CHALLENGE_KEYWORDS = [
    "百度安全验证",
    "请输入验证码",
    "请完成验证",
    "网络不给力",
    "访问验证",
    "请在下方输入验证码",
]


def normalize_text(text: str) -> str:
    """统一换行和空白，便于后续做文本解析。"""

    normalized = text.replace("\r\n", "\n").replace("\r", "\n")
    normalized = normalized.replace("\u00a0", " ")
    return normalized


def split_visible_lines(text: str) -> List[str]:
    """把页面可见文本拆成去噪后的行。"""

    lines: List[str] = []
    for raw_line in normalize_text(text).split("\n"):
        line = re.sub(r"\s+", " ", raw_line).strip()
        if line:
            lines.append(line)
    return lines


def build_raw_snippet(text: str, limit: int) -> str:
    """构造用于返回和调试的原始文本片段。"""

    normalized = normalize_text(text).strip()
    if len(normalized) <= limit:
        return normalized
    return normalized[:limit].rstrip() + "\n...[已截断]"


def detect_challenge_text(text: str) -> bool:
    """检测页面是否疑似落入校验页或异常页。"""

    haystack = normalize_text(text)
    return any(keyword in haystack for keyword in CHALLENGE_KEYWORDS)

