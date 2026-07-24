"""Small report helpers for CLI output."""

from __future__ import annotations

import json
from typing import Any


def render_report(data: dict[str, Any], *, as_json: bool = False) -> str:
    if as_json:
        return json.dumps(data, indent=2, default=str)

    lines: list[str] = []
    for key, value in data.items():
        lines.append(f"{key}: {value}")
    return "\n".join(lines)
