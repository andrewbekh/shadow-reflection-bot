"""Дані людей у SQLite. Усе, крім Telegram id, зашифровано."""

from __future__ import annotations

import json
import os
import sqlite3
from datetime import UTC, date, datetime
from pathlib import Path

from cryptography.fernet import Fernet


def load_key(data_dir: Path, configured: str | None) -> bytes:
    if configured:
        return configured.encode()
    path = data_dir / "secret.key"
    if not path.exists():
        data_dir.mkdir(parents=True, exist_ok=True)
        with os.fdopen(os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "wb") as f:
            f.write(Fernet.generate_key())
    return path.read_bytes()


class Storage:
    def __init__(self, path: Path | str, key: bytes):
        self._box = Fernet(key)
        self._db = sqlite3.connect(path, isolation_level=None)
        self._db.executescript(
            """
            PRAGMA secure_delete = ON;
            CREATE TABLE IF NOT EXISTS person (id INTEGER PRIMARY KEY, agreed_at TEXT, record BLOB);
            CREATE TABLE IF NOT EXISTS feedback (person INTEGER, at TEXT, hit INTEGER);
            CREATE TABLE IF NOT EXISTS ai_calls (month TEXT PRIMARY KEY, n INTEGER);
            """
        )

    def agree(self, person: int) -> None:
        self._db.execute(
            "INSERT OR IGNORE INTO person VALUES (?, ?, NULL)",
            (person, datetime.now(UTC).isoformat(timespec="seconds")),
        )

    def has_agreed(self, person: int) -> bool:
        return bool(self._db.execute("SELECT 1 FROM person WHERE id = ?", (person,)).fetchone())

    def save(self, person: int, record: dict) -> bool:
        """False, якщо людина тим часом видалила свої дані: тоді нічого не пишемо."""
        blob = self._box.encrypt(json.dumps(record, ensure_ascii=False).encode())
        return (
            self._db.execute("UPDATE person SET record = ? WHERE id = ?", (blob, person)).rowcount
            == 1
        )

    def load(self, person: int) -> dict | None:
        row = self._db.execute("SELECT record FROM person WHERE id = ?", (person,)).fetchone()
        return json.loads(self._box.decrypt(row[0])) if row and row[0] else None

    def delete(self, person: int) -> None:
        self._db.execute("DELETE FROM person WHERE id = ?", (person,))
        self._db.execute("DELETE FROM feedback WHERE person = ?", (person,))

    def add_feedback(self, person: int, hit: bool) -> None:
        self._db.execute(
            "INSERT INTO feedback VALUES (?, ?, ?)",
            (person, datetime.now(UTC).isoformat(timespec="seconds"), hit),
        )

    def take_ai_call(self, limit: int) -> bool:
        """Рахує звернення до ШІ за місяць; False, коли ліміт вичерпано."""
        month = date.today().strftime("%Y-%m")
        self._db.execute("INSERT OR IGNORE INTO ai_calls VALUES (?, 0)", (month,))
        return (
            self._db.execute(
                "UPDATE ai_calls SET n = n + 1 WHERE month = ? AND n < ?", (month, limit)
            ).rowcount
            == 1
        )
