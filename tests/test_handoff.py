import argparse
import sys
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import handoff  # noqa: E402


class Handoffs(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.base = Path(tmp.name).resolve()
        self.root = self.base / "project"
        self.root.mkdir()
        self.home = self.base / "store"
        self.doc = self.root / "hello.txt"
        self.doc.write_text("release 1")
        self.parser = argparse.ArgumentParser()
        handoff.register(self.parser.add_subparsers())
        self.key = self.command("start", "--title", "检查一", "--to", "agy")["id"]

    def command(self, *args):
        ns = self.parser.parse_args(["handoff", *args])
        return handoff.dispatch(ns, self.root, self.home)

    def submit(self):
        return self.command("ready", self.key, "--file", "hello.txt", "--note", "tests OK")

    def review(self, op, rev="1", by="agy"):
        extra = [] if op == "claim" else ["--note", "checked bytes"]
        return self.command(op, self.key, "--rev", rev, "--by", by, *extra)

    def receipt(self):
        return self.command("published", self.key, "--rev", "1", "--url", "https://example.org/v1")

    def test_lifecycle_and_no_idle_dependency(self):
        self.assertTrue(self.command("wait", self.key, "--seconds", "0")["wait_expired"])
        self.submit()
        self.assertEqual(self.command("wait", self.key, "--seconds", "0")["status"], "ready")
        self.assertEqual(self.command("list", "--to", "agy")[0]["id"], self.key)
        self.assertEqual(self.command("list", "--to", "codex"), [])
        self.assertEqual(self.review("claim")["status"], "reviewing")
        self.assertEqual(self.review("approve")["status"], "approved")
        self.assertEqual(
            self.command("wait", self.key, "--until", "decision")["review"], "checked bytes"
        )
        self.assertEqual(self.receipt()["status"], "published")
        self.assertEqual(len(list((self.home / "handoffs" / self.key).glob("*.json"))), 5)
        with self.assertRaises(handoff.HandoffError):
            self.receipt()

    def test_wrong_stage_actor_and_revision(self):
        self.submit()
        for fn in (
            self.receipt,
            self.submit,
            lambda: self.review("approve"),
            lambda: self.review("claim", by="codex"),
            lambda: self.review("claim", "2"),
        ):
            with self.assertRaises(handoff.HandoffError):
                fn()
        self.review("claim")
        self.assertEqual(self.review("changes")["status"], "changes_requested")
        with self.assertRaises(handoff.HandoffError):
            self.receipt()
        self.doc.write_text("release 2")
        self.assertEqual(self.submit()["rev"], 2)
        self.review("claim", "2")
        with self.assertRaises(handoff.HandoffError):
            self.review("approve")
        self.assertEqual(self.review("approve", "2")["status"], "approved")

    def test_changed_files_invalidate_decisions(self):
        self.submit()
        self.review("claim")
        self.review("approve")
        self.doc.write_text("other")
        self.assertEqual(self.command("show", self.key)["status"], "stale")
        with self.assertRaises(handoff.HandoffError):
            self.receipt()
        self.assertEqual(self.submit()["rev"], 2)
        self.review("claim", "2")
        self.doc.rename(self.root / "moved")
        with self.assertRaises(handoff.HandoffError):
            self.review("approve", "2")

    def test_scope(self):
        (self.base / "outside").write_text("x")
        with self.assertRaises(handoff.HandoffError):
            self.command("ready", self.key, "--file", "../outside", "--note", "no")
        with self.assertRaises(handoff.HandoffError):
            self.command("show", "../outside")

    def test_only_one_claim(self):
        self.submit()

        def attempt(_):
            try:
                self.review("claim")
                return 1
            except handoff.HandoffError:
                return 0

        with ThreadPoolExecutor(max_workers=2) as pool:
            self.assertEqual(sum(pool.map(attempt, range(2))), 1)
        self.assertEqual(self.command("show", self.key)["seq"], 2)


if __name__ == "__main__":
    unittest.main()
