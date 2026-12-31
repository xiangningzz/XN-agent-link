"""Synthetic, local-only fixtures for both providers' history adapters."""

from __future__ import annotations

import argparse
import json
import os
import sqlite3
import sys
import tempfile
import time
import unittest
from contextlib import closing
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import conversation_history as hist  # noqa: E402


def run(*args):
    parser = argparse.ArgumentParser()
    hist.register(parser.add_subparsers(dest="action", required=True))
    return hist.dispatch(parser.parse_args(args))


def encode(n):
    if n < 128:
        return bytes([n])
    return bytes([(n & 127) | 128]) + encode(n >> 7)


def field(tag, content):
    return encode((tag << 3) + 2) + encode(len(content)) + content


def step(kind, text):
    outer, inner = (19, 2) if kind == 14 else (20, 1)
    return (
        b"\x08"
        + encode(kind)
        + field(5, b"hidden")
        + field(outer, field(inner, text.encode()) + field(45, b"private"))
    )


class HistoryTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.base = Path(temp.name)
        self.cx = self.base / "cx"
        self.cx.mkdir()
        self.app = self.base / "app"
        self.app.mkdir()
        self.cli = self.base / "cli"
        self.cli.mkdir()
        self.index = self.app / "conversation_summaries.db"
        self.index2 = self.cli / self.index.name
        for m in (
            patch.dict(os.environ, {"CODEX_HOME": str(self.cx)}),
            patch.object(hist, "agy_roots", return_value=[self.index, self.index2]),
        ):
            m.start()
            self.addCleanup(m.stop)
        with closing(sqlite3.connect(self.cx / "state_5.sqlite")) as db:
            db.execute("create table threads(id,name,title,updated_at,cwd,archived,source)")
            db.executemany(
                "insert into threads values(?,?,?,?,?,?,?)",
                [
                    (
                        k,
                        t,
                        "old",
                        index,
                        "/demo",
                        int(k == "gone"),
                        "subagent" if k == "sub" else "vscode",
                    )
                    for index, (k, t) in enumerate(
                        [
                            ("one", "同名"),
                            ("two", "同名"),
                            ("three", "窗口名"),
                            ("gone", "归档"),
                            ("sub", "child"),
                        ]
                    )
                ],
            )
            db.commit()
        self.items = self.cx / "thread_history_1.sqlite"
        with closing(sqlite3.connect(self.items)) as db:
            db.execute("create table thread_items(thread_id,item_type,item_json,rollout_ordinal)")
            examples: list[tuple[str, hist.Data]] = [
                (
                    "one",
                    {
                        "type": "userMessage",
                        "content": [
                            {"type": "text", "text": "问题"},
                            {"type": "image", "url": "hidden"},
                        ],
                    },
                ),
                ("one", {"type": "commandExecution", "text": "private"}),
                ("one", {"type": "agentMessage", "text": "progress", "phase": "commentary"}),
                ("one", {"type": "reasoning", "text": "private"}),
                ("one", {"type": "agentMessage", "text": "中文答案🔗", "phase": "final_answer"}),
                ("two", {"type": "agentMessage", "text": "different answer"}),
                ("three", {"type": "agentMessage", "text": "password=NotToShow"}),
            ]
            db.executemany(
                "insert into thread_items values(?,?,?,?)",
                [(key, v["type"], json.dumps(v), i) for i, (key, v) in enumerate(examples)],
            )
            db.commit()

    def test_identity_and_ambiguity(self):
        matches = run("history", "codex", "--title", "同名")
        self.assertEqual(matches["status"], "ambiguous")
        self.assertEqual(len(matches["candidates"]), 2)
        self.assertNotIn("answer", str(matches))
        self.assertEqual(run("threads", "codex", "--query", "窗口")["threads"][0]["id"], "three")
        self.assertEqual(run("threads", "codex")["total"], 3)
        self.assertEqual(run("threads", "codex", "--archived", "--subagents")["total"], 5)
        self.assertEqual(
            run("history", "codex", "gone", "--archived")["status"], "history_unavailable"
        )

    def test_focus_separates_current_turn_from_stale_status(self):
        with closing(sqlite3.connect(self.items)) as db:
            db.execute("create table thread_turns(thread_id,status,rollout_ordinal,started_at)")
            db.executemany(
                "insert into thread_turns values(?,?,?,?)",
                [
                    ("one", "inProgress", 1, time.time()),
                    ("one", "completed", 2, time.time()),
                    ("two", "inProgress", 1, 1),
                    ("three", "inProgress", 3, time.time()),
                ],
            )
            db.commit()
        current = run("focus", "codex")
        self.assertEqual(current["threads"][0]["id"], "three")
        self.assertEqual(current["status"], "selected")
        self.assertNotIn("messages", current)
        self.assertEqual(run("focus", "codex", "--query", "同名")["status"], "candidates")

    def test_focus_short_hint_and_competing_sessions(self):
        with closing(sqlite3.connect(self.index)) as db:
            db.execute(
                "create table conversation_summaries(conversation_id,title,status,last_modified_time)"
            )
            for k, title in (("chat1", "修复 Auth 登录 Bug"), ("chat2", "导出报表功能")):
                db.execute(
                    "insert into conversation_summaries values(?,?,?,?)",
                    (k, title, "CASCADE_RUN_STATUS_RUNNING", time.time()),
                )
            db.commit()
        self.assertEqual(run("focus", "agy", "--query", "auth登录")["threads"][0]["id"], "chat1")
        self.assertEqual(run("focus", "agy")["status"], "candidates")
        self.assertEqual(run("focus", "agy", "--query", "unrelated")["status"], "no_match")

    def test_visible_and_pages(self):
        before = self.items.read_bytes()
        data = run("history", "codex", "one", "--limit", "1")
        self.assertEqual(data["messages"][0]["text"], "中文答案🔗")
        self.assertEqual(data["visible_items"], 2)
        older = run("history", "codex", "one", "--before", data["next_before"])
        self.assertEqual(older["messages"][0]["text"], "问题")
        self.assertIsNone(older["next_before"])
        self.assertEqual(run("history", "codex", "one", "--progress")["visible_items"], 3)
        self.assertEqual(run("history", "codex", "one", "--find", "different")["messages"], [])
        self.assertEqual(self.items.read_bytes(), before)
        with self.assertRaises(hist.Missing):
            run("history", "codex", "two", "--before", data["next_before"])

    def test_secret_and_traversal(self):
        self.assertNotIn("NotToShow", str(run("history", "codex", "--title", "窗口名")))
        with self.assertRaises(hist.Missing):
            run("history", "agy", "../escape")
        with self.assertRaises(hist.Missing):
            run("history", "codex")

    def test_long_text(self):
        text = "长文😊" * 15500
        args = argparse.Namespace(before=None, find="", limit=2)
        parts: list[str] = []
        for _ in range(8):
            page = hist.page(args, "one", "test", [dict(seq=1, text=text)])
            parts = [v["text"] for v in page["messages"]] + parts
            args.before = page["next_before"]
            if not args.before:
                break
        self.assertEqual("".join(parts), text)

    def test_explicit_selector_and_hidden_threads(self):
        self.assertEqual(
            run("history", "codex", "--id", "one", "--limit", "1")["messages"][0]["text"],
            "中文答案🔗",
        )
        self.assertEqual(run("history", "codex", "--id", "sub")["status"], "excluded")
        self.assertEqual(run("history", "codex", "--id", "gone")["status"], "excluded")
        with self.assertRaises(hist.Missing):
            run("history", "codex", "--title", "  ")
        with self.assertRaises(hist.Missing):
            run("history", "codex", "one", "--id", "two")

    def test_jsonl_completed_events_only(self):
        path = self.base / "rollout.jsonl"
        events = [{"type": "session_meta", "payload": {"id": "chat"}}]
        for key, kind in [
            ("chat", "UserMessage"),
            ("other", "AgentMessage"),
            ("chat", "AgentMessage"),
            ("chat", "Reasoning"),
        ]:
            events.append(
                {
                    "type": "event_msg",
                    "payload": {
                        "thread_id": key,
                        "type": "item_completed",
                        "item": {
                            "type": kind,
                            "content": [{"type": "Text", "text": key + " " + kind}],
                        },
                    },
                }
            )
        path.write_text("".join(json.dumps(e) + "\n" for e in events), encoding="utf8")
        self.assertEqual(
            [m["text"] for m in hist.codex_log(path, "chat", False)],
            ["chat UserMessage", "chat AgentMessage"],
        )

    def test_codex_jsonl_and_identity(self):
        folder = self.cx / "sessions"
        folder.mkdir()
        path = folder / "rollout-extra.jsonl"
        events = [
            ("session_meta", {"id": "extra"}),
            ("response_item", {"role": "developer", "text": "private"}),
            ("event_msg", {"type": "user_message", "message": "old question"}),
            ("event_msg", {"type": "agent_message", "message": "old answer"}),
        ]
        path.write_text(
            "".join(json.dumps(dict(type=k, payload=v)) + "\n" for k, v in events) + "{",
            encoding="utf8",
        )
        self.assertEqual(run("history", "codex", "extra")["visible_items"], 2)
        self.assertEqual(hist.codex_log(path, "other", False), [])

    def test_native_merged_catalog(self):
        for i, p in enumerate((self.index, self.index2)):
            with closing(sqlite3.connect(p)) as db:
                db.execute(
                    "create table conversation_summaries(conversation_id,title,last_modified_time)"
                )
                db.execute(
                    "insert into conversation_summaries values('chat',?,?)",
                    ("specific" if not i else "", i),
                )
                db.commit()
        folder = self.cli / "conversations"
        folder.mkdir()
        with closing(sqlite3.connect(folder / "chat.db")) as db:
            db.execute("create table trajectory_meta(cascade_id)")
            db.execute("insert into trajectory_meta values('chat')")
            db.execute("create table steps(idx,step_type,status,step_format,step_payload)")
            db.executemany(
                "insert into steps values(?,?,?,0,?)",
                [
                    (1, 14, 3, step(14, "中文问题")),
                    (2, 15, 3, step(15, "result")),
                    (3, 15, 1, step(15, "pending")),
                    (4, 132, 3, step(15, "tool")),
                    (5, 15, 3, b"\x00"),
                ],
            )
            db.commit()
        self.assertEqual(run("threads", "agy")["total"], 1)
        result = run("history", "agy", "--title", "specific")
        self.assertEqual([m["text"] for m in result["messages"]], ["中文问题", "result"])

    def test_merged_native_and_index_repair_and_protect(self):
        self.test_native_merged_catalog()
        with closing(sqlite3.connect(self.index)) as db:
            db.execute(
                "create table conversations_fts(conversation_id,chunk_index,archived,"
                "user_step_byte_offsets,user_body,agent_step_byte_offsets,agent_body)"
            )

            def insert(chunk, offsets, body, archived=0):
                db.execute(
                    "insert into conversations_fts values('chat',?,?,null,null,?,?)",
                    (chunk, archived, offsets, body),
                )

            insert(1, "[[2,0],[3,6],[4,11],[5,16],[6,22]]", "stale\nwait\ntool\nfixed\nnew")
            insert(2, "[[7,99]]", "bad offset")
            insert(3, "[[8,0]]", "removed", 1)
            insert(4, "[[9,0]]", "later")
            db.commit()
        data = run("history", "agy", "chat")
        self.assertEqual(
            [m["text"] for m in data["messages"]], ["中文问题", "result", "fixed", "new", "later"]
        )
        self.assertEqual(data["supplemented"], 3)
        self.assertEqual(data["coverage"], "partial")
        for warning in (
            "history_source_conflict",
            "history_supplemented",
            "agy_index_step_excluded",
            "agy_invalid_index_chunk",
        ):
            self.assertIn(warning, data["warnings"])
        last = run("history", "agy", "chat", "--limit", "2")
        older = run("history", "agy", "chat", "--before", last["next_before"])
        self.assertEqual(older["messages"] + last["messages"], data["messages"])

    def test_partial_primary_always_reads_second_source(self):
        self.test_native_merged_catalog()
        with closing(sqlite3.connect(self.cli / "conversations/chat.db")) as db:
            db.execute("delete from steps where idx>1")
            db.commit()
        with closing(sqlite3.connect(self.index)) as db:
            db.execute(
                "create table conversations_fts(conversation_id,chunk_index,archived,"
                "user_step_byte_offsets,user_body,agent_step_byte_offsets,agent_body)"
            )
            db.execute(
                "insert into conversations_fts values('chat',0,0,'[[1,0]]','中文问题','[[2,0]]','补回答案')"
            )
            db.commit()
        data = run("history", "agy", "chat")
        self.assertEqual([m["text"] for m in data["messages"]], ["中文问题", "补回答案"])
        self.assertEqual(data["supplemented"], 1)
        self.assertEqual(data["messages"][1]["origin"], "agy-index")

    def test_codex_partial_database_supplemented_from_log(self):
        folder = self.cx / "sessions"
        folder.mkdir()
        events = [{"type": "session_meta", "payload": {"id": "one"}}] + [
            {"type": "event_msg", "payload": {"type": "agent_message", "message": "duplicate"}}
            for _ in range(5)
        ]
        (folder / "rollout-one.jsonl").write_text(
            "".join(json.dumps(e) + "\n" for e in events), encoding="utf8"
        )
        data = run("history", "codex", "one")
        self.assertIn("history_source_conflict", data["warnings"])
        self.assertEqual([m["seq"] for m in data["messages"]], [0, 4, 5])
        self.assertEqual(data["messages"][-1]["origin"], "codex-log")
        self.assertEqual([m["text"] for m in data["messages"] if m["seq"] == 4], ["中文答案🔗"])

    def test_text_index_uses_utf8_offsets(self):
        with closing(sqlite3.connect(self.index)) as db:
            db.execute(
                "create table conversations_fts(conversation_id,chunk_index,archived,user_step_byte_offsets,user_body,agent_step_byte_offsets,agent_body)"
            )
            db.execute(
                "insert into conversations_fts values('old',0,0,?,?,?,?)",
                (b"[[0,0],[2,4]]", "题\n续", b"[[1,0]]", "答案"),
            )
            db.commit()
        data = run("history", "agy", "old")
        self.assertEqual([m["text"] for m in data["messages"]], ["题", "答案", "续"])
        self.assertIn("index_only_may_lag", data["warnings"])

    def test_iso_handles_nonstandard_fractional_seconds(self):
        # Antigravity SQLite writes 5- and 7-digit fractional seconds; Python 3.10 requires 0/3/6.
        self.assertEqual(
            hist.iso("2026-11-21 08:10:03.7366243+00:00"), "2026-11-21T08:10:03.736624+00:00"
        )
        self.assertEqual(
            hist.iso("2026-11-22 07:42:18.91936+00:00"), "2026-11-22T07:42:18.919360+00:00"
        )
        self.assertEqual(
            hist.iso("2026-12-30T22:26:46.123456789Z"), "2026-12-30T22:26:46.123456+00:00"
        )

    def test_agy_filters_non_top_level_and_spawner_by_default(self):
        with closing(sqlite3.connect(self.index2)) as db:
            db.execute(
                "create table conversation_summaries("
                "conversation_id,title,last_modified_time,"
                "parent_conversation_id,spawner_conversation_id,non_top_level)"
            )
            db.executemany(
                "insert into conversation_summaries values(?,?,?,?,?,?)",
                [
                    ("top", "主对话", "2026-12-30 22:00:00.1234567+00:00", None, None, 0),
                    ("nested1", "子任务1", "2026-12-30 22:01:00.12345+00:00", None, None, 1),
                    ("nested2", "子任务2", "2026-12-30 22:02:00Z", None, "top", 0),
                ],
            )
            db.commit()
        self.assertEqual([t["id"] for t in run("threads", "agy")["threads"]], ["top"])
        self.assertEqual(run("threads", "agy", "--subagents")["total"], 3)
        self.assertEqual(run("history", "agy", "nested1")["status"], "excluded")

    def test_focus_reports_index_unavailable_when_missing(self):
        self.assertEqual(run("focus", "agy")["status"], "index_unavailable")

    def test_safe_redacts_oauth_and_bearer_tokens(self):
        redacted = hist.safe(
            "gho_1234567890abcdef12345 Bearer eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9"
        )
        self.assertNotIn("1234567890abcdef", redacted)
        self.assertNotIn("eyJhbGciOi", redacted)

    def test_codex_catalog_keeps_cwd_internal_and_log_fast_skip_caches(self):
        warnings: list[str] = []
        catalog = hist.codex_catalog(False, warnings)
        self.assertEqual(catalog["one"]["_cwd"], "/demo")
        self.assertNotIn("_cwd", hist.display(catalog["one"]))

        rollout = self.base / "rollout-fast.jsonl"
        rollout.write_text(
            json.dumps({"type": "session_meta", "payload": {"id": "fast"}})
            + "\n"
            + json.dumps({"type": "response_item", "payload": {"blob": "x" * 4096}})
            + "\n"
            + json.dumps(
                {"type": "event_msg", "payload": {"type": "agent_message", "message": "first"}}
            )
            + "\n",
            encoding="utf8",
        )
        first = hist.codex_log(rollout, "fast", False)
        second = hist.codex_log(rollout, "fast", False)
        self.assertEqual([m["text"] for m in first], ["first"])
        self.assertEqual(second, first)
        # Appending a new line changes size and invalidates the cache.
        with rollout.open("a", encoding="utf8") as stream:
            stream.write(
                json.dumps(
                    {
                        "type": "event_msg",
                        "payload": {"type": "agent_message", "message": "second"},
                    }
                )
                + "\n"
            )
        third = hist.codex_log(rollout, "fast", False)
        self.assertEqual([m["text"] for m in third], ["first", "second"])


if __name__ == "__main__":
    unittest.main()
