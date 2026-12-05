from __future__ import annotations

from dataclasses import dataclass


@dataclass
class Finding:
    file: str
    row: int
    check: str
    severity: str
    message: str
