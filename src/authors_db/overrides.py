"""Human-reviewed overrides, re-applied by name_key after the rules on every run."""

from __future__ import annotations

import csv
from dataclasses import dataclass
from pathlib import Path

from authors_db import config

SELECT, REJECT, NOT_AN_AUTHOR = "select", "reject", "not_an_author"
ACTIONS = (SELECT, REJECT, NOT_AN_AUTHOR)


@dataclass(frozen=True)
class Override:
    name_key: str
    action: str
    qid: str
    reason: str
    reviewed_at: str


def load_overrides(path: Path | str = config.OVERRIDES_PATH) -> dict[str, list[Override]]:
    """Read overrides.csv; a missing file means no overrides."""
    path = Path(path)
    if not path.exists():
        return {}
    result: dict[str, list[Override]] = {}
    with open(path, encoding="utf-8-sig", newline="") as handle:
        for row in csv.DictReader(handle):
            action = (row.get("action") or "").strip()
            if action not in ACTIONS:
                raise ValueError(f"unknown override action {action!r} for {row.get('name_key')}")
            override = Override(
                name_key=row["name_key"].strip(),
                action=action,
                qid=(row.get("qid") or "").strip(),
                reason=(row.get("reason") or "").strip(),
                reviewed_at=(row.get("reviewed_at") or "").strip(),
            )
            if action in (SELECT, REJECT) and not override.qid:
                raise ValueError(f"override {action} for {override.name_key} needs a qid")
            if not override.reason:
                raise ValueError(f"override for {override.name_key} needs a reason")
            result.setdefault(override.name_key, []).append(override)
    return result
