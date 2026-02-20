"""Shared utilities for WinSCP Suite."""

from __future__ import annotations

import os
import time
from typing import Iterable


def now_ts() -> str:
    return time.strftime("%Y-%m-%d %H:%M:%S")


def ensure_dir(path: str) -> None:
    os.makedirs(path, exist_ok=True)


def write_text(path: str, text: str) -> None:
    with open(path, "w", encoding="utf-8", errors="ignore") as f:
        f.write(text)


def append_text(path: str, text: str) -> None:
    with open(path, "a", encoding="utf-8", errors="ignore") as f:
        f.write(text)


def safe_remove(paths: Iterable[str]) -> None:
    for p in paths:
        try:
            if os.path.isfile(p):
                os.remove(p)
        except Exception:
            pass
