from __future__ import annotations

import io
import json
import os
import sqlite3
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "scripts"), str(ROOT)]
import link
import local_state as store
import providers as cli
from providers import Problem

import install

AG = "--mode --sandbox --output-format --print --disable-slash-commands"
CX = "--sandbox --json --ephemeral --skip-git-repo-check"
AG_FULL = AG + " --input-format stream-json --model --effort"
CX_FULL = CX + " --model --config"


def req(to="agy", **custom):
    return dict(
        {
            "to": to,
            "text": "sample & 汉字 | $()",
            "edit": False,
            "cwd": None,
            "session": None,
            "timeout": 10,
            "background": False,
        },
        **custom,
    )


class LinkTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve() / "with space 中文"
        self.root.mkdir()
        self.index = self.root.parent / "test.db"
        for context in (
            patch.dict(
                os.environ,
                {
                    "AGENT_LINK_HOME": str(self.root.parent / "state"),
                    "AGENT_LINK_INDEX": str(self.index),
                    "AGENT_LINK_CHILD": "",
                    "CODEX_THREAD_ID": "fixture",
                },
            ),
            patch.object(store, "workspace", return_value=self.root),
        ):
            context.start()
            self.addCleanup(context.stop)
        store.private(store.home())

    def fake(self, target):
        return [sys.executable, str(ROOT / "tests/fake_cli.py"), target]

    def test_cli_install_is_portable_and_idempotent(self):
        dest = install.install(self.root)
        self.assertEqual(dest, install.install(self.root, True))
        self.assertEqual(dest, install.install(self.root))
        runner = dest / "scripts/link.py"
        command = [sys.executable, str(runner)]

        def invoke(*args):
            return json.loads(
                subprocess.check_output(command + list(args), cwd=self.root.parent, timeout=12)
            )

        result = invoke("leave", "hello 你好")
        self.assertEqual(invoke("inbox")[0]["message"], "hello 你好")
        self.assertNotIn("message", result)
        invoke("seen", result["id"])
        self.assertEqual(invoke("inbox"), [])
        self.assertFalse((self.root / "jobs").exists())
        self.assertFalse((dest / "tests").exists())

    def test_install_refuses_overwrite(self):
        dest = install.install(self.root)
        path = dest / "SKILL.md"
        path.write_text("old")
        with self.assertRaises(ValueError):
            install.install(self.root)
        self.assertEqual(path.read_text(), "old")

    def test_invalid_paths(self):
        for value in (str(self.root.parent), "..", ".agents"):
            with self.assertRaises((ValueError, OSError, Problem)):
                store.workdir(value)
        for name in ("../hello", "b" * 13, ""):
            with self.assertRaises(Problem):
                store.job(name)
        with self.assertRaises(Problem):
            store.mail("seen", key="../../test")

    def test_link_outside_workspace(self):
        try:
            (self.root / "external").symlink_to(self.root.parent, target_is_directory=True)
        except OSError:
            self.skipTest("Local symlink creation unavailable")
        with self.assertRaises(Problem):
            store.workdir("external")

    def test_per_workspace_mail(self):
        store.mail("leave", "test")
        with patch.object(store, "workspace", return_value=self.root.parent):
            self.assertEqual(store.mail("inbox"), [])
        self.assertEqual(len(store.mail("inbox")), 1)

    def test_missing_provider(self):
        with patch.dict(os.environ, {"AGENT_LINK_AGY": "relative/path"}):
            self.assertFalse(cli.describe("agy", self.root)["ready"])

    def test_windows_npm_layout(self):
        shim = self.root / "codex.cmd"
        shim.touch()
        node = self.root / "node.exe"
        node.touch()
        script = self.root / "node_modules/@openai/codex/bin/codex.js"
        script.parent.mkdir(parents=True)
        script.touch()
        with (
            patch.object(cli, "WINDOWS", True),
            patch.dict(os.environ, {"AGENT_LINK_CODEX": str(shim)}),
        ):
            self.assertEqual(cli.locate("codex"), [str(node), str(script)])

    def test_unix_path_discovery(self):
        tool = self.root / "agy"
        tool.touch()
        tool.chmod(0o700)
        with (
            patch.object(cli, "WINDOWS", False),
            patch.dict(os.environ, {"AGENT_LINK_AGY": "", "PATH": str(self.root)}),
        ):
            self.assertEqual(cli.locate("agy"), [str(tool)])

    def test_missing_required_flags(self):
        for target, help_text in (("codex", CX), ("agy", AG)):
            with self.assertRaises(Problem):
                cli.capabilities(target, help_text.replace("--sandbox", "--sandbox-name"))

    def test_older_codex_and_edit_opt_in(self):
        caps = cli.capabilities("codex", CX)
        command, data = cli.command(req("codex"), ["codex"], caps)
        self.assertNotIn("--ignore-user-config", command)
        self.assertIn("read-only", command)
        self.assertIn("汉字", data.decode())
        with self.assertRaises(Problem):
            link.validate(req("codex", edit=True))
        command, _ = cli.command(req("codex", edit=True, cwd="."), ["codex"], caps)
        self.assertIn("workspace-write", command)

    def test_legacy_argv_requires_opt_in(self):
        caps = cli.capabilities("agy", AG)
        with self.assertRaises(Problem):
            cli.command(req(), ["agy"], caps)
        command, data = cli.command(req(allow_argv=True), ["agy"], caps)
        self.assertEqual(data, b"")
        self.assertIn("汉字", command[-1])
        with self.assertRaises(Problem):
            cli.command(req(session="x", allow_argv=True), ["agy"], caps)

    def test_recursion_blocked(self):
        with patch.dict(os.environ, {"AGENT_LINK_CHILD": "1"}), self.assertRaises(Problem):
            link.validate(req())

    def test_partial_results_rejected(self):
        for target, raw in [
            ("codex", b'{"type":"turn.completed"}'),
            ("codex", b'{"type":"turn.failed"}'),
            ("codex", b"[]"),
            ("agy", b'{"response":"not enough"}'),
            ("agy", b'{"status":"SUCCESS","response":""}'),
            ("agy", b"garbage"),
        ]:
            with self.assertRaises(Problem):
                cli.parse(target, raw)
        self.assertEqual(
            cli.parse("agy", b'{"response":"hello","status":"SUCCESS"}'), ("hello", None)
        )

    def test_no_index_degrades(self):
        with self.assertRaises(Problem):
            store.desktop()
        self.assertFalse(self.index.exists())
        with patch.object(cli, "locate", self.fake):
            self.assertTrue(cli.describe("codex", self.root)["ready"])

    def make_index(self, legacy=False):
        db = sqlite3.connect(self.index)
        try:
            db.execute(
                "create table conversation_summaries(conversation_id,status,step_count,last_modified_time,title)"
            )
            db.execute(
                "insert into conversation_summaries values('abc','CASCADE_RUN_STATUS_IDLE',6,1,'private')"
            )
            if not legacy:
                for field in ["project_id", "not_fully_idle", "killed"]:
                    db.execute("alter table conversation_summaries add column " + field)
                db.execute(
                    "update conversation_summaries set project_id='project',not_fully_idle=0,killed=0"
                )
            db.commit()
        finally:
            db.close()

    def test_legacy_index_no_resume(self):
        self.make_index(True)
        self.assertNotIn("title", store.desktop()[0])
        self.assertEqual(store.desktop(titles=True)[0]["title"], "private")
        with self.assertRaises(Problem):
            store.resume("abc", "project", "me")

    def test_session_scope_busy_and_readonly(self):
        self.make_index()
        before = self.index.read_bytes()
        with self.assertRaises(Problem):
            store.resume("abc", None, "me")
        with self.assertRaises(Problem):
            store.resume("abc", "wrong", "me")
        self.assertEqual(store.resume("abc", "project", "me"), "project")
        folder = store.home() / "jobs" / "000000000abc"
        folder.mkdir(parents=True)
        store.save(folder / "state.json", dict(id=folder.name, status="running", session="abc"))
        self.assertEqual(store.desktop()[0]["status"], "BRIDGE_BUSY")
        with self.assertRaises(Problem):
            store.resume("abc", "project", "me")
        self.assertEqual(before, self.index.read_bytes())

    def test_session_lock(self):
        with store.lock("one"):
            with self.assertRaises(Problem), store.lock("one"):
                self.fail()
        with store.lock("one"):
            pass
        lock_files = list((store.home() / "locks").glob("*.lock"))
        self.assertEqual(len(lock_files), 1)
        self.assertEqual(lock_files[0].stat().st_size, 1)

    def run_fixture(self, request):
        with patch.object(cli, "locate", self.fake), redirect_stdout(io.StringIO()) as out:
            code = link.launch(request)
        return code, json.loads(out.getvalue().splitlines()[-1])

    def test_independent_round_trips(self):
        for target in ("codex", "agy"):
            code, result = self.run_fixture(req(target))
            self.assertEqual((code, result["status"]), (0, "done"))
            self.assertEqual(result["answer"], "Answer" if target == "codex" else "测试 OK")
            folder = store.job(result["id"])
            self.assertFalse((folder / "request.json").exists())
            self.assertNotIn("sample", (folder / "state.json").read_text("utf-8"))

    def test_error_redaction(self):
        code, result = self.run_fixture(req(text="FAIL_JOB"))
        self.assertEqual((code, result["error"]), (1, "LOGIN"))
        self.assertNotIn("DO_NOT_LOG_THIS", str(result))
        code_q, result_q = self.run_fixture(req(text="QUOTA_JOB"))
        self.assertEqual((code_q, result_q["error"]), (1, "QUOTA"))
        self.assertNotIn("SECRET_URL", str(result_q))

    def test_cancel(self):
        def cancel():
            for _ in range(250):
                ready = list(store.home().glob("jobs/*/work/awake"))
                if ready:
                    (ready[0].parents[1] / "cancel").touch()
                    return
                time.sleep(0.02)

        thread = threading.Thread(target=cancel)
        thread.start()
        code, result = self.run_fixture(req(text="SLEEP_JOB"))
        thread.join()
        self.assertEqual((code, result["status"]), (2, "cancelled"))
        self.assertNotIn("answer", result)

    def test_timeout(self):
        code, result = self.run_fixture(req(text="SLEEP_JOB", timeout=5))
        self.assertEqual((code, result["status"]), (2, "timeout"))

    def test_model_effort_and_roles(self):
        # Invalid model / effort / review+edit must be rejected before dispatch.
        with self.assertRaises(Problem):
            link.validate(req("agy", model="--inject"))
        with self.assertRaises(Problem):
            link.validate(req("agy", effort="turbo"))
        with self.assertRaises(Problem):
            link.validate(req("codex", role="review", edit=True, cwd="."))
        with self.assertRaises(Problem):
            cli.command(
                req("agy", model="gemini-4-neon-high"), ["agy"], cli.capabilities("agy", AG)
            )

        agy_caps = cli.capabilities("agy", AG_FULL)
        cmd, payload = cli.command(
            req("agy", role="review", model="gemini-4-neon-xhigh", effort="xhigh"),
            ["agy"],
            agy_caps,
        )
        self.assertIn("--model", cmd)
        self.assertIn("gemini-4-neon-xhigh", cmd)
        self.assertIn("--effort", cmd)
        self.assertIn("xhigh", cmd)
        self.assertIn("plan", cmd)
        self.assertIn("Independent review task", payload.decode("utf-8"))

        cx_caps = cli.capabilities("codex", CX_FULL)
        cmd, payload = cli.command(
            req(
                "codex",
                role="execute",
                edit=True,
                cwd=".",
                model="gpt-6.3-astra",
                effort="high",
            ),
            ["codex"],
            cx_caps,
        )
        self.assertIn("--model", cmd)
        self.assertIn("gpt-6.3-astra", cmd)
        self.assertIn("-c", cmd)
        self.assertIn("model_reasoning_effort=high", cmd)
        self.assertIn("workspace-write", cmd)
        self.assertIn("Scoped execution task", payload.decode("utf-8"))

        # End-to-end fixture round trip preserves role, model, and effort in job metadata.
        code, result = self.run_fixture(
            req("agy", role="review", model="gemini-4-neon-high", effort="high")
        )
        self.assertEqual((code, result["status"]), (0, "done"))
        self.assertEqual(result["role"], "review")
        self.assertEqual(result["model"], "gemini-4-neon-high")
        self.assertEqual(result["effort"], "high")

    def test_list_models(self):
        with patch.object(cli, "locate", self.fake):
            agy = cli.list_models("agy", self.root)
            self.assertTrue(agy["available"])
            self.assertEqual(
                agy["models"],
                [
                    {"id": "gemini-4-neon-high", "label": "Gemini Neon (High)"},
                    {"id": "gemini-4-neon-xhigh", "label": "Gemini Neon (XHigh)"},
                ],
            )
            codex = cli.list_models("codex", self.root)
            self.assertTrue(codex["available"])
            self.assertIn("hint", codex)


if __name__ == "__main__":
    unittest.main()
