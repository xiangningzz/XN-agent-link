"""Agent Link CLI. Requires Python 3.10 or newer."""

from __future__ import annotations

import argparse
import json
import os
import platform
import re
import signal
import subprocess
import sys
import time
import uuid
from concurrent.futures import ThreadPoolExecutor
from contextlib import ExitStack
from itertools import islice
from pathlib import Path
from typing import Any

if sys.version_info < (3, 10):
    sys.exit("Agent Link requires Python 3.10+")

import conversation_history
import handoff
import local_state as store
import providers
import relay
from providers import QUIET, Problem

VERSION = "0.3.1"
ROLES = ("ask", "review", "execute")
EFFORTS = ("none", "low", "medium", "high", "xhigh", "max")
Data = dict[str, Any]


def emit(obj: Any) -> None:
    print(json.dumps(obj, ensure_ascii=False), flush=True)


def stop_process(proc: subprocess.Popen[bytes]) -> None:
    if proc.poll() is not None:
        return
    if sys.platform == "win32":
        try:
            tool = Path(os.environ["SystemRoot"]) / "System32" / "taskkill.exe"
            subprocess.run(
                [str(tool), "/PID", str(proc.pid), "/T", "/F"],
                capture_output=True,
                timeout=8,
                creationflags=QUIET,
            )
        except (OSError, subprocess.TimeoutExpired):
            pass
        if proc.poll() is None:
            proc.kill()
    else:
        # Only target the new process group created for this exact child.
        try:
            os.killpg(proc.pid, signal.SIGTERM)
            time.sleep(0.3)
            if proc.poll() is None:
                os.killpg(proc.pid, signal.SIGKILL)
        except (ProcessLookupError, PermissionError):
            pass


def execute(folder: Path, req: Data, meta: Data, cwd: Path, cmd: list[str], payload: bytes) -> None:
    start = time.monotonic()
    with (
        subprocess.Popen(
            cmd,
            cwd=cwd,
            env=providers.clean_env(),
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            creationflags=QUIET,
            start_new_session=os.name != "nt",
        ) as proc,
        ThreadPoolExecutor(max_workers=1) as pool,
    ):
        result = pool.submit(proc.communicate, payload)
        try:
            while not result.done():
                elapsed = time.monotonic() - start
                cancel = (folder / "cancel").exists()
                if cancel or elapsed >= req["timeout"]:
                    meta["status"] = "cancelled" if cancel else "timeout"
                    return
                if elapsed >= meta.get("seconds", 0) + 3:
                    meta.update(heartbeat=store.stamp(), seconds=int(elapsed))
                    store.save(folder / "state.json", meta)
                time.sleep(0.2)
            raw, err = result.result()
        finally:
            if not result.done() or proc.poll() is None:
                stop_process(proc)
    if proc.returncode:
        hint = "CLI_EXIT_" + str(proc.returncode)
        for pattern, reason in [
            (b"quota|rate.limit|usage.limit|resource.exhausted", "QUOTA"),
            (b"login required|sign.in|not logged|unauthenticated", "LOGIN"),
            (b"permission denied|access denied", "PERMISSION"),
            (
                b"model.{0,40}not found|unknown model|unsupported model|invalid model",
                "UNSUPPORTED_MODEL",
            ),
            (b"unknown flag|unexpected argument", "INCOMPATIBLE_CLI"),
        ]:
            if re.search(pattern, err + raw, re.I):
                hint = reason
                break
        raise Problem(hint)
    text, sid = providers.parse(req["to"], raw)
    if req.get("session") and req["session"] != sid:
        raise Problem("Response belongs to a different session")
    store.save(folder / "result.json", {"answer": text})
    meta.update(status="done", session=sid)


def validate(req: Data) -> None:
    if os.environ.get("AGENT_LINK_CHILD"):
        raise Problem("Recursive delegation is disabled")
    if req["to"] not in {"codex", "agy"}:
        raise Problem("Unknown target")
    if (
        not req["text"].strip()
        or len(req["text"].encode("utf-16-le")) > 40000
        or "\0" in req["text"]
    ):
        raise Problem("Use 1 to 20000 UTF-16 code units")
    if not 5 <= req["timeout"] <= 3600:
        raise Problem("Timeout must be 5..3600 seconds")
    role = req.get("role") or "ask"
    if role not in ROLES:
        raise Problem("Role must be ask, review, or execute")
    if role == "review" and req.get("edit"):
        raise Problem("Review tasks are read-only; do not combine --role review with --edit")
    if req.get("model") and not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._:/-]{0,127}", req["model"]):
        raise Problem("Invalid model identifier")
    if req.get("effort") and req["effort"] not in EFFORTS:
        raise Problem("Effort must be one of: " + ", ".join(EFFORTS))
    if req.get("edit") and not req.get("cwd"):
        raise Problem("Editing requires an explicit --cwd")
    if req.get("session") or req.get("project"):
        if req["to"] != "agy" or req.get("cwd") or req.get("edit"):
            raise Problem("Only read-only agy tasks without --cwd support project/session routing")
        for item in ("session", "project"):
            if req.get(item) and not re.fullmatch(r"[A-Za-z0-9_][A-Za-z0-9_.-]{0,127}", req[item]):
                raise Problem("Specify the exact project or session ID")
    if req.get("cwd"):
        store.workdir(req["cwd"])


def run(folder: Path, req: Data) -> int:
    validate(req)
    meta = store.state(folder)
    if meta["status"] != "queued" or meta["to"] != req["to"] or meta["edit"] != req["edit"]:
        raise Problem("Invalid worker state")
    with (folder / "claim").open("x"):
        pass
    start = time.monotonic()
    meta.update(status="running", started=store.stamp())
    store.save(folder / "state.json", meta)
    try:
        with ExitStack() as locks:
            if req.get("edit"):
                locks.enter_context(store.lock("edit"))
            if req.get("session"):
                locks.enter_context(store.lock("session:" + req["session"]))
                req["project"] = store.resume(req["session"], req.get("project"), folder.name)
            if (folder / "cancel").exists():
                meta["status"] = "cancelled"
                return 2
            tmp = folder / "work"
            store.private(tmp)
            cwd = store.workdir(req["cwd"]) if req.get("cwd") else tmp
            prefix, info = providers.probe(req["to"], tmp)
            cmd, payload = providers.command(req, prefix, info)
            if (folder / "cancel").exists():
                meta["status"] = "cancelled"
                return 2
            execute(folder, req, meta, cwd, cmd, payload)
            return 0 if meta["status"] == "done" else 2
    except (Problem, OSError, ValueError, subprocess.SubprocessError) as exc:
        meta.update(
            status="failed", error=str(exc) if isinstance(exc, Problem) else type(exc).__name__
        )
        return 1
    finally:
        if meta["status"] == "running":
            meta.update(status="interrupted")
        meta.update(finished=store.stamp(), seconds=round(time.monotonic() - start, 1))
        store.save(folder / "state.json", meta)


def launch(req: Data) -> int:
    validate(req)
    folder = store.home() / "jobs" / uuid.uuid4().hex[:12]
    folder.mkdir(mode=0o700, parents=True)
    meta = dict(
        id=folder.name,
        to=req["to"],
        role=req.get("role") or "ask",
        model=req.get("model"),
        effort=req.get("effort"),
        session=req["session"],
        status="queued",
        edit=req["edit"],
        created=store.stamp(),
    )
    store.save(folder / "state.json", meta)
    if req["background"]:
        # Pass the request over a pipe. The public build does not archive prompt text.
        try:
            child = subprocess.Popen(
                [sys.executable, str(Path(__file__).resolve()), "_worker", folder.name],
                stdin=subprocess.PIPE,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                creationflags=QUIET,
                start_new_session=os.name != "nt",
                close_fds=True,
            )
            assert child.stdin
            with child.stdin:
                child.stdin.write(json.dumps(req, ensure_ascii=False).encode())
        except OSError:
            meta.update(status="failed", error="Cannot launch background worker")
            store.save(folder / "state.json", meta)
            emit(meta)
            return 1
        emit(meta)
        return 0
    emit(meta)
    code = run(folder, req)
    emit(store.show(folder))
    return code


def main() -> int:
    parser = argparse.ArgumentParser(description="Local Codex ↔ Antigravity handoff")
    parser.add_argument("--version", action="version", version=VERSION)
    sub = parser.add_subparsers(dest="action", required=True)
    conversation_history.register(sub)
    handoff.register(sub)
    relay.register(sub)
    sub.add_parser("doctor", help="Check executables and flags without sending a prompt")
    models_cmd = sub.add_parser("models", help="List available local CLI models without billing")
    models_cmd.add_argument("target", nargs="?", choices=("codex", "agy"))
    ask = sub.add_parser("ask")
    ask.add_argument("to", choices=("codex", "agy"))
    ask.add_argument("--new", action="store_true", help="Explicitly allow a new CLI session")
    ask.add_argument("--return-to", metavar="ORIGIN_ID")
    ask.add_argument("text", nargs="?", help="Default: UTF-8 stdin")
    ask.add_argument(
        "--role",
        choices=ROLES,
        default="ask",
        help="Task role: ask (default), review (strict read-only review), execute (scoped execution)",
    )
    ask.add_argument("--model", help="Explicit remote model ID (e.g. gemini-4-neon-high)")
    ask.add_argument("--effort", choices=EFFORTS, help="Explicit reasoning effort level")
    ask.add_argument("--cwd", help="Project directory, relative to workspace")
    ask.add_argument("--edit", action="store_true")
    ask.add_argument("--session", help="Already paired conversation ID")
    ask.add_argument("--window", help="Resolve a named existing conversation, pair and send")
    ask.add_argument("--in-project", help="Restrict --window to a project name or ID")
    ask.add_argument("--project", help="Antigravity project ID")
    ask.add_argument("--background", action="store_true")
    ask.add_argument(
        "--allow-argv", action="store_true", help="Legacy agy only. Prompt visible in process list"
    )
    ask.add_argument("--timeout", type=int, default=180)
    sub.add_parser("list")
    sub.add_parser("leave").add_argument("text", nargs="?")
    sub.add_parser("inbox")
    sub.add_parser("seen").add_argument("id")
    desk = sub.add_parser("desktop", help="Optional, account-wide read-only status index")
    desk.add_argument("--titles", action="store_true")
    desk.add_argument("--id")
    desk.add_argument("--watch", type=int, default=0)
    for action in ("get", "stop", "wait", "_worker"):
        command = sub.add_parser(action)
        command.add_argument("id")
        if action == "wait":
            command.add_argument("--seconds", type=int, default=90)
    args = parser.parse_args()
    if args.action in {"threads", "history", "focus"}:
        return conversation_history.handle(args)
    store.private(store.home())
    if args.action in {"relay", "send", "receipt", "_deliver"}:
        return relay.handle(args, store.home())
    if args.action == "ask":
        if not args.new:
            return relay.forward(args, store.home())
        if args.return_to or args.session or args.window is not None or args.in_project is not None:
            raise Problem("Do not combine --new with an existing destination or return route")
    if args.action == "handoff":
        return handoff.handle(args, store.workspace(), store.home())
    if args.action == "doctor":
        info = {t: providers.describe(t, store.home()) for t in ("codex", "agy")}
        try:
            store.desktop(limit=0)
            index = "available"
        except Problem as exc:
            index = str(exc)
        emit(
            dict(
                version=VERSION,
                live_listener=relay.healthy(),
                paired_windows=len(list((store.home() / "routes").glob("*.json"))),
                os=platform.system(),
                python=platform.python_version(),
                providers=info,
                optional_desktop=index,
            )
        )
        return 0 if all(v["ready"] for v in info.values()) else 1
    if args.action == "models":
        if args.target:
            info = providers.list_models(args.target, store.home())
            emit(info)
            return 0 if info["available"] else 1
        both = {t: providers.list_models(t, store.home()) for t in ("codex", "agy")}
        emit(both)
        return 0 if any(v["available"] for v in both.values()) else 1
    if args.action in {"ask", "leave"} and args.text is None:
        if sys.stdin.isatty():
            raise Problem("Supply text or pipe UTF-8 input")
        args.text = sys.stdin.buffer.read(100000).decode("utf-8-sig")
    if args.action == "ask":
        return launch(vars(args))
    if args.action in {"leave", "inbox", "seen"}:
        emit(store.mail(args.action, getattr(args, "text", ""), getattr(args, "id", "")))
        return 0
    if args.action == "list":
        emit(list(islice(store.jobs(), 15)))
        return 0
    if args.action == "desktop":
        until = time.monotonic() + min(1800, max(0, args.watch))
        last = None
        while True:
            rows = store.desktop(args.id, args.titles)
            if rows != last:
                emit(rows)
                last = rows
            left = until - time.monotonic()
            if left <= 0:
                return 0
            time.sleep(min(3, left))
    folder = store.job(args.id)
    if args.action == "_worker":
        return run(folder, json.load(sys.stdin.buffer))
    if args.action == "stop" and store.state(folder)["status"] not in store.TERMINAL:
        store.save(folder / "cancel", {"at": store.stamp()})
    if args.action in {"wait", "stop"}:
        until = time.monotonic() + (
            10 if args.action == "stop" else min(1800, max(0, args.seconds))
        )
        while store.state(folder)["status"] not in store.TERMINAL and time.monotonic() < until:
            time.sleep(0.3)
    emit(store.show(folder) if args.action != "stop" else store.state(folder))
    return 0


if __name__ == "__main__":
    if os.name != "nt":
        os.umask(0o077)
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    try:
        sys.exit(main())
    except (Problem, OSError, ValueError, KeyError, TypeError) as error:
        emit(
            {
                "status": "failed",
                "error": str(error) if isinstance(error, Problem) else type(error).__name__,
            }
        )
        sys.exit(1)
