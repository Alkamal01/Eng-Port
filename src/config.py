from __future__ import annotations

import os
from dataclasses import dataclass
from typing import Sequence


def _get(name: str, default: str | None = None) -> str | None:
    val = os.getenv(name)
    return val if val not in (None, "") else default


def _get_int(name: str, default: int) -> int:
    try:
        return int(os.getenv(name, str(default)))
    except Exception:
        return default


def _get_csv(name: str, default: Sequence[str]) -> list[str]:
    val = os.getenv(name)
    if not val:
        return list(default)
    return [x.strip() for x in val.split(",") if x.strip()]


@dataclass
class FilterConfig:
    pr_state: str = "open"  # open|closed|merged
    pr_since_days: int = 30  # 30|60|90
    issue_state: str = "open"  # open|closed
    issue_since_days: int = 30
    file_extensions: list[str] = None  # type: ignore[assignment]

    @staticmethod
    def load_from_env() -> "FilterConfig":
        return FilterConfig(
            pr_state=_get("PR_STATE", "open"),
            pr_since_days=_get_int("PR_SINCE_DAYS", 30),
            issue_state=_get("ISSUE_STATE", "open"),
            issue_since_days=_get_int("ISSUE_SINCE_DAYS", 30),
            file_extensions=_get_csv("FILE_EXTENSIONS", (".yaml", ".yml", ".json", ".md", ".py")),
        )


