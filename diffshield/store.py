"""Thread-safe SQLite3 WAL run history archive for DiffShield."""

from __future__ import annotations

import json
import os
import sqlite3
import threading
import time
import uuid
from typing import Any, Dict, List, Optional

SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS runs (
    id TEXT PRIMARY KEY,
    scenario TEXT NOT NULL,
    headline TEXT NOT NULL,
    i_diff_pu REAL NOT NULL,
    i_bias_pu REAL NOT NULL,
    ts REAL NOT NULL,
    cfg_json TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_ds_ts ON runs(ts DESC);
"""


class ShieldStore:
    def __init__(self, path: str = "diffshield.db", journal_mode: Optional[str] = None) -> None:
        self.path = path
        self._lock = threading.RLock()
        self._conn = sqlite3.connect(path, check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        req_mode = (journal_mode or os.environ.get("DIFFSHIELD_SQLITE_JOURNAL") or "WAL").strip().upper()
        if req_mode not in ("WAL", "DELETE", "TRUNCATE", "MEMORY", "OFF"):
            req_mode = "WAL"
        with self._lock:
            self._conn.execute("PRAGMA busy_timeout=5000;")
            try:
                self._conn.execute(f"PRAGMA journal_mode={req_mode};")
            except sqlite3.OperationalError:
                self._conn.execute("PRAGMA journal_mode=DELETE;")
            self._conn.executescript(SCHEMA_SQL)
            self._conn.commit()

    def close(self) -> None:
        with self._lock:
            self._conn.close()

    def record(self, rep: Dict[str, Any]) -> str:
        rid = "ds_" + uuid.uuid4().hex[:8]
        dom = max(rep["peak"]["phases"], key=lambda p: p["i_diff_pu"])
        with self._lock:
            self._conn.execute(
                "INSERT INTO runs(id, scenario, headline, i_diff_pu, i_bias_pu, ts, cfg_json) VALUES(?,?,?,?,?,?,?)",
                (rid, rep["scenario_key"][:48], rep["headline"][:40], float(dom["i_diff_pu"]), float(dom["i_bias_pu"]), time.time(), json.dumps(rep["config"])),
            )
            self._conn.commit()
        return rid

    def list_recent(self, limit: int = 20) -> List[Dict[str, Any]]:
        with self._lock:
            rows = self._conn.execute("SELECT id, scenario, headline, i_diff_pu, i_bias_pu, ts FROM runs ORDER BY ts DESC LIMIT ?", (max(1, min(100, int(limit))),)).fetchall()
        return [dict(r) for r in rows]
