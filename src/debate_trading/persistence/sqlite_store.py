import sqlite3
from pathlib import Path
from typing import Optional, List, Dict, Any
import json
from dataclasses import dataclass

@dataclass
class RunRecord:
    run_id: str
    created_at_utc: str
    user_input: str
    route: str
    ticker: Optional[str]
    stdout: str
    stderr: str
    data_json: str

class SqliteRunStore:
    def __init__(self, db_path: Path):
        self.db_path = db_path
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_db()

    def _init_db(self):
        with sqlite3.connect(self.db_path) as conn:
            conn.execute("""
                CREATE TABLE IF NOT EXISTS runs (
                    run_id TEXT PRIMARY KEY,
                    created_at_utc TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    user_input TEXT,
                    route TEXT,
                    ticker TEXT,
                    stdout TEXT,
                    stderr TEXT,
                    data_json TEXT
                )
            """)

    def save_run(self, run_id: str, user_input: str, route: str, ticker: Optional[str], 
                 stdout: str, stderr: str, data: Dict[str, Any]):
        with sqlite3.connect(self.db_path) as conn:
            conn.execute("""
                INSERT INTO runs (run_id, user_input, route, ticker, stdout, stderr, data_json)
                VALUES (?, ?, ?, ?, ?, ?, ?)
            """, (run_id, user_input, route, ticker, stdout, stderr, json.dumps(data)))

    def get_run(self, run_id: str) -> Optional[RunRecord]:
        with sqlite3.connect(self.db_path) as conn:
            row = conn.execute("SELECT * FROM runs WHERE run_id = ?", (run_id,)).fetchone()
            if row:
                return RunRecord(*row)
        return None

    def recent_runs(self, limit: int = 10) -> List[RunRecord]:
        with sqlite3.connect(self.db_path) as conn:
            rows = conn.execute("SELECT * FROM runs ORDER BY created_at_utc DESC LIMIT ?", (limit,)).fetchall()
            return [RunRecord(*row) for row in rows]

    def find_runs_by_ticker(self, ticker: str, limit: int = 10) -> List[RunRecord]:
        with sqlite3.connect(self.db_path) as conn:
            rows = conn.execute(
                "SELECT * FROM runs WHERE ticker = ? ORDER BY created_at_utc DESC LIMIT ?", 
                (ticker.upper(), limit)
            ).fetchall()
            return [RunRecord(*row) for row in rows]
