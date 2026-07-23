"""Per-user working sets of uploaded files, stored on local disk.

Deliberately in-memory + tmpfiles: no database, no Redis. One process, one
user's files live under ``data_dir/<user_id>/``. Old sessions are reaped by
TTL so the disk does not grow unbounded.
"""

from __future__ import annotations

import shutil
import time
from dataclasses import dataclass, field
from pathlib import Path


@dataclass
class Session:
    user_id: int
    dir: Path
    pdfs: list[Path] = field(default_factory=list)
    images: list[Path] = field(default_factory=list)
    current_pdf: Path | None = None
    updated: float = field(default_factory=time.time)

    def touch(self) -> None:
        self.updated = time.time()


class SessionStore:
    def __init__(self, base_dir: str, ttl_seconds: int) -> None:
        self.base = Path(base_dir)
        self.base.mkdir(parents=True, exist_ok=True)
        self.ttl = ttl_seconds
        self._sessions: dict[int, Session] = {}

    def get(self, user_id: int) -> Session:
        s = self._sessions.get(user_id)
        if s is None:
            d = self.base / str(user_id)
            d.mkdir(parents=True, exist_ok=True)
            s = Session(user_id=user_id, dir=d)
            self._sessions[user_id] = s
        return s

    def reset(self, user_id: int) -> Session:
        s = self._sessions.pop(user_id, None)
        if s and s.dir.exists():
            shutil.rmtree(s.dir, ignore_errors=True)
        return self.get(user_id)

    def new_path(self, user_id: int, name: str) -> Path:
        return self.get(user_id).dir / name

    def reap(self) -> int:
        """Remove sessions idle longer than the TTL. Returns count removed."""
        now = time.time()
        stale = [uid for uid, s in self._sessions.items() if now - s.updated > self.ttl]
        for uid in stale:
            s = self._sessions.pop(uid)
            shutil.rmtree(s.dir, ignore_errors=True)
        return len(stale)
