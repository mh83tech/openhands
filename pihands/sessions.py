"""Session storage: one directory per (project, session)."""

from __future__ import annotations

import hashlib
import json
import os
import time
import uuid
from dataclasses import asdict, dataclass
from pathlib import Path

STATE_ROOT = Path(
    os.environ.get("PIHANDS_HOME", str(Path.home() / ".local/share/pihands"))
)


@dataclass
class Session:
    id: str
    cwd: str
    model: str
    title: str = ""
    created: float = 0.0
    updated: float = 0.0


def project_dir(cwd: Path) -> Path:
    """Persistence base directory for a working directory (SDK appends /<id>)."""
    digest = hashlib.sha1(str(Path(cwd).resolve()).encode()).hexdigest()[:12]
    return STATE_ROOT / "sessions" / digest


def new_id() -> str:
    return str(uuid.uuid4())


def _meta_file(sdir: Path, sid: str) -> Path:
    return sdir / sid / "pihands.json"


def save(sdir: Path, session: Session) -> None:
    path = _meta_file(sdir, session.id)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(asdict(session), indent=1), encoding="utf-8")


def load(sdir: Path, sid: str) -> Session | None:
    path = _meta_file(sdir, sid)
    if not path.is_file():
        return None
    try:
        return Session(**json.loads(path.read_text(encoding="utf-8")))
    except (OSError, json.JSONDecodeError, TypeError):
        return None


def touch(sdir: Path, session: Session, **updates: object) -> Session:
    for k, v in updates.items():
        setattr(session, k, v)
    session.updated = time.time()
    save(sdir, session)
    return session


def list_sessions(cwd: Path) -> list[Session]:
    sdir = project_dir(cwd)
    if not sdir.is_dir():
        return []
    out: list[Session] = []
    for d in sdir.iterdir():
        if not d.is_dir():
            continue
        s = load(sdir, d.name)
        if s is not None:
            out.append(s)
    out.sort(key=lambda s: s.updated, reverse=True)
    return out


def latest(cwd: Path) -> Session | None:
    items = list_sessions(cwd)
    return items[0] if items else None


def find(cwd: Path, prefix: str) -> Session | None:
    for s in list_sessions(cwd):
        if s.id.startswith(prefix):
            return s
    return None
