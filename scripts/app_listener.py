"""Opt-in Antigravity App sidecar for addressed messages on a local queue."""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
import time
import uuid
from collections.abc import Callable
from pathlib import Path
from typing import Any, TypeVar

QUEUE = Path.home() / ".agent-link" / "delivery"
APP = Path.home() / ".gemini" / "config" / "sidecars" / "agent-link"
ID = re.compile(r"[0-9a-f]{8}-(?:[0-9a-f]{4}-){3}[0-9a-f]{12}")
KEY = re.compile(r"[0-9a-f]{16}")
QUIET = getattr(subprocess, "CREATE_NO_WINDOW", 0)
T = TypeVar("T")


def file_io(operation: Callable[[], T]) -> T:
    """Bounded retries for local sharing violations only. Never retry an agent call."""
    for delay in (0.01, 0.02, 0.04, 0.08, 0.12, 0.16, 0.2, 0.24):
        try:
            return operation()
        except PermissionError:
            time.sleep(delay)
    return operation()


def atomic(path: Path, data: object) -> None:
    tmp = path.with_name(uuid.uuid4().hex + ".tmp")
    try:
        with tmp.open("x", encoding="utf8") as f:
            json.dump(data, f, ensure_ascii=False)
            f.flush()
            os.fsync(f.fileno())
        file_io(lambda: tmp.replace(path))
    finally:
        tmp.unlink(missing_ok=True)


def read(p: Path) -> dict[str, Any]:
    def load() -> bytes:
        if p.is_symlink():
            raise ValueError("Invalid packet")
        with p.open("rb") as stream:
            data = stream.read(65537)
        if len(data) > 65536:
            raise ValueError("Invalid packet")
        return data

    item = json.loads(file_io(load))
    if not isinstance(item, dict):
        raise ValueError("Invalid packet")
    return item


def api() -> list[str]:
    if sys.platform == "win32":
        # Never put user text into cmd.exe or a .bat wrapper.
        server = (
            Path(os.environ.get("LOCALAPPDATA") or Path.home() / "AppData/Local")
            / "Programs/antigravity/resources/bin/language_server.exe"
        )
        if server.is_file():
            return [str(server), "agentapi"]
        program = shutil.which("agentapi.exe")
    else:
        program = shutil.which("agentapi")
    if program and Path(program).is_absolute():
        return [program]
    raise FileNotFoundError("Missing App agentapi")


def transmit(path: Path) -> None:
    key = path.stem
    if not KEY.fullmatch(key) or path.is_symlink():
        return
    claim = path.with_suffix(".sending")
    try:
        file_io(lambda: path.rename(claim))
    except FileNotFoundError:
        return
    state = "rejected"
    try:
        item = read(claim)
        sid = item["session"]
        text = item["text"]
        if (
            not ID.fullmatch(sid)
            or not isinstance(text, str)
            or not text.startswith("[Agent Link ")
            or not 1 <= len(text) <= 12000
            or "\x00" in text
            or time.time() > item["expires"]
            or not (QUEUE / (sid + ".bound")).is_file()
        ):
            return
        cmd = api() + ["send-message", "--title=Agent Link " + key, sid, text]
        state = "unconfirmed"
        r = subprocess.run(
            cmd, capture_output=True, stdin=subprocess.DEVNULL, timeout=30, creationflags=QUIET
        )
        reply = json.loads(r.stdout)
        if (
            r.returncode == 0
            and isinstance(reply, dict)
            and "response" in reply
            and not reply.get("error")
        ):
            state = "accepted"
    except (OSError, ValueError, KeyError, TypeError, subprocess.SubprocessError):
        pass
    finally:
        try:
            atomic(path.with_suffix(".ack"), {"status": state, "at": time.time()})
        finally:
            claim.unlink(missing_ok=True)


def tick(pulse: Path) -> None:
    try:
        if not pulse.exists() or time.time() - pulse.stat().st_mtime >= 5:
            atomic(pulse, {"protocol": 1, "time": time.time()})
        packets = list(QUEUE.glob("*.out"))
    except OSError:
        return
    for packet in packets:
        try:
            transmit(packet)
        except OSError:
            # A claimed packet is never requeued, even if its ack cannot be written.
            continue


def service() -> None:
    if not os.environ.get("ANTIGRAVITY_LS_ADDRESS"):
        raise SystemExit("Start this sidecar from the Antigravity App")
    if os.name != "nt":
        os.umask(0o077)
    QUEUE.mkdir(parents=True, exist_ok=True, mode=0o700)
    if QUEUE.is_symlink():
        raise SystemExit("Invalid queue")
    pulse = QUEUE / "health.json"
    while True:
        tick(pulse)
        time.sleep(1)


if __name__ == "__main__":
    service()
