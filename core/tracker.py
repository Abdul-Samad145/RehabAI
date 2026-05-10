from __future__ import annotations

import sqlite3
from datetime import datetime
from pathlib import Path

import pandas as pd


class ProgressTracker:
    def __init__(self, db_path: str | Path):
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_db()

    def _connect(self):
        return sqlite3.connect(self.db_path)

    def _init_db(self) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS sessions (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_name TEXT NOT NULL,
                    age INTEGER,
                    condition TEXT NOT NULL,
                    exercise_id TEXT NOT NULL,
                    exercise_name TEXT NOT NULL,
                    reps INTEGER NOT NULL,
                    score INTEGER NOT NULL,
                    timestamp TEXT NOT NULL
                )
                """
            )
            conn.commit()

    def save_session(
        self,
        user_name: str,
        age: int,
        condition: str,
        exercise_id: str,
        exercise_name: str,
        reps: int,
        score: int,
    ) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO sessions
                    (user_name, age, condition, exercise_id, exercise_name, reps, score, timestamp)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    user_name,
                    age,
                    condition,
                    exercise_id,
                    exercise_name,
                    reps,
                    score,
                    datetime.now().isoformat(timespec="seconds"),
                ),
            )
            conn.commit()

    def history(self, user_name: str | None = None) -> pd.DataFrame:
        query = "SELECT * FROM sessions"
        params: tuple = ()
        if user_name:
            query += " WHERE lower(user_name) = lower(?)"
            params = (user_name,)
        query += " ORDER BY timestamp DESC"

        with self._connect() as conn:
            return pd.read_sql_query(query, conn, params=params)
