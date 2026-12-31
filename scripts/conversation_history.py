"""Local, explicitly selected conversation text. No CLI model calls, writes or exports."""
# ruff: noqa: UP017  -- this file also ships on Python 3.10

from __future__ import annotations

import argparse
import json
import os
import re
import sqlite3
from collections.abc import Iterator
from contextlib import closing, contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

Data = dict[str, Any]
ID = re.compile(r"[A-Za-z0-9][a-zA-Z0-9_-]{0,127}")
CHUNK = 6000
MAX_PAGE = 24000


class Missing(ValueError):
    """Safe diagnostic, never contains message bodies."""


def safe(text: str) -> str:
    # Best effort for common credentials. Do not promise secret detection.
    text = re.sub(
        r"(?i)\b(?:sk-|gh[pous]_|github_pat_|xox[baprs]-|AIza)[a-zA-Z0-9_-]{15,}",
        "[redacted]",
        text,
    )
    text = re.sub(
        r"(?i)\b(bearer\s+)[A-Za-z0-9._~+/=-]{20,}",
        r"\1[redacted]",
        text,
    )
    text = re.sub(
        r"(?im)(\b(?:authorization|cookie|set-cookie)\s*:\s*)[^\r\n]+", r"\1[redacted]", text
    )
    text = re.sub(
        r"(?i)(\b(?:password|passwd|api[_-]?key|access_token|refresh_token|secret|token)[\"']?\s*[:=]\s*[\"']?)[^\"'\s&;,]+",
        r"\1[redacted]",
        text,
    )
    text = re.sub(
        r"-----BEGIN [^-\n]*PRIVATE KEY-----.*?-----END [^-\n]*PRIVATE KEY-----",
        "[redacted]",
        text,
        flags=re.S,
    )
    return text.strip()


def iso(value: Any) -> str:
    try:
        if isinstance(value, (int, float)):
            return datetime.fromtimestamp(
                value / 1000 if value > 10**11 else value, timezone.utc
            ).isoformat()
        text = str(value).strip().replace("Z", "+00:00").replace("z", "+00:00")
        # Python 3.10 fromisoformat only accepts 0, 3, or 6 fractional digits.
        text = re.sub(
            r"(:\d{2})\.(\d+)",
            lambda m: f"{m.group(1)}.{m.group(2)[:6].ljust(6, '0')}",
            text,
            count=1,
        )
        stamp = datetime.fromisoformat(text)
        return stamp.astimezone(timezone.utc).isoformat()
    except (ValueError, OverflowError, OSError):
        return ""


@contextmanager
def sql(path: Path) -> Iterator[sqlite3.Connection]:
    with closing(sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True, timeout=2)) as db:
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA query_only=ON")
        db.execute("PRAGMA trusted_schema=OFF")
        yield db


def schema(db: sqlite3.Connection, table: str) -> set[str]:
    return {r[1] for r in db.execute("select * from pragma_table_info(?)", (table,))}


def codex_home() -> Path:
    return Path(os.environ.get("CODEX_HOME") or Path.home() / ".codex").expanduser()


def databases(root: Path, kind: str) -> list[Path]:
    return sorted(
        (p for p in root.glob(kind + "_*.sqlite") if p.stem.split("_")[-1].isdigit()),
        key=lambda p: int(p.stem.split("_")[-1]),
        reverse=True,
    )


def agy_roots() -> list[Path]:
    marker = os.environ.get("AGENT_LINK_INDEX")
    if marker:
        return [Path(marker).expanduser()]
    base = Path.home() / ".gemini"
    return [base / k / "conversation_summaries.db" for k in ("antigravity", "antigravity-cli")]


def codex_catalog(hidden: bool, warnings: list[str]) -> dict[str, Data]:
    root = codex_home()
    entries: dict[str, Data] = {}
    names: dict[str, Data] = {}
    index = root / "session_index.jsonl"
    if index.is_file():
        try:
            with index.open(encoding="utf-8-sig") as f:
                for line in f:
                    try:
                        item = json.loads(line)
                        if isinstance(item, dict) and isinstance(item.get("id"), str):
                            names[item["id"]] = item
                    except ValueError:
                        continue
        except OSError:
            warnings.append("session_index_unavailable")
    suppressed = set()
    for path in databases(root, "state"):
        try:
            with sql(path) as db:
                fields = schema(db, "threads")
                wanted = [
                    "id",
                    "name",
                    "title",
                    "cwd",
                    "source",
                    "updated_at",
                    "archived",
                    "rollout_path",
                ]
                if "id" not in fields:
                    continue
                for raw in db.execute(
                    "select " + ",".join(c for c in wanted if c in fields) + " from threads"
                ):
                    row = dict(raw)
                    key = row["id"]
                    if not isinstance(key, str) or not ID.fullmatch(key) or key in entries:
                        continue
                    if not hidden and "subagent" in str(row.get("source", "")).lower():
                        suppressed.add(key)
                        entries[key] = {"id": key, "_excluded": True}
                        continue
                    title = (
                        row.get("name")
                        or names.get(key, {}).get("thread_name")
                        or row.get("title")
                        or ""
                    )
                    entries[key] = {
                        "id": key,
                        "title": safe(str(title))[:160],
                        "updated": iso(row.get("updated_at")),
                        "project": Path(str(row.get("cwd") or "")).name,
                        "archived": bool(row.get("archived")),
                        "_file": row.get("rollout_path"),
                        "_cwd": row.get("cwd"),
                    }
            break
        except (OSError, sqlite3.Error):
            warnings.append("codex_state_unavailable")
    for key, item in names.items():
        if key not in suppressed and key not in entries and ID.fullmatch(key):
            entries[key] = {
                "id": key,
                "title": safe(str(item.get("thread_name") or ""))[:160],
                "updated": iso(item.get("updated_at")),
                "archived": None,
            }
    return entries


def agy_catalog(hidden: bool, warnings: list[str]) -> dict[str, Data]:
    entries: dict[str, Data] = {}
    for index in agy_roots():
        if not index.is_file():
            continue
        try:
            with sql(index) as db:
                fields = schema(db, "conversation_summaries")
                wanted = [
                    "conversation_id",
                    "title",
                    "project_id",
                    "status",
                    "not_fully_idle",
                    "last_modified_time",
                    "parent_conversation_id",
                    "spawner_conversation_id",
                    "non_top_level",
                    "killed",
                    "step_count",
                ]
                if "conversation_id" not in fields:
                    warnings.append("unsupported_agy_index")
                    continue
                rows = db.execute(
                    "select "
                    + ",".join(k for k in wanted if k in fields)
                    + " from conversation_summaries"
                )
                for raw in rows:
                    r = dict(raw)
                    key = r["conversation_id"]
                    if not isinstance(key, str) or not ID.fullmatch(key):
                        continue
                    if not hidden and (
                        r.get("parent_conversation_id")
                        or r.get("spawner_conversation_id")
                        or r.get("non_top_level")
                    ):
                        entries[key] = {"id": key, "_excluded": True}
                        continue
                    if entries.get(key, {}).get("_excluded"):
                        continue
                    update = iso(r.get("last_modified_time"))
                    title = safe(str(r.get("title") or ""))[:160]
                    prior = entries.get(key, {})
                    if prior and prior["updated"] > update:
                        prior["title"] = prior["title"] or title
                        continue
                    entries[key] = {
                        "id": key,
                        "title": title or prior.get("title", ""),
                        "updated": update,
                        "status": r.get("status"),
                        "busy": bool(r.get("not_fully_idle")),
                        "steps": r.get("step_count"),
                        "project": r.get("project_id"),
                        "archived": bool(r.get("killed")),
                    }
        except (OSError, sqlite3.Error):
            warnings.append("agy_index_unavailable")
    return entries


def display(row: Data) -> Data:
    return {k: v for k, v in row.items() if not k.startswith("_")}


def visible(item: Data, progress: bool) -> tuple[str, str] | None:
    kind = str(item.get("type", "")).lower().replace("_", "")
    if kind not in {"usermessage", "agentmessage"}:
        return None
    if kind == "agentmessage" and item.get("phase") not in (
        None,
        "final_answer",
        "finalAnswer",
        "commentary" if progress else None,
    ):
        return None
    text = item.get("text") or item.get("message")
    if not isinstance(text, str):
        text = "\n".join(
            c["text"]
            for c in (item.get("content") or [])
            if isinstance(c, dict)
            and str(c.get("type", "")).lower() == "text"
            and isinstance(c.get("text"), str)
        )
    if not text.strip():
        return None
    return ("user" if kind == "usermessage" else "assistant", text)


def codex_files(key: str, original: str | None) -> Iterator[Path]:
    root = codex_home()
    seen: set[Path] = set()
    for sub in ["sessions", "archived_sessions"]:
        try:
            folder = (root / sub).resolve()
        except OSError:
            continue
        if not folder.is_dir():
            continue
        if original:
            try:
                path = Path(original).resolve()
                if (
                    path.is_relative_to(folder)
                    and path.name.endswith(key + ".jsonl")
                    and path.is_file()
                    and path not in seen
                ):
                    seen.add(path)
                    yield path
            except (OSError, ValueError):
                pass
        for path in folder.rglob("*" + key + ".jsonl"):
            try:
                resolved = path.resolve()
                if path.is_file() and resolved.is_relative_to(folder) and resolved not in seen:
                    seen.add(resolved)
                    yield resolved
            except (OSError, ValueError):
                continue


_CODEX_LOG_CACHE: dict[tuple[str, int, int, str, bool], tuple[list[Data], list[str]]] = {}


def codex_log(
    path: Path, key: str, progress: bool, warnings: list[str] | None = None
) -> list[Data]:
    if warnings is None:
        warnings = []
    cache_key: tuple[str, int, int, str, bool] | None = None
    try:
        st = path.stat()
        cache_key = (str(path), st.st_mtime_ns, st.st_size, key, progress)
        cached = _CODEX_LOG_CACHE.get(cache_key)
        if cached is not None:
            cached_items, cached_warnings = cached
            warnings.extend(cached_warnings)
            return [dict(item) for item in cached_items]
    except OSError:
        cache_key = None
    result: list[Data] = []
    legacy: list[Data] = []
    local_warnings: list[str] = []
    checked = False
    with path.open(encoding="utf-8-sig") as stream:
        for idx, line in enumerate(stream):
            # Skip huge non-chat rollout records (e.g. base64 images) without full JSON decode.
            if (
                '"session_meta"' not in line
                and '"event_msg"' not in line
                and line.startswith('{"')
                and line.rstrip().endswith("}")
            ):
                continue
            try:
                evt = json.loads(line)
            except ValueError:
                local_warnings.append("codex_log_invalid_line")
                continue
            if not isinstance(evt, dict) or not isinstance(evt.get("payload"), dict):
                continue
            p = evt["payload"]
            if evt.get("type") == "session_meta":
                if p.get("id") != key:
                    warnings.extend(local_warnings)
                    return []
                checked = True
            if not checked or evt.get("type") != "event_msg" or p.get("thread_id", key) != key:
                continue
            if p.get("type") == "thread_rolled_back":
                # The event log can contain messages removed from the current branch.
                local_warnings.append("codex_rollback_log_skipped")
                warnings.extend(local_warnings)
                return []
            completed = p.get("type") == "item_completed"
            item = p.get("item") if completed else p
            if not isinstance(item, dict):
                continue
            pair = visible(item, progress)
            if pair:
                (result if completed else legacy).append(
                    {
                        "seq": idx,
                        "role": pair[0],
                        "text": pair[1],
                        "time": iso(evt.get("timestamp")),
                    }
                )
    if result and legacy:
        local_warnings.append("codex_mixed_log_formats")
    items = result or legacy
    warnings.extend(local_warnings)
    if cache_key is not None:
        if len(_CODEX_LOG_CACHE) >= 16:
            _CODEX_LOG_CACHE.clear()
        _CODEX_LOG_CACHE[cache_key] = ([dict(item) for item in items], list(local_warnings))
    return items


def merge_message(target: dict[int, Data], item: Data, warnings: list[str]) -> None:
    """Join only on source-native position. Identical texts at two positions are two turns."""
    previous = target.setdefault(item["seq"], item)
    if (previous["role"], previous["text"].strip()) != (item["role"], item["text"].strip()):
        warnings.append("history_source_conflict")


def merged_history(
    primary: dict[int, Data],
    extra: dict[int, Data],
    source: str,
    fallback: str,
    warnings: list[str],
) -> tuple[str, list[Data]]:
    if not primary and not extra:
        return "unavailable", []
    chosen = source if primary else fallback
    for seq, item in extra.items():
        if seq not in primary:
            item = dict(item, origin=fallback)
            if chosen == source:
                warnings.append("history_supplemented")
        merge_message(primary, item, warnings)
    return chosen, [primary[i] for i in sorted(primary)]


def codex_messages(row: Data, progress: bool, warnings: list[str]) -> tuple[str, list[Data]]:
    key = row["id"]
    primary: dict[int, Data] = {}
    extra: dict[int, Data] = {}
    allowed: dict[int, str | None] = {}
    for path in databases(codex_home(), "thread_history"):
        try:
            with sql(path) as db:
                fields = schema(db, "thread_items")
                if not {"thread_id", "rollout_ordinal", "item_json", "item_type"} <= fields:
                    continue
                when = "created_at_ms" if "created_at_ms" in fields else "NULL"
                rows = db.execute(
                    "select rollout_ordinal,item_type,case when item_type in ('userMessage',"
                    f"'agentMessage') then item_json end, {when} from thread_items "
                    "where thread_id=? order by rollout_ordinal",
                    (key,),
                )
                for seq, kind, raw, stamp in rows:
                    allowed[seq] = {"userMessage": "user", "agentMessage": "assistant"}.get(kind)
                    if allowed[seq] is None:
                        continue
                    try:
                        item = json.loads(raw)
                        pair = visible(item, progress) if isinstance(item, dict) else None
                    except (ValueError, TypeError):
                        warnings.append("unreadable_item")
                        continue
                    if (
                        isinstance(item, dict)
                        and item.get("phase") == "commentary"
                        and not progress
                    ):
                        allowed[seq] = None
                    if pair and pair[0] == allowed[seq]:
                        merge_message(
                            primary,
                            {"seq": seq, "role": pair[0], "text": pair[1], "time": iso(stamp)},
                            warnings,
                        )
                if primary:
                    break
        except (OSError, sqlite3.Error):
            warnings.append("codex_history_unavailable")
    for path in codex_files(key, row.get("_file")):
        try:
            for item in codex_log(path, key, progress, warnings):
                if item["seq"] in allowed and allowed[item["seq"]] != item["role"]:
                    warnings.append("codex_log_step_excluded")
                    continue
                merge_message(extra, item, warnings)
            if extra:
                break
        except (OSError, UnicodeError):
            warnings.append("codex_log_unavailable")
    return merged_history(primary, extra, "codex-items", "codex-log", warnings)


def wire(data: bytes) -> Iterator[tuple[int, int | bytes]]:
    """Read bounded protobuf fields. Unknown formats are skipped, never dumped as text."""
    pos = 0

    def number() -> int:
        nonlocal pos
        value = 0
        for shift in range(0, 70, 7):
            if pos >= len(data):
                break
            b = data[pos]
            pos += 1
            value |= (b & 127) << shift
            if b < 128:
                return value
        raise ValueError("Bad field")

    while pos < len(data):
        tag = number()
        kind = tag & 7
        if not (tag >> 3) or kind not in (0, 1, 2, 5):
            raise ValueError("Bad wire type")
        if kind == 0:
            yield tag >> 3, number()
        else:
            size = number() if kind == 2 else (8 if kind == 1 else 4)
            if size > len(data) - pos:
                raise ValueError("Truncated field")
            if kind == 2:
                yield tag >> 3, data[pos : pos + size]
            pos += size


def visible_step(kind: int, data: bytes) -> str:
    # Only completed user/assistant steps and their known display-text fields.
    outer, inner = {14: (19, 2), 15: (20, 1)}[kind]
    fields = dict(wire(data))
    payload = fields.get(outer)
    if fields.get(1) != kind or not isinstance(payload, bytes):
        return ""
    text = dict(wire(payload)).get(inner)
    return text.decode("utf-8").strip() if isinstance(text, bytes) else ""


def step_messages(
    path: Path, key: str, permissions: dict[int, str | None], warnings: list[str]
) -> dict[int, Data]:
    result = {}
    with sql(path) as db:
        owner = db.execute("select cascade_id from trajectory_meta limit 1").fetchone()
        if not owner or owner[0] != key:
            raise Missing("Conversation ID mismatch")
        rows = db.execute(
            "select idx,step_type,status,case when step_type in (14,15) and status=3 "
            "and step_format=0 then step_payload end from steps order by idx"
        )
        for idx, kind, status, raw in rows:
            role = {14: "user", 15: "assistant"}.get(kind) if status == 3 else None
            if permissions.setdefault(idx, role) != role:
                warnings.append("history_source_conflict")
                permissions[idx] = None
            if role is None:
                continue
            if not isinstance(raw, bytes):
                warnings.append("agy_unreadable_step")
                continue
            try:
                text = visible_step(kind, raw)
            except (ValueError, IndexError):
                warnings.append("agy_unreadable_step")
                continue
            if text:
                result[idx] = {
                    "seq": idx,
                    "role": "user" if kind == 14 else "assistant",
                    "text": text,
                }
    return result


def indexed_messages(index: Path, key: str, warnings: list[str]) -> dict[int, Data]:
    result: dict[int, Data] = {}
    with sql(index) as db:
        # The two bodies are stored separately. Offsets are UTF-8 bytes, not characters.
        rows = db.execute(
            "select user_step_byte_offsets,cast(user_body as blob),"
            "agent_step_byte_offsets,cast(agent_body as blob) from conversations_fts "
            "where conversation_id=? and archived=0 order by chunk_index",
            (key,),
        )
        for row in rows:
            for i, role in ((0, "user"), (2, "assistant")):
                if not row[i] or not row[i + 1]:
                    continue
                try:
                    offsets = json.loads(row[i])
                    body = row[i + 1]
                    if not isinstance(offsets, list) or not offsets:
                        raise ValueError("Invalid offsets")
                    chunk = []
                    for j, (step, start) in enumerate(offsets):
                        end = offsets[j + 1][1] if j + 1 < len(offsets) else len(body)
                        if (
                            not all(type(x) is int for x in (step, start, end))
                            or step < 0
                            or not 0 <= start <= end <= len(body)
                        ):
                            raise ValueError("Invalid offsets")
                        text = body[start:end].decode("utf-8").strip()
                        if text:
                            chunk.append({"seq": step, "role": role, "text": text})
                    for item in chunk:
                        merge_message(result, item, warnings)
                except (ValueError, TypeError, IndexError, KeyError):
                    warnings.append("agy_invalid_index_chunk")
    return result


def agy_messages(key: str, warnings: list[str]) -> tuple[str, list[Data]]:
    combined: dict[int, Data] = {}
    extra: dict[int, Data] = {}
    permissions: dict[int, str | None] = {}
    roots = agy_roots()
    for index in roots:
        path = index.parent / "conversations" / (key + ".db")
        if not path.is_file() or path.is_symlink():
            continue
        try:
            for item in step_messages(path, key, permissions, warnings).values():
                merge_message(combined, item, warnings)
        except (sqlite3.Error, OSError):
            warnings.append("agy_steps_unavailable")
    combined = {i: m for i, m in combined.items() if permissions.get(i) == m["role"]}
    for index in roots:
        if index.is_file():
            try:
                for idx, item in indexed_messages(index, key, warnings).items():
                    # Never reintroduce tool steps, cancelled turns, or mismatched roles.
                    if idx in permissions and permissions[idx] != item["role"]:
                        warnings.append("agy_index_step_excluded")
                        continue
                    merge_message(extra, item, warnings)
            except (sqlite3.Error, OSError, ValueError, TypeError, IndexError, KeyError):
                warnings.append("agy_text_index_unavailable")
    if extra and not combined:
        warnings.append("index_only_may_lag")
    return merged_history(combined, extra, "agy-steps", "agy-index", warnings)


def recent_status(entries: list[Data], warnings: list[str]) -> None:
    """Look at each thread's newest recorded turn. Older inProgress rows are often stale."""
    for path in databases(codex_home(), "thread_history"):
        try:
            with sql(path) as db:
                if not {"thread_id", "status", "rollout_ordinal", "started_at"} <= schema(
                    db, "thread_turns"
                ):
                    continue
                for entry in entries:
                    latest = db.execute(
                        "SELECT status,started_at FROM thread_turns WHERE thread_id=? "
                        "ORDER BY rollout_ordinal DESC LIMIT 1",
                        (entry["id"],),
                    ).fetchone()
                    if latest:
                        entry["status"] = latest[0]
                        entry["updated"] = max(entry["updated"], iso(latest[1]))
                return
        except (OSError, sqlite3.Error):
            warnings.append("turn_status_unavailable")


def focus(
    args: argparse.Namespace, entries: list[Data], warnings: list[str], has_records: bool
) -> Data:
    # The calling agent resolves pronouns against the current dialogue first.
    # Return only metadata, never a transcript or an instruction to start a job.
    def normalize(s: str) -> str:
        return re.sub(r"[\W_]+", "", s.casefold())

    query = normalize(args.query)
    if args.query and not query:
        raise Missing("Specify part of the title or project")
    if not has_records:
        return {
            "status": "index_unavailable",
            "app": args.app,
            "recent_active": 0,
            "matched": 0,
            "threads": [],
            "warnings": sorted(set(warnings)),
        }
    if query:
        entries = [
            e
            for e in entries
            if any(query in normalize(str(e.get(k) or "")) for k in ("id", "title", "project"))
        ]
    if args.app == "codex":
        recent_status(entries, warnings)
    entries.sort(key=lambda e: e["updated"], reverse=True)
    now = datetime.now(timezone.utc)
    active = []
    for entry in entries:
        entry["signal"] = "no_live_signal"
        if entry.get("status") in (
            "inProgress",
            "CASCADE_RUN_STATUS_RUNNING",
            "BRIDGE_BUSY",
        ) or entry.get("busy"):
            entry["signal"] = "stale_or_unknown"
            if (
                entry["updated"]
                and -60 <= (now - datetime.fromisoformat(entry["updated"])).total_seconds() <= 1800
            ):
                entry["signal"] = "recent_activity"
                active.append(entry)
    exact = [
        e
        for e in entries
        if e["id"] == args.query or (bool(query) and normalize(e["title"]) == query)
    ]
    if query:
        choices = exact or entries
    else:
        choices = active or entries
    selected = len(choices) == 1 and bool(query or active)
    return {
        "status": "selected" if selected else "candidates" if choices else "no_match",
        "app": args.app,
        "recent_active": len(active),
        "matched": len(choices),
        "threads": [display(v) for v in choices[: args.limit]],
        "warnings": sorted(set(warnings)),
    }


def register(sub: Any) -> None:
    brief = sub.add_parser(
        "focus", help="Find the likely current workspace task without reading messages"
    )
    brief.add_argument("app", choices=("codex", "agy"))
    brief.add_argument("--query", default="")
    brief.add_argument("--limit", type=int, default=4)
    brief.set_defaults(archived=False, subagents=False)
    for action in ("threads", "history"):
        parser = sub.add_parser(
            action, help="Find local chats" if action == "threads" else "Read one chat"
        )
        parser.add_argument("app", choices=("codex", "agy"))
        parser.add_argument("--limit", type=int, default=12)
        parser.add_argument(
            "--archived", action="store_true", help="Include archived conversations"
        )
        parser.add_argument("--subagents", action="store_true")
        if action == "threads":
            parser.add_argument("--query", default="", help="Title or ID substring")
            parser.add_argument("--project", default="")
            parser.add_argument("--offset", type=int, default=0)
        else:
            parser.add_argument("id", nargs="?")
            parser.add_argument(
                "--id", dest="by_id", help="Exact session ID (alternative to positional ID)"
            )
            parser.add_argument("--title", help="Exact, unique title only")
            parser.add_argument(
                "--find", default="", help="Literal match inside the selected window"
            )
            parser.add_argument("--before", help="Use next_before from the previous page")
            parser.add_argument(
                "--progress", action="store_true", help="Include Codex progress updates"
            )


def page(args: argparse.Namespace, key: str, source: str, items: list[Data]) -> Data:
    prefix = f"{source}:{key}:"
    stop = None
    if args.before:
        match = re.fullmatch(re.escape(prefix) + r"(\d{1,20}):(\d{1,12})", args.before)
        if not match:
            raise Missing("Use a cursor from the same window and source")
        stop = (int(match[1]), int(match[2]))
    batch: list[Data] = []
    total = 0
    more = False
    for item in reversed(items):
        body = safe(item["text"])
        if not body or args.find.casefold() not in body.casefold():
            continue
        n = (len(body) + CHUNK - 1) // CHUNK
        for i in range(n - 1, -1, -1):
            if stop and (item["seq"], i) >= stop:
                continue
            text = body[i * CHUNK : (i + 1) * CHUNK]
            if len(batch) >= args.limit or total + len(text) > MAX_PAGE:
                more = True
                break
            total += len(text)
            batch.append(dict(item, text=text, part=i + 1, parts=n))
        if more:
            break
    batch.reverse()
    cursor = f"{prefix}{batch[0]['seq']}:{batch[0]['part'] - 1}" if more else None
    return {"messages": batch, "next_before": cursor}


def dispatch(args: argparse.Namespace) -> Data:
    if not 1 <= args.limit <= 50:
        raise Missing("Use --limit 1..50")
    warnings: list[str] = []
    records = (codex_catalog if args.app == "codex" else agy_catalog)(args.subagents, warnings)
    entries = sorted(
        [
            v
            for v in records.values()
            if not v.get("_excluded") and (args.archived or not v.get("archived"))
        ],
        key=lambda x: x["updated"],
        reverse=True,
    )
    if args.action == "focus":
        return focus(args, entries, warnings, bool(records))
    if args.action == "threads":
        if args.offset < 0:
            raise Missing("Offset must be non-negative")
        selected = [
            display(v)
            for v in entries
            if (
                args.query.casefold() in v["title"].casefold()
                or args.query.casefold() in v["id"].casefold()
            )
            and args.project.casefold() in str(v.get("project") or "").casefold()
        ]
        end = args.offset + args.limit
        return {
            "status": "ok" if records else "index_unavailable",
            "app": args.app,
            "total": len(selected),
            "threads": selected[args.offset : end],
            "next_offset": end if end < len(selected) else None,
            "warnings": sorted(set(warnings)),
        }
    if args.id and args.by_id:
        raise Missing("Provide only one ID")
    args.id = args.id or args.by_id
    if bool(args.id) == bool((args.title or "").strip()):
        raise Missing("Select one exact conversation ID or --title")
    if args.id and not ID.fullmatch(args.id):
        raise Missing("Invalid conversation ID")
    matches = (
        [v for v in entries if v["id"] == args.id]
        if args.id
        else [v for v in entries if v["title"].casefold() == args.title.strip().casefold()]
    )
    if len(matches) > 1:
        return {
            "status": "ambiguous",
            "candidates": [display(v) for v in matches[:20]],
            "messages": [],
        }
    if args.id and args.id in records and not matches:
        return {
            "status": "excluded",
            "messages": [],
            "hint": "Use --archived or --subagents only for an explicitly requested window",
        }
    if not matches and args.id and args.id not in records:
        # Some versions retain the transcript even after the summary is pruned.
        matches = [{"id": args.id, "title": "", "archived": None}]
        warnings.append("not_in_catalog")
    if not matches:
        return {
            "status": "not_found" if records else "index_unavailable",
            "messages": [],
            "warnings": warnings,
        }
    row = matches[0]
    key = row["id"]
    source, items = (
        codex_messages(row, args.progress, warnings)
        if args.app == "codex"
        else agy_messages(key, warnings)
    )
    status = (
        "ok"
        if items
        else "history_unavailable"
        if key in records or len(warnings) > 1
        else "not_found"
    )
    result = {
        "status": status,
        "app": args.app,
        "thread": display(row),
        "source": source,
        "warnings": sorted(set(warnings)),
        "supplemented": sum(bool(m.get("origin")) for m in items)
        if source in {"agy-steps", "codex-items"}
        else 0,
        "coverage": "unavailable"
        if not items
        else "partial"
        if set(warnings) - {"history_supplemented"}
        else "observed",
        "visible_items": len(items),
    }
    if items:
        result.update(page(args, key, source, items))
    else:
        result.update(messages=[], next_before=None)
    return result


def handle(args: argparse.Namespace) -> int:
    try:
        result = dispatch(args)
    except (Missing, OSError, sqlite3.Error, ValueError, TypeError, KeyError) as exc:
        result = {
            "status": "failed",
            "error": str(exc) if isinstance(exc, Missing) else type(exc).__name__,
        }
    print(json.dumps(result, ensure_ascii=False))
    return 0 if result["status"] in {"ok", "selected", "candidates", "no_match"} else 1
