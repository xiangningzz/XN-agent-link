"""Versioned local handoffs. Task state never depends on a chat being idle."""
# ruff: noqa: UP017  -- this file also ships on Python 3.10

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

Data = dict[str, Any]
AGENTS = ("codex", "agy")
NEXT = {
    "claim": ("ready", "reviewing"),
    "changes": ("reviewing", "changes_requested"),
    "approve": ("reviewing", "approved"),
    "published": ("approved", "published"),
}


class HandoffError(ValueError):
    pass


def register(sub: Any) -> None:
    main = sub.add_parser("handoff", help="Track work independently of chat activity")
    commands = main.add_subparsers(dest="op", required=True)
    start = commands.add_parser("start")
    start.add_argument("--title", required=True)
    start.add_argument("--to", choices=AGENTS, required=True)
    ls = commands.add_parser("list")
    ls.add_argument("--to", choices=AGENTS)
    for name in ("ready", "show", "wait", *NEXT):
        cmd = commands.add_parser(name)
        cmd.add_argument("id")
        if name == "ready":
            cmd.add_argument("--file", action="append", required=True)
            cmd.add_argument("--note", required=True, help="Scope and verification evidence")
        if name in NEXT:
            cmd.add_argument("--rev", type=int, required=True)
            if name == "published":
                cmd.add_argument("--url", required=True, help="Receipt only, does not publish")
            else:
                cmd.add_argument("--by", choices=AGENTS, required=True)
                if name != "claim":
                    cmd.add_argument("--note", required=True)
        if name == "wait":
            cmd.add_argument("--until", choices=("ready", "decision", "published"), default="ready")
            cmd.add_argument("--seconds", type=int, default=90)
            cmd.add_argument("--after", type=int, default=-1, help="Ignore older revisions")


def evidence(text: str) -> str:
    if not text.strip() or len(text) > 2000:
        raise HandoffError("Use a non-empty summary up to 2000 characters")
    return text.strip()


def files(root: Path, names: list[str]) -> dict[str, str]:
    result = {}
    root = root.resolve(strict=True)
    for name in names:
        path = Path(name)
        if path.is_absolute() or path.drive or ".." in path.parts:
            raise HandoffError("Choose project-relative files")
        full = (root / path).resolve(strict=True)
        if not full.is_relative_to(root) or full != root / path or not full.is_file():
            raise HandoffError("Invalid handoff file or link")
        digest = hashlib.sha256()
        with full.open("rb") as stream:
            for block in iter(lambda: stream.read(1024 * 1024), b""):
                digest.update(block)
        result[path.as_posix()] = digest.hexdigest()
    if not result:
        raise HandoffError("No handoff files")
    return result


def write(folder: Path, event: Data) -> None:
    # Atomic no-clobber commit: two claimants for the same sequence cannot both win.
    dest = folder / f"{event['seq']:08d}.json"
    temp = folder / (uuid.uuid4().hex + ".tmp")
    event["updated"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
    try:
        with temp.open("x", encoding="utf-8") as stream:
            json.dump(event, stream, ensure_ascii=False, indent=2)
            stream.flush()
            os.fsync(stream.fileno())
        if os.name == "nt":
            temp.rename(dest)
        else:
            os.link(temp, dest)
    except FileExistsError:
        raise HandoffError("Task changed. Read it again before acting") from None
    finally:
        temp.unlink(missing_ok=True)


def latest(folder: Path) -> Data:
    if not re.fullmatch("[a-f0-9]{12}", folder.name) or folder.is_symlink():
        raise HandoffError("Invalid handoff ID")
    path = max(folder.glob("[0-9]*.json"), default=None)
    if not path or path.is_symlink():
        raise HandoffError("Unknown handoff")
    item = json.loads(path.read_text(encoding="utf-8"))
    if (
        not isinstance(item, dict)
        or item.get("id") != folder.name
        or path.stem != f"{item['seq']:08d}"
    ):
        raise HandoffError("Invalid handoff record")
    return item


def checked(folder: Path, root: Path) -> Data:
    item = latest(folder)
    if item["status"] in {"ready", "reviewing", "approved"}:
        try:
            matches = files(root, list(item["files"])) == item["files"]
        except (OSError, HandoffError):
            matches = False
        if not matches:
            item.update(previous_status=item["status"], status="stale")
    return item


def read_wait(folder: Path, root: Path, args: argparse.Namespace) -> Data:
    until = time.monotonic() + min(1800, max(0, args.seconds))
    while True:
        task = checked(folder, root)
        state = task["status"]
        if (
            state == "stale"
            or state == "published"
            or (
                task["rev"] > args.after
                and (
                    (args.until == "ready" and state != "developing")
                    or state == "changes_requested"
                    or (args.until == "decision" and state == "approved")
                )
            )
        ):
            return task
        remaining = until - time.monotonic()
        if remaining <= 0:
            return dict(task, wait_expired=True)
        time.sleep(min(2, remaining))


def dispatch(args: argparse.Namespace, root: Path, home: Path) -> Any:
    box = home / "handoffs"
    if args.op == "list":
        tasks = []
        for folder in box.glob("*"):
            if not (folder / "00000000.json").is_file():
                continue
            task = checked(folder, root)
            if not args.to or task["to"] == args.to:
                tasks.append(
                    {k: task[k] for k in ("id", "title", "to", "rev", "status", "updated")}
                )
        return sorted(tasks, key=lambda t: t["updated"], reverse=True)
    if args.op == "start":
        key = uuid.uuid4().hex[:12]
        folder = box / key
        title = evidence(args.title)
        folder.mkdir(mode=0o700, parents=True)
        item = {
            "id": key,
            "title": title,
            "to": args.to,
            "status": "developing",
            "rev": 0,
            "seq": 0,
        }
    else:
        if not re.fullmatch("[0-9a-f]{12}", args.id):
            raise HandoffError("Invalid handoff ID")
        folder = box / args.id
        if args.op == "wait":
            return read_wait(folder, root, args)
        item = checked(folder, root)
        if args.op == "show":
            return item
        item["seq"] += 1
        if args.op == "ready":
            if item["status"] not in {"developing", "changes_requested", "stale"}:
                raise HandoffError("Task is already submitted")
            item.pop("previous_status", None)
            item.pop("review", None)
            item.update(
                status="ready",
                rev=item["rev"] + 1,
                files=files(root, args.file),
                note=evidence(args.note),
            )
        else:
            expected, target = NEXT[args.op]
            if args.rev != item["rev"] or item["status"] != expected:
                raise HandoffError("Wrong stage, stale files or revision. Inspect the task")
            if args.op == "published":
                if not re.fullmatch(r"https://[^\s?#@]+", args.url):
                    raise HandoffError(
                        "Use the verified public https URL without credentials or query"
                    )
                item["receipt"] = args.url
            else:
                if args.by != item["to"]:
                    raise HandoffError("Different reviewer assigned")
                if args.op != "claim":
                    item["review"] = evidence(args.note)
            item["status"] = target
    write(folder, item)
    return item


def handle(args: argparse.Namespace, root: Path, home: Path) -> int:
    try:
        result = dispatch(args, root, home)
    except (OSError, KeyError, ValueError, TypeError) as exc:
        print(
            json.dumps(
                {
                    "status": "failed",
                    "error": str(exc) if isinstance(exc, HandoffError) else type(exc).__name__,
                }
            )
        )
        return 1
    print(json.dumps(result, ensure_ascii=False))
    return 0
