"""No account, desktop, network, credentials or model requests in these tests."""

from __future__ import annotations

import argparse
import io
import json
import os
import sys
import tempfile
import time
import unittest
import uuid
from contextlib import redirect_stdout
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import app_listener as app  # noqa: E402
import relay  # noqa: E402


class LiveRouting(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.home = self.root / "state"
        self.sid = str(uuid.uuid4())
        self.other = str(uuid.uuid4())
        self.row = {"id": self.sid, "project": "test", "busy": False}
        self.parser = argparse.ArgumentParser()
        relay.register(self.parser.add_subparsers(dest="action"))
        for ctx in (
            patch.dict(os.environ, {"AGENT_LINK_CHILD": "", "XN_LINK_CHILD": ""}),
            patch.object(app, "QUEUE", self.root / "inbox"),
            patch.object(app, "APP", self.root / "sidecars" / "agent-link"),
            patch.object(relay, "check_session", return_value=self.row),
        ):
            ctx.start()
            self.addCleanup(ctx.stop)
        app.QUEUE.mkdir()
        app.atomic(app.QUEUE / "health.json", {"protocol": 1, "time": time.time()})

    def call(self, *argv):
        args = self.parser.parse_args(argv)
        with redirect_stdout(io.StringIO()) as stdout:
            code = relay.handle(args, self.home)
        return code, json.loads(stdout.getvalue().splitlines()[-1])

    def test_account_settings_preserved(self):
        cfg = self.root / "config.json"
        app.atomic(cfg, {"plugins": {"other": 5}, "sidecars": {"existing": {"enabled": True}}})
        with patch.object(relay.sys, "executable", str(Path(sys.executable))):
            relay.install(True)
        spec = app.read(app.APP / "sidecar.json")
        self.assertNotIn("agent_permissions", spec)
        self.assertTrue(app.read(cfg)["sidecars"]["agent-link"]["enabled"])
        relay.install(False)
        data = app.read(cfg)
        self.assertFalse(data["sidecars"]["agent-link"]["enabled"])
        self.assertTrue(data["sidecars"]["existing"]["enabled"])
        self.assertEqual(data["plugins"], {"other": 5})

    def test_ambiguous_target_fails_closed(self):
        with self.assertRaises(relay.Problem):
            relay.destination(self.home, "agy", None)
        self.call("relay", "bind", "agy", self.sid)
        self.assertEqual(relay.destination(self.home, "agy", None), self.sid)
        self.call("relay", "bind", "agy", self.other)
        with self.assertRaises(relay.Problem):
            relay.destination(self.home, "agy", None)
        self.assertEqual(relay.destination(self.home, "agy", self.other), self.other)
        self.call("relay", "unbind", "agy", self.sid)
        with self.assertRaises(relay.Problem):
            relay.require_binding(self.home, "agy", self.sid)

    def test_busy_or_wrong_scope_rejected(self):
        self.call("relay", "bind", "agy", self.sid)
        self.row["busy"] = True
        with self.assertRaisesRegex(relay.Problem, "busy"):
            self.call("send", "agy", self.sid, "text")
        self.row["project"] = "another"
        with self.assertRaisesRegex(relay.Problem, "project"):
            self.call("send", "agy", self.sid, "text")

    def test_wrong_receipt_or_stale_reply(self):
        tag = "AL-token-RESULT"
        items = [
            {"role": "assistant", "seq": 10, "text": tag + " old"},
            {"role": "user", "seq": 11, "text": tag + " echo"},
            {"role": "assistant", "seq": 12, "text": tag + "2 answer"},
        ]
        self.assertIsNone(relay.receipt(items, 10, tag))
        items.append({"role": "assistant", "seq": 13, "text": tag + "\ncorrect"})
        self.assertEqual(relay.receipt(items, 10, tag), "correct")
        self.assertIsNone(
            relay.receipt([dict(items[-1], text="AL-token-ACK no")], 10, "AL-token-ACK")
        )

    def test_exactly_one_callback(self):
        self.call("relay", "bind", "agy", self.sid)
        self.call("relay", "bind", "codex", self.other)
        key = "a" * 16
        folder = self.home / "deliveries" / key
        folder.mkdir(parents=True)
        relay.heartbeat(
            folder,
            {"id": key, "session": self.sid, "to": "agy", "return_to": self.other, "timeout": 10},
            "queued",
        )
        responses = [
            [],
            [{"role": "assistant", "seq": 2, "text": f"AL-{key}-RESULT hello"}],
            [],
            [{"role": "assistant", "seq": 5, "text": f"AL-{key}-ACK OK"}],
        ]
        with (
            patch.object(relay, "messages", side_effect=responses),
            patch.object(relay, "push_app") as a,
            patch.object(relay, "push_codex") as c,
            patch.object(time, "sleep"),
        ):
            self.assertEqual(relay.run(self.home, folder, "request"), 0)
            self.assertEqual(a.call_count, 1)
            self.assertEqual(c.call_count, 1)
            self.assertEqual(c.call_args.args[0], self.other)
            self.assertIn("hello", c.call_args.args[1])
            self.assertEqual(relay.report(folder)["ack"], "OK")
            with self.assertRaises(FileExistsError):
                relay.run(self.home, folder, "request")

    def test_declines_expired_or_unknown_queue_entry(self):
        path = app.QUEUE / ("a" * 16 + ".out")
        for expires in [time.time() - 1, time.time() + 10]:
            app.atomic(path, {"session": self.sid, "text": "[Agent Link text]", "expires": expires})
            with patch.object(app, "api") as api:
                app.transmit(path)
                api.assert_not_called()
            self.assertEqual(app.read(path.with_suffix(".ack"))["status"], "rejected")

    def test_listener_passes_only_addressed_argv(self):
        self.call("relay", "bind", "agy", self.sid)
        path = app.QUEUE / ("a" * 16 + ".out")
        text = "[Agent Link text] 你好 | & (test)"
        app.atomic(path, {"session": self.sid, "text": text, "expires": time.time() + 10})
        with (
            patch.object(app, "api", return_value=["agentapi"]),
            patch.object(
                app.subprocess,
                "run",
                return_value=SimpleNamespace(returncode=0, stdout=b'{"response":{}}'),
            ) as run,
        ):
            app.transmit(path)
            app.transmit(path)
            self.assertEqual(run.call_count, 1)
            cmd = run.call_args.args[0]
            self.assertEqual(cmd[1], "send-message")
            self.assertEqual(cmd[-2:], [self.sid, text])
            self.assertNotIn("new-conversation", cmd)
            self.assertFalse(run.call_args.kwargs.get("shell", False))
        self.assertEqual(app.read(path.with_suffix(".ack"))["status"], "accepted")

    def test_codex_preserves_thread(self):
        with (
            patch.object(relay.providers, "probe", return_value=(["codex"], {})),
            patch.object(relay.subprocess, "Popen") as popen,
        ):
            relay.push_codex(self.sid, "note", self.root)
            self.assertEqual(popen.call_args.args[0][-3:], ["resume", self.sid, "-"])
            self.assertIn("read-only", popen.call_args.args[0])

    def test_blank_role_not_dispatched(self):
        self.call("relay", "bind", "agy", self.sid)
        for role in ("review", "execute"):
            args = argparse.Namespace(edit=False, role=role, to="agy", session=None, text="   ")
            with patch.object(relay, "handle") as handle, self.assertRaises(relay.Problem):
                relay.forward(args, self.home)
            handle.assert_not_called()

    def test_retry_io_only(self):
        path = app.QUEUE / "file.json"
        original = Path.replace
        remaining = [1, 2, 3]

        def replace(a, b):
            if remaining:
                remaining.pop()
                raise PermissionError()
            return original(a, b)

        with patch.object(Path, "replace", replace), patch.object(time, "sleep"):
            app.atomic(path, {"value": 2})
        with (
            path.open("rb") as stream,
            patch.object(Path, "open", side_effect=[PermissionError(), stream]),
        ):
            self.assertEqual(app.read(path)["value"], 2)
        with patch.object(app, "atomic", side_effect=PermissionError()):
            app.tick(app.QUEUE / "pulse.json")
        app.tick(app.QUEUE / "pulse.json")
        self.assertEqual(app.read(app.QUEUE / "pulse.json")["protocol"], 1)

    def test_callback_lock_wait_and_total_timeout(self):
        meta = {"to": "agy", "id": "b" * 16, "return_to": self.sid, "session": self.other}
        from contextlib import nullcontext

        with (
            patch.object(relay.store, "lock", side_effect=[relay.Problem("busy"), nullcontext()]),
            patch.object(relay, "deliver", return_value="OK") as send,
            patch.object(time, "sleep"),
        ):
            self.assertEqual(relay.transmit(self.home, self.root, meta, "notice", True, 10), "OK")
            self.assertEqual(send.call_count, 1)
            self.assertEqual(meta["status"], "return_wait")
        with (
            patch.object(relay.store, "lock", side_effect=relay.Problem("busy")),
            patch.object(relay, "deliver") as send,
            patch.object(time, "monotonic", side_effect=[0, 2]),
        ):
            with self.assertRaises(relay.Problem):
                relay.transmit(self.home, self.root, meta, "notice", True, 1)
            send.assert_not_called()

    def test_no_silent_new_session(self):
        ask = argparse.Namespace(edit=False, role="ask", session=None, to="agy")
        with patch.object(relay.subprocess, "Popen") as popen:
            with self.assertRaises(relay.Problem):
                relay.forward(ask, self.home)
            popen.assert_not_called()
        with patch.dict(os.environ, {"AGENT_LINK_CHILD": "1"}), self.assertRaises(relay.Problem):
            self.call("send", "agy", self.sid, "test")

    def ask_named(self, target="agy", hint="收益插件", **options):
        request = dict(
            to=target,
            window=hint,
            session=None,
            message="请核对",
            role="ask",
            timeout=20,
            background=False,
            return_to=None,
        )
        args = argparse.Namespace(**{**request, **options})
        with redirect_stdout(io.StringIO()) as output:
            code = relay.forward(args, self.home)
        return code, json.loads(output.getvalue().splitlines()[-1])

    def test_auto_bind_both_directions_and_reuse(self):
        self.row["title"] = "修复 X 收益插件 Bug"
        entries = {self.sid: self.row}
        inbox: list[relay.Data] = []

        def respond(sid, text, *unused):
            self.assertEqual(sid, self.sid)
            key = text.split("]")[0].split()[-1]
            inbox.append(
                dict(seq=len(inbox) + 1, role="assistant", text="AL-" + key + "-RESULT OK")
            )

        with (
            patch.object(relay.hist, "agy_catalog", return_value=entries),
            patch.object(relay.hist, "codex_catalog", return_value=entries),
            patch.object(relay, "messages", side_effect=lambda *_: list(inbox)),
            patch.object(relay, "push_app", side_effect=respond) as a,
            patch.object(relay, "push_codex", side_effect=respond) as c,
            patch.object(time, "sleep"),
        ):
            for name in ("agy", "codex"):
                code, result = self.ask_named(name, "x收益插件")
                self.assertEqual((code, result["status"], result["answer"]), (0, "done", "OK"))
                self.assertEqual(result["auto_paired"], [name])
                self.assertEqual(self.ask_named(name, self.sid)[1]["auto_paired"], [])
                self.assertEqual(relay.destination(self.home, name, None), self.sid)
            self.assertEqual((a.call_count, c.call_count), (2, 2))

    def test_duplicate_or_missing_name_never_dispatches(self):
        self.row["title"] = "收益插件"
        entries = {
            self.sid: self.row,
            self.other: dict(self.row, id=self.other, project="other", busy=True),
        }
        with (
            patch.object(relay.hist, "agy_catalog", return_value=entries),
            patch.object(relay, "run") as run,
        ):
            result = self.ask_named()[1]
            self.assertEqual(result["status"], "ambiguous")
            self.assertFalse(result["sent"])
            self.assertEqual(len(result["candidates"]), 2)
            self.assertEqual(self.ask_named(hint="不存在的窗口")[1]["status"], "not_found")
            self.assertFalse((self.home / "routes").exists())
            run.assert_not_called()
            self.assertEqual(relay.window_matches("agy", "收益插件", "test"), [self.row])

    def test_original_default_is_not_hijacked(self):
        self.call("relay", "bind", "agy", self.sid)
        self.row.update(id=self.other, title="另一个窗口")
        self.assertEqual(relay.prepare_named(self.home, "agy", self.row, None), ["agy"])
        self.assertEqual(relay.destination(self.home, "agy", None), self.sid)
        self.assertTrue(relay.linked(self.home, "agy", self.other).is_file())

    def test_no_binding_when_offline_busy_or_mismatched(self):
        self.row["title"] = "收益插件"
        with (
            patch.object(relay.hist, "agy_catalog", return_value={self.sid: self.row}),
            patch.object(relay, "run") as run,
        ):
            with (
                patch.object(relay, "healthy", return_value=False),
                self.assertRaises(relay.Problem),
            ):
                self.ask_named()
            self.row["busy"] = True
            with self.assertRaises(relay.Problem):
                self.ask_named()
            self.row["busy"] = False
            with self.assertRaises(relay.Problem):
                relay.prepare_named(self.home, "agy", dict(self.row, project="changed"), None)
            with self.assertRaises(relay.Problem):
                self.ask_named(session=self.sid)
            with self.assertRaises(relay.Problem):
                self.ask_named(message="  ")
            self.assertFalse((self.home / "routes").exists())
            run.assert_not_called()

    def test_async_return_binds_only_specified_source(self):
        self.row["title"] = "收益插件"
        with (
            patch.object(relay.hist, "agy_catalog", return_value={self.sid: self.row}),
            patch.object(relay.subprocess, "Popen") as proc,
        ):
            proc.return_value.stdin = io.BytesIO()
            code, result = self.ask_named(background=True, return_to=self.other)
            self.assertEqual((code, result["auto_paired"]), (0, ["agy", "codex"]))
            self.assertEqual(result["return_to"], self.other)
            self.assertTrue(relay.linked(self.home, "codex", self.other).is_file())
            self.assertTrue((app.QUEUE / (self.sid + ".bound")).is_file())
            proc.assert_called_once()

    def test_incomplete_index_does_not_guess(self):
        def incomplete(_, warnings):
            warnings.append("incomplete")
            return {self.sid: dict(self.row, title="收益插件")}

        with patch.object(relay.hist, "agy_catalog", side_effect=incomplete):
            with self.assertRaises(relay.Problem):
                self.ask_named()
            self.assertEqual(relay.window_matches("agy", self.sid, None)[0]["id"], self.sid)


if __name__ == "__main__":
    unittest.main()
