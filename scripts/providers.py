"""Detect local CLI capabilities without sending a prompt. No shell command strings."""

from __future__ import annotations

import json
import os
import re
import subprocess
from pathlib import Path
from typing import Any

QUIET = getattr(subprocess, "CREATE_NO_WINDOW", 0)
WINDOWS = os.name == "nt"
REQUIRED = {
    "codex": ("--sandbox", "--json", "--ephemeral", "--skip-git-repo-check"),
    "agy": ("--sandbox", "--mode", "--output-format", "--disable-slash-commands"),
}


class Problem(Exception):
    """Only human-readable, non-sensitive diagnostics may be put in this exception."""


def clean_env() -> dict[str, str]:
    remove = {
        "CODEX_THREAD_ID",
        "CODEX_TURN_ID",
        "CODEX_INTERNAL_ORIGINATOR_OVERRIDE",
        "ANTIGRAVITY_LS_ADDRESS",
        "ANTIGRAVITY_LS_CSRF_TOKEN",
    }
    env = {k: v for k, v in os.environ.items() if k.upper() not in remove}
    env["AGENT_LINK_CHILD"] = "1"
    return env


def find_executable(name: str) -> Path | None:
    # Do not search the current working directory implicitly on Windows.
    dirs = [Path(s.strip('"')) for s in os.get_exec_path() if s]
    dirs += [Path.home() / ".local" / "bin", Path.home() / ".antigravity" / "bin"]
    if WINDOWS:
        if os.getenv("APPDATA"):
            dirs.append(Path(os.environ["APPDATA"]) / "npm")
        if os.getenv("LOCALAPPDATA"):
            local_app = Path(os.environ["LOCALAPPDATA"])
            dirs += [
                local_app / "Programs" / "Antigravity" / "bin",
                local_app / "Antigravity" / "bin",
            ]
    else:
        dirs += [Path("/opt/homebrew/bin"), Path("/usr/local/bin"), Path("/usr/bin")]
    cwd = Path.cwd().resolve()
    for folder in dirs:
        try:
            if not folder.is_absolute() or folder.resolve() == cwd:
                continue
        except OSError:
            continue
        candidate = folder / name
        if candidate.is_file() and os.access(candidate, os.X_OK):
            return candidate
    return None


def locate(target: str) -> list[str]:
    path: Path | None
    var = "AGENT_LINK_" + target.upper()
    explicit = os.environ.get(var)
    if explicit:
        path = Path(explicit).expanduser()
        if not path.is_absolute() or not path.is_file():
            raise Problem(f"{var} must name an existing absolute executable path")
    else:
        path = find_executable(target + ".exe" if WINDOWS else target)
        if not path and WINDOWS and target == "codex":
            path = find_executable("codex.cmd")
        if not path:
            raise Problem(f"Install {target} on PATH or set {var} to its absolute path")
    if WINDOWS and path.suffix.lower() != ".exe":
        if target == "codex" and path.suffix.lower() in {".cmd", ".js"}:
            # The npm wrapper interpolates command-line data. Invoke Node directly.
            script = (
                path
                if path.suffix.lower() == ".js"
                else path.parent / "node_modules/@openai/codex/bin/codex.js"
            )
            local = path.parent / "node.exe"
            node = local if local.is_file() else find_executable("node.exe")
            if node and script.is_file():
                return [str(node), str(script)]
        raise Problem(f"Set {var} to a native .exe or use the Codex npm installation")
    real = path.resolve(strict=True)
    if WINDOWS and real.suffix.lower() != ".exe":
        raise Problem("Executable resolves to an unsupported file")
    if not os.access(real, os.X_OK):
        raise Problem(f"{target} is not executable")
    return [str(path)]


def flags(help_text: str) -> set[str]:
    return set(re.findall(r"(?<![\w-])--[a-z][a-z0-9-]*", help_text))


def capabilities(target: str, help_text: str) -> dict[str, Any]:
    found = flags(help_text)
    missing = [flag for flag in REQUIRED[target] if flag not in found]
    if target == "agy" and "--input-format" not in found and "--print" not in found:
        missing.append("--input-format or --print")
    if missing:
        raise Problem(f"Update {target}. Missing flags: {', '.join(missing)}")
    return {
        "flags": found,
        "transport": "stdin"
        if target == "codex"
        else "stream-json"
        if "--input-format" in found and "stream-json" in help_text
        else "argv-opt-in",
    }


def probe(target: str, cwd: Path) -> tuple[list[str], dict[str, Any]]:
    prefix = locate(target)

    def query(args: list[str]) -> str:
        try:
            r = subprocess.run(
                prefix + args,
                timeout=12,
                cwd=cwd,
                env=clean_env(),
                stdin=subprocess.DEVNULL,
                capture_output=True,
                creationflags=QUIET,
            )
        except (OSError, subprocess.TimeoutExpired):
            raise Problem(f"Cannot run {target}. Check permissions and installation") from None
        if r.returncode:
            raise Problem(f"{target} help/version failed (exit {r.returncode})")
        return (r.stdout + b"\n" + r.stderr).decode("utf-8", "replace")

    info = capabilities(target, query(["exec", "--help"] if target == "codex" else ["--help"]))
    version = "not advertised"
    if target == "codex" or "--version" in info["flags"]:
        try:
            match = re.search(r"\b\d+\.\d+(?:\.\d+)?(?:-[\w.-]+)?\b", query(["--version"]))
            if match:
                version = match.group()
        except Problem:
            pass
    info["version"] = version
    return prefix, info


def describe(target: str, cwd: Path) -> dict[str, Any]:
    try:
        _, info = probe(target, cwd)
        f = info["flags"]
        result: dict[str, Any] = {
            "ready": info["transport"] != "argv-opt-in",
            "version": info["version"],
            "transport": info["transport"],
            "model": "--model" in f,
        }
        if target == "agy":
            result.update(
                resume="--conversation" in f,
                project="--project" in f,
                effort="--effort" in f,
            )
            if not result["ready"]:
                result["hint"] = (
                    "Upgrade agy for stdin or opt into --allow-argv for non-sensitive prompts"
                )
        else:
            result.update(
                ignore_user_config="--ignore-user-config" in f,
                effort="--config" in f,
            )
        return result
    except Problem as exc:
        return {"ready": False, "error": str(exc)}


def list_models(target: str, cwd: Path) -> dict[str, Any]:
    """Query locally advertised model IDs without starting a billable turn."""
    try:
        prefix = locate(target)
    except Problem as exc:
        return {"provider": target, "available": False, "models": [], "error": str(exc)}
    if target == "codex":
        return {
            "provider": "codex",
            "available": True,
            "models": [],
            "hint": (
                "Codex CLI does not expose a static model listing command. "
                "Pass your Codex model slug via --model (or omit --model to use the signed-in default)."
            ),
        }
    try:
        r = subprocess.run(
            prefix + ["models"],
            timeout=15,
            cwd=cwd,
            env=clean_env(),
            stdin=subprocess.DEVNULL,
            capture_output=True,
            creationflags=QUIET,
        )
    except (OSError, subprocess.TimeoutExpired):
        return {
            "provider": target,
            "available": False,
            "models": [],
            "error": f"Cannot run {target} models. Check installation and sign-in",
        }
    if r.returncode:
        return {
            "provider": target,
            "available": False,
            "models": [],
            "error": f"{target} models failed (exit {r.returncode})",
        }
    models: list[dict[str, str]] = []
    seen: set[str] = set()
    for raw_line in r.stdout.decode("utf-8", "replace").splitlines():
        line = raw_line.strip()
        if not line or line.lower().startswith("fetching "):
            continue
        if "\t" in line:
            model_id, label = (part.strip() for part in line.split("\t", 1))
        else:
            parts = line.split(None, 1)
            model_id = parts[0]
            label = parts[1].strip() if len(parts) > 1 else model_id
        if re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._:/-]{0,127}", model_id) and model_id not in seen:
            seen.add(model_id)
            models.append({"id": model_id, "label": label})
    return {"provider": target, "available": True, "models": models}


def role_guard(role: str, edit: bool) -> str:
    if role == "review":
        return (
            "Independent review task (read-only). Do not modify files or settings. "
            "Critically inspect the supplied plan, diff, or workspace for bugs, edge cases, "
            "regressions, security issues, and missed requirements. Return: "
            "(1) Verdict (APPROVE or NEEDS_CHANGES), "
            "(2) Concrete findings ordered by severity with exact file/location, "
            "(3) Suggested fixes and unverified areas. "
        )
    if role == "execute":
        if edit:
            return (
                "Scoped execution task. Implement only the requested changes inside the chosen "
                "workspace and run relevant verification. Return: "
                "(1) Changed files, (2) Concise summary of changes, "
                "(3) Verification commands and outcomes, (4) Open risks or unverified items "
                "so the caller can independently review your work. "
            )
        return (
            "Read-only execution draft (no file writes permitted). Produce a concrete, "
            "reviewable implementation plan or exact patch proposal with verification steps "
            "and open risks. "
        )
    return (
        "Edit only the specified files in the chosen workspace. "
        if edit
        else "Read-only task. Do not change files or settings. "
    )


def command(
    req: dict[str, Any], prefix: list[str], info: dict[str, Any]
) -> tuple[list[str], bytes]:
    f = info["flags"]
    role = str(req.get("role") or "ask")
    guard = role_guard(role, bool(req["edit"]))
    text = (
        guard
        + (
            "Do not delegate, call Agent Link, read unrelated data or credentials, publish, "
            "or contact third parties. Report limitations. Answer in the user's language.\n\n"
        )
        + req["text"]
    )
    model = req.get("model")
    effort = req.get("effort")
    if model and "--model" not in f:
        raise Problem(f"Installed {req['to']} does not support --model. No task sent")
    if req["to"] == "codex":
        cmd = prefix + [
            "exec",
            "--ephemeral",
            "--skip-git-repo-check",
            "--sandbox",
            "workspace-write" if req["edit"] else "read-only",
            "--json",
        ]
        if "--ignore-user-config" in f:
            cmd.append("--ignore-user-config")
        if model:
            cmd.extend(["--model", model])
        if effort:
            if "--config" not in f:
                raise Problem("Installed codex does not support reasoning effort override")
            cmd.extend(["-c", f"model_reasoning_effort={effort}"])
        return cmd + ["-"], text.encode("utf-8")
    cmd = prefix + [
        "--sandbox",
        "--mode",
        "accept-edits" if req["edit"] else "plan",
        "--disable-slash-commands",
    ]
    if model:
        cmd.extend(["--model", model])
    if effort:
        if "--effort" not in f:
            raise Problem("Installed agy does not support --effort. No task sent")
        cmd.extend(["--effort", effort])
    for key, flag in (("project", "--project"), ("session", "--conversation")):
        if req.get(key):
            if flag not in f:
                raise Problem(f"Installed agy does not support {flag}. No task sent")
            cmd.extend([flag, req[key]])
    if "--print-timeout" in f:
        cmd += ["--print-timeout", f"{req['timeout']}s"]
    if info["transport"] == "stream-json":
        data = {"event": "user", "message": {"content": [{"type": "text", "text": text}]}}
        return cmd + ["--input-format", "stream-json", "--output-format", "stream-json"], (
            json.dumps(data, ensure_ascii=False) + "\n"
        ).encode("utf-8")
    if not req.get("allow_argv") or "--print" not in f:
        raise Problem(
            "Upgrade agy for stdin. --allow-argv exposes your prompt in process arguments"
        )
    return cmd + ["--output-format", "json", "--print", text], b""


def parse(target: str, raw: bytes) -> tuple[str, str | None]:
    """Reject partial, ambiguous, failed and empty responses. Never print raw model logs."""
    try:
        source = raw.decode("utf-8-sig").strip()
        if target == "agy" and source.startswith("{"):
            try:
                obj = json.loads(source)
            except json.JSONDecodeError:
                obj = None
            if isinstance(obj, dict) and "status" in obj:
                return agy_result(obj)
        events = [json.loads(line) for line in source.splitlines() if line.strip()]
        if not events or not all(isinstance(e, dict) for e in events):
            raise Problem("Empty or incompatible CLI output")
        if target == "agy":
            results = [e["result"] for e in events if e.get("event") == "result"]
            if len(results) != 1 or events[-1].get("event") != "result":
                raise Problem("Antigravity did not return one complete turn")
            return agy_result(results[0])
        if events[-1].get("type") != "turn.completed" or any(
            e.get("type") == "turn.failed" for e in events
        ):
            raise Problem("Codex turn incomplete")
        messages = [
            e["item"].get("text")
            for e in events
            if e.get("type") == "item.completed" and e["item"].get("type") == "agent_message"
        ]
        if not messages or not isinstance(messages[-1], str) or not messages[-1].strip():
            raise Problem("No final Codex message")
        return messages[-1].strip(), None
    except (ValueError, KeyError, TypeError, AttributeError, RecursionError):
        raise Problem("Incompatible CLI output. Check CLI versions with doctor") from None


def agy_result(obj: dict[str, Any]) -> tuple[str, str | None]:
    answer = obj.get("response")
    if obj.get("status") != "SUCCESS" or not isinstance(answer, str) or not answer.strip():
        raise Problem("Antigravity turn failed or returned no text")
    sid = obj.get("conversation_id")
    if sid is not None and (
        not isinstance(sid, str) or not re.fullmatch(r"[A-Za-z0-9_-]{1,128}", sid)
    ):
        raise Problem("Unexpected conversation ID")
    return answer.strip(), sid
