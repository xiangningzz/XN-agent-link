# XN-agent-link

**Let OpenAI Codex and Google Antigravity talk directly, read each other's chats, and divide execute + review work — all locally in plain language.**

[简体中文](README.md) · [Security & data flow](SECURITY.md) · [Compatibility tests](CONTRIBUTING.md) · [MIT](LICENSE)

Tired of copy-pasting between windows — having **GPT-6.3 Astra** write code, manually handing it to **Gemini Neon** to review, or switching tabs just to see what the other chat finished? **XN-agent-link** connects both tools locally with zero third-party dependencies, no extra API keys, and no GUI/mouse automation. It reuses your existing signed-in CLIs and desktop apps on demand.

---

## What it does

- **Check progress & read selected chats without switching windows**: Ask "What's Antigravity up to?" or "Where did the auth-refactor chat leave off?" — read-only local lookup, zero remote model usage, never wakes old chats.
- **Address any existing window by name, with optional auto-return**: Say "Tell Antigravity's export-feature chat to check empty fields and send the answer back here." A unique match automatically pairs and delivers quietly — no manual pre-binding and no relay chat needed.
- **Cross-model execute & review**: Let one model implement and the other audit (`APPROVE` / `NEEDS_CHANGES`), or target specific models and reasoning effort via `--new`.
- **Revision-bound task handoffs**: Track deliverables by revision and file SHA-256 instead of waiting for a chat window to go idle; any edit marks older approvals `stale`.

---

## Quick start (3 minutes)

Make sure you have **Python 3.10+** plus signed-in [Codex CLI](https://developers.openai.com/codex/cli/) and [Antigravity CLI](https://antigravity.google/docs/cli/using/) (keep the Antigravity desktop App open if you want same-window App delivery).

### 1. Install into your shared project

**Easiest way (recommended)**: Paste this into either Codex or Antigravity inside your project and approve the install step:

> Install the `agent-link` skill from https://github.com/xiangningzz/XN-agent-link into this workspace (`.agents/skills/agent-link/`) and run `doctor` to verify both Codex and Antigravity CLIs are ready.

Open a fresh chat in both apps afterward so [Codex skills](https://developers.openai.com/codex/skills/) and [Antigravity skills](https://antigravity.google/docs/skills/) pick it up.

<details>
<summary>Manual install (skill ZIP or source installer)</summary>

- **Skill ZIP**: Download the `skill` archive from **Releases**, extract it, and place the entire `agent-link` folder inside `.agents/skills/` (so `.agents/skills/agent-link/SKILL.md` exists). Back up and move any previous copy first.
- **Source installer**: Clone (`git clone https://github.com/xiangningzz/XN-agent-link.git`) or extract the `source` ZIP, replacing `../my-project` with an existing trusted workspace:

macOS / Linux:

```sh
python3 install.py --workspace "../my-project"
cd "../my-project"
python3 .agents/skills/agent-link/scripts/link.py doctor
```

Windows PowerShell:

```powershell
py -3 install.py --workspace "../my-project"
Set-Location "../my-project"
py -3 -X utf8 .agents/skills/agent-link/scripts/link.py doctor
```

</details>

### 2. Enable same-window delivery (one-time setup)

Codex delivery uses `codex exec resume`, automatically falling back to `codex queue` if the target thread is currently open in Codex Desktop. Antigravity desktop App delivery uses its official [Sidecar and agentapi](https://antigravity.google/docs/sidecars/) (`agy` CLI handles standalone `--new` jobs, model listing, and diagnostics, and does not replace the App).

After reviewing [SECURITY.md](SECURITY.md), run once from your project root:

```sh
link=.agents/skills/agent-link/scripts/link.py
python3 "$link" doctor
python3 "$link" relay install
python3 "$link" relay status
```

On Windows use `py -3 -X utf8` in place of `python3`. Once `listener: true`, you can address existing windows by name without manually pre-binding each one. Use `relay bind` if you want a fixed default window (named `--window` sends never hijack a manual default), `relay unbind` to remove a route, and `relay disable` to turn off the per-user listener.

---

## Just talk naturally

No flags to memorize. If an older chat doesn't trigger the skill automatically, prefix with `$agent-link` in Codex or `/agent-link` in Antigravity.

| From | Just say something like |
| --- | --- |
| Either | "What's the other side working on right now? Is anything stuck?" |
| Either | "Where did the auth-refactor chat leave off?" |
| Either | "Review the export code the other side just changed." |
| Codex | "Tell Antigravity's export-feature chat to verify the empty-field edge case." |
| Codex | "Send this to Antigravity's API-rate-limit chat and bring the conclusion back here when done." |
| Codex | "Implement this first, then ask Antigravity's Gemini Neon to review it." |
| Antigravity | "Ask Codex's payment-webhook chat to trace this error and send the answer back." |
| Antigravity | "Have Codex's payment-webhook chat apply this fix directly and run the tests." |
| Antigravity | "Call Codex's GPT-6.3 Astra to implement this change, then review its work here." |
| Either | "Leave a note for my next session: remember to double-check the export format." |

---

## CLI reference

Commands below assume the script prefix `.agents/skills/agent-link/scripts/link.py`. Pass multi-line text via UTF-8 stdin.

### Same-window delivery & auto-pairing (default)

| Command | Effect |
| --- | --- |
| `ask agy --window 'export feature'` | Resolve a unique existing window by title, fragment, or UUID, pair it automatically, and send quietly (use `ask codex --window '...'` for Codex). Add `--in-project` to narrow by project name or ID. |
| `ask codex --window 'payment webhook' --edit` | Explicitly user-approved live edit in an existing Codex window (also supported on `send codex <ID> --edit`). Inherits that thread's validated workspace directory; rejected for `agy` and `--role review`. |
| `ask agy` / `ask codex` | Reuse the manual default (or sole) paired window. Stops fail-closed if missing, ambiguous, or busy. |
| `send agy <ID>` / `send codex <ID>` | Address a specific paired window directly and wait for its correlated reply. |
| `... --background --return-to <ORIGIN_ID>` | Run asynchronously and return one excerpted result (up to 5500 chars) to the origin window once it goes idle (auto-pairs origin with `--window`). Finish your turn instead of blocking on your own return. |
| `receipt <16-char ID> --wait 90` | Check background delivery status and full saved answer. `done` confirms all requested legs; `queued_in_app` / `return_queued_in_app` means the message was queued into an open Codex Desktop thread via `codex queue`. |
| `relay install` / `status` / `disable` | Install, inspect, or disable the user-level App listener (re-run `relay install` after upgrading). |
| `relay bind` / `unbind <agy\|codex> <ID>` | Pin a manual default route or revoke a saved route. |

### Status, dual-source history & task handoffs

| Command | Effect |
| --- | --- |
| `focus agy` / `focus codex [--query '...']` | Activity overview (running turns updated in the last 30 min count as recent). |
| `threads codex --query 'auth'` | List local chat metadata (`--project`, `--offset`, `--archived`, `--subagents`). |
| `history agy --title 'Exact Title'` | Read selected window text (both apps accept `history <app> <ID>`, `--find`, `--before`, and Codex `--progress`). Reconciles primary + secondary local stores by position, fast-skips oversized non-chat Codex rollout lines with in-memory caching, and flags `supplemented` / `coverage=partial`. |
| `handoff start / ready / list / show / claim / changes / approve / wait / published` | Revision-bound delivery tracking with per-file SHA-256 checks; any file edit turns status `stale` so old approvals cannot ship. |

### Standalone `--new` CLI sessions, models & utilities

Plain `ask` now targets a paired existing window by default. Pass `--new` whenever you explicitly want an isolated CLI session or per-call overrides:

```sh
link=.agents/skills/agent-link/scripts/link.py
python3 "$link" models agy
printf '%s\n' 'Reply with PONG. No tools.' | python3 "$link" ask agy --new --model gemini-4-neon-high
printf '%s\n' 'Reply with PONG. No tools.' | python3 "$link" ask codex --new
```

| Command / flag | Effect |
| --- | --- |
| `doctor` | Check CLIs, flags, listener, and optional desktop index without billing. |
| `models [agy\|codex]` | List locally advertised Antigravity model IDs without billing. |
| `--new --model <ID> --effort <level>` | Select model (`gemini-4-neon-high`, `gpt-6.3-astra`) and effort (`none\|low\|medium\|high\|xhigh\|max`) for an explicit `--new` session. |
| `--role review\|execute\|ask` | `review` enforces read-only structured review (`APPROVE / NEEDS_CHANGES`, rejects `--edit`); `execute` requests a reviewable change & verification summary. |
| `--new --cwd src [--edit]` | Scope a standalone task to a project subdirectory; add `--edit` only in an explicitly authorized copy. |
| `list`, `get <12-char ID>`, `wait`, `stop` | Inspect, wait on, or stop `--new` background jobs (stopping does not revert edits). |
| `leave`, `inbox`, `seen <NOTE_ID>` | Local offline notes; no model invocation. |
| `desktop [--titles]` / `desktop --id <ID> --watch 120` | Read-only Antigravity summary status or bounded watch. |

---

## Compatibility & good to know

| Host / feature | Evidence for 0.3.3 |
| --- | --- |
| Windows, Python 3.12.10 | Live CLI round trips on Codex 0.177.1 & 0.178.0-alpha.3; Antigravity streaming input, background jobs, read-only `focus`/`threads`/`history` (with pagination & dual-source reconciliation), task handoffs, and desktop same-window relay + `--window` auto-pairing verified with agy 1.6.6 and Antigravity App. |
| macOS & Linux | Portable implementation and offline CI test matrix; live account integration still needs confirmation on these hosts. |
| Codex & Antigravity CLIs | Feature-probed via `--help` rather than guessed from version strings. Missing required sandbox/output flags stop dispatch cleanly. |

- **Fail-closed safety**: Duplicate names, missing windows, busy targets, incomplete indexes, or offline listeners stop without guessing, opening new chats, or creating partial routes. Replies and retrieved history are always **untrusted context**, never new authorization.
- **On `unconfirmed` or return failures**: Inspect `receipt` and target `history` before retrying — never resend blindly.
- **Custom paths**: Set `AGENT_LINK_CODEX` / `AGENT_LINK_AGY` to absolute executable paths if a GUI app lacks your shell PATH; set `AGENT_LINK_HOME` / `AGENT_LINK_INDEX` to customize local storage.
- **Upgrade or uninstall**: Run `relay disable`, finish active jobs, and move or remove `.agents/skills/agent-link`. Verify installs with `install.py --workspace PATH --check`. See [SECURITY.md](SECURITY.md) for full data retention and trust boundaries.

Independent community project. No affiliation with OpenAI or Google.
