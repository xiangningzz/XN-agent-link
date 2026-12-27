"""Local fixture. No accounts or external binaries."""

import json
import os
import sys
import time
from pathlib import Path

target = sys.argv[1]
if "--help" in sys.argv:
    if target == "agy":
        print(
            "--mode --input-format stream-json --output-format --disable-slash-commands "
            "--sandbox --conversation --project --model --effort"
        )
    else:
        print("--json --sandbox --ephemeral --skip-git-repo-check --model --config")
elif len(sys.argv) > 2 and sys.argv[2] == "models":
    print("Fetching available models...")
    print("gemini-4-neon-high\tGemini Neon (High)")
    print("gemini-4-neon-xhigh\tGemini Neon (XHigh)")
elif "--version" in sys.argv:
    print("codex 0.1.0")
else:
    assert os.environ.get("AGENT_LINK_CHILD") == "1"
    assert "CODEX_THREAD_ID" not in os.environ
    text = sys.stdin.buffer.read().decode()
    if "SLEEP_JOB" in text:
        Path("awake").touch()
        time.sleep(25)
    if "FAIL_JOB" in text:
        print("login required: DO_NOT_LOG_THIS", file=sys.stderr)
        sys.exit(1)
    if "QUOTA_JOB" in text:
        print("You've hit your usage limit: SECRET_URL", file=sys.stderr)
        sys.exit(1)
    if target == "agy":
        event = json.loads(text)
        assert event["event"] == "user"
        assert "--input-format" in sys.argv
        print(
            json.dumps(
                {
                    "event": "result",
                    "result": {
                        "status": "SUCCESS",
                        "response": "测试 OK",
                        "conversation_id": "test-7",
                    },
                }
            )
        )
    else:
        assert "--ephemeral" in sys.argv and "read-only" in sys.argv
        assert "workspace-write" not in sys.argv
        print(
            json.dumps(
                {"type": "item.completed", "item": {"type": "agent_message", "text": "Answer"}}
            )
        )
        print(json.dumps({"type": "turn.completed"}))
