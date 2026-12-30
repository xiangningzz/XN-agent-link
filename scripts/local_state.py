"""Per-workspace storage, advisory locks, and an optional read-only desktop adapter."""
# ruff: noqa: UP017  -- Python 3.10

from __future__ import annotations

import hashlib
import json
import os
import re
import sqlite3
import sys
import time
import uuid
from collections.abc import Iterator
from contextlib import closing, contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from providers import Problem

Data = dict[str, Any]
TERMINAL = {"done", "failed", "cancelled", "timeout", "interrupted"}


def stamp() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def workspace() -> Path:
    skill = Path(__file__).resolve().parents[1]
    if skill.parent.name == "skills" and skill.parent.parent.name == ".agents":
        return skill.parents[2]
    return Path.cwd().resolve()


def home() -> Path:
    base = Path(os.environ.get("AGENT_LINK_HOME") or Path.home() / ".agent-link").expanduser()
    if not base.is_absolute():
        raise Problem("AGENT_LINK_HOME must be absolute")
    name = hashlib.sha256(os.fsencode(os.path.normcase(str(workspace())))).hexdigest()[:20]
    return base / name


def private(path: Path) -> None:
    if path.is_symlink():
        raise Problem("Refusing a linked state directory")
    path.mkdir(mode=0o700, parents=True, exist_ok=True)
    if sys.platform != "win32" and (
        path.stat().st_uid != os.getuid() or path.stat().st_mode & 0o077
    ):
        raise Problem("State directory must be private to its owner (0700)")


def workdir(value: str | None) -> Path:
    root = workspace()
    if root == Path(root.anchor) or root == Path.home().resolve():
        raise Problem("Choose a dedicated project directory")
    path = (root / (value or ".")).resolve(strict=True)
    if not path.is_dir() or not path.is_relative_to(root):
        raise Problem("Directory must be inside the project")
    if any(p in {".git", ".agents", ".agent-link"} for p in path.relative_to(root).parts):
        raise Problem("Use a project folder, not an internal directory")
    return path


def read(path: Path) -> Data:
    if path.is_symlink():
        raise Problem("Refusing linked state")
    obj = json.loads(path.read_text("utf-8"))
    if not isinstance(obj, dict):
        raise Problem("Invalid local state")
    return obj


def save(path: Path, data: Data) -> None:
    tmp = path.with_name("." + uuid.uuid4().hex + ".tmp")
    try:
        with tmp.open("x", encoding="utf-8") as stream:
            json.dump(data, stream, ensure_ascii=False)
        for retry in range(6):
            try:
                tmp.replace(path)
                return
            except PermissionError:
                if retry == 5:
                    raise
                time.sleep(0.05)
    finally:
        tmp.unlink(missing_ok=True)


def valid(value: str) -> str:
    if not re.fullmatch("[0-9a-f]{12}", value):
        raise Problem("Invalid local ID")
    return value


def job(key: str) -> Path:
    folder = home() / "jobs" / valid(key)
    if folder.is_symlink() or not (folder / "state.json").is_file():
        raise Problem("Unknown job in this workspace")
    return folder


def state(folder: Path) -> Data:
    path = folder / "state.json"
    data = read(path)
    if data["status"] not in TERMINAL and time.time() - path.stat().st_mtime > 90:
        data["status"] = "interrupted"
    return data


def jobs() -> Iterator[Data]:
    files = sorted(
        (home() / "jobs").glob("*/state.json"), key=lambda p: p.stat().st_mtime, reverse=True
    )
    for path in files:
        if not path.parent.is_symlink():
            yield state(path.parent)


def show(folder: Path) -> Data:
    info = state(folder)
    if info["status"] == "done":
        info["answer"] = read(folder / "result.json")["answer"]
    return info


def mail(action: str, text: str = "", key: str = "") -> Any:
    box = home() / "mail"
    if action == "leave":
        if not text.strip() or len(text) > 6000:
            raise Problem("Message must contain 1 to 6000 characters")
        private(box)
        token = uuid.uuid4().hex[:12]
        save(box / (token + ".json"), {"id": token, "created": stamp(), "message": text})
        return {"id": token, "status": "stored"}
    if action == "inbox":
        pending = sorted(
            (p for p in box.glob("*.json") if not p.with_suffix(".seen").exists()),
            key=lambda p: p.stat().st_mtime,
        )
        return [read(p) for p in pending[:10]]
    if not (box / (valid(key) + ".json")).is_file():
        raise Problem("Unknown message")
    save(box / (key + ".seen"), {"at": stamp()})
    return {"id": key, "status": "seen"}


@contextmanager
def lock(name: str, base: Path | None = None) -> Iterator[None]:
    # Process-owned locks release on exit, even after a crash.
    directory = (base or home()) / "locks"
    private(directory)
    path = directory / (hashlib.sha256(name.encode()).hexdigest() + ".lock")
    with path.open("a+b") as stream:
        stream.seek(0, os.SEEK_END)
        if stream.tell() == 0:
            stream.write(b"0")
            stream.flush()
        stream.seek(0)
        try:
            if sys.platform == "win32":
                import msvcrt

                msvcrt.locking(stream.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl

                fcntl.flock(stream, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            raise Problem("Another task owns this session or edit workspace") from None
        yield


def desktop(sid: str | None = None, titles: bool = False, limit: int = 8) -> list[Data]:
    path = Path(
        os.environ.get("AGENT_LINK_INDEX")
        or Path.home() / ".gemini/antigravity/conversation_summaries.db"
    ).expanduser()
    if not path.is_absolute() or not path.is_file():
        raise Problem("No desktop index. Set AGENT_LINK_INDEX or use a new CLI task")
    columns = ["conversation_id", "status", "step_count", "last_modified_time"]
    try:
        with closing(sqlite3.connect(path.as_uri() + "?mode=ro", uri=True, timeout=2)) as db:
            db.execute("PRAGMA query_only=ON")
            db.row_factory = sqlite3.Row
            available = {row[1] for row in db.execute("PRAGMA table_info(conversation_summaries)")}
            if not set(columns) <= available:
                raise Problem("Unsupported desktop index schema. New CLI tasks are independent")
            columns.extend(c for c in ["not_fully_idle", "killed", "project_id"] if c in available)
            if titles and "title" in available:
                columns.append("substr(title,1,80) as title")
            sql = "SELECT " + ", ".join(columns) + " FROM conversation_summaries "
            if sid:
                sql += "WHERE conversation_id=? "
            sql += "ORDER BY last_modified_time DESC LIMIT ?"
            rows = [dict(r) for r in db.execute(sql, (sid, limit) if sid else (limit,))]
    except sqlite3.Error:
        raise Problem(
            "Desktop index unavailable or locked. Check the app and permissions"
        ) from None
    active: dict[str, list[str]] = {}
    for entry in jobs():
        if entry.get("session") and entry["status"] not in TERMINAL:
            active.setdefault(entry["session"], []).append(entry["id"])
    for row in rows:
        row["active_jobs"] = active.get(row["conversation_id"], [])
        if row["active_jobs"]:
            row["index_status"] = row["status"]
            row["status"] = "BRIDGE_BUSY"
    return rows


def resume(sid: str, project: str | None, own_job: str) -> str | None:
    rows = desktop(sid)
    if not rows:
        raise Problem("Unknown conversation. No message sent")
    row = rows[0]
    if any(j != own_job for j in row["active_jobs"]):
        raise Problem("Another job is using this conversation")
    if (
        row.get("killed") != 0
        or row.get("not_fully_idle") != 0
        or row.get("index_status", row["status"]) != "CASCADE_RUN_STATUS_IDLE"
    ):
        raise Problem("Conversation is not confirmed idle")
    linked = any(
        j.get("session") == sid and j.get("to") == "agy" and j["status"] == "done" for j in jobs()
    )
    if not linked and not project:
        raise Problem("Unlinked conversation. Explicitly specify its --project ID")
    current = row.get("project_id")
    if not current or (project and current != project):
        raise Problem("Project ID missing or mismatched")
    return None if current == "default-cli-project" else str(current)
