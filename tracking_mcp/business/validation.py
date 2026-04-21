from __future__ import annotations

import re
from typing import Tuple

TRACKING_NO_PATTERN = re.compile(r"^[A-Za-z0-9-]{6,32}$")


def normalize_tracking_no(tracking_no: str) -> str:
    """清理输入单号。"""

    return (tracking_no or "").strip()


def validate_tracking_no(tracking_no: str) -> Tuple[bool, str]:
    """校验单号格式，避免明显无效输入。"""

    if not tracking_no:
        return False, "快递单号不能为空。"
    if not TRACKING_NO_PATTERN.fullmatch(tracking_no):
        return False, "快递单号格式无效，仅支持 6 到 32 位字母、数字或中划线。"
    return True, "单号格式校验通过。"

