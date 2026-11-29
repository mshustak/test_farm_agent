"""Small SQLite ledger for idempotent scheduled exports."""

import json
import sqlite3
from pathlib import Path
from typing import Any


class ExportState:
    def __init__(self, path: Path):
        self.path = path
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.db = sqlite3.connect(path)
        self.db.row_factory = sqlite3.Row
        self.db.executescript("""
            CREATE TABLE IF NOT EXISTS runs (
                identity TEXT PRIMARY KEY,
                payload TEXT NOT NULL,
                status TEXT,
                observed_at TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS status_changes (
                identity TEXT NOT NULL,
                previous_status TEXT,
                current_status TEXT,
                observed_at TEXT NOT NULL,
                PRIMARY KEY (identity, observed_at, current_status)
            );
        """)
        self.db.commit()

    def observe(self, run: dict[str, Any]) -> dict[str, int]:
        identity = "|".join(str(run.get(k) or "") for k in ("site", "run_id", "platform", "node"))
        current = run.get("status")
        previous_row = self.db.execute(
            "SELECT status FROM runs WHERE identity = ?", (identity,)).fetchone()
        previous = previous_row["status"] if previous_row else None
        self.db.execute(
            "INSERT INTO runs(identity, payload, status, observed_at) VALUES (?, ?, ?, ?) "
            "ON CONFLICT(identity) DO UPDATE SET payload=excluded.payload, "
            "status=excluded.status, observed_at=excluded.observed_at",
            (identity, json.dumps(run, sort_keys=True), current, run["observed_at"]),
        )
        changed = int(previous != current)
        if changed:
            self.db.execute(
                "INSERT OR IGNORE INTO status_changes "
                "(identity, previous_status, current_status, observed_at) VALUES (?, ?, ?, ?)",
                (identity, previous, current, run["observed_at"]),
            )
        self.db.commit()
        return {"updated": 1, "transitions": changed}

    def close(self) -> None:
        self.db.close()

    def runs(self) -> list[dict[str, Any]]:
        return [json.loads(row["payload"]) for row in self.db.execute(
            "SELECT payload FROM runs ORDER BY observed_at, identity").fetchall()]

    def status_changes(self) -> list[dict[str, Any]]:
        return [dict(row) for row in self.db.execute(
            "SELECT identity, previous_status, current_status, observed_at "
            "FROM status_changes ORDER BY observed_at, identity").fetchall()]
