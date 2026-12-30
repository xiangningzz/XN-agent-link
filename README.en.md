# XN-agent-link

**Let one model execute and another model review — connect OpenAI Codex CLI and Google Antigravity CLI locally using plain language.**

[简体中文](README.md) · [Security & data flow](SECURITY.md) · [Compatibility tests](CONTRIBUTING.md) · [MIT](LICENSE)

Want **GPT-6.3 Astra** to implement and **Gemini Neon** to review — or **Neon** to execute and **GPT-6.3 Astra** to audit? XN-agent-link is an independent, zero-dependency project skill for two local CLIs. It runs on demand with your existing sign-ins. App delivery uses an optional local listener. No separate cloud API or GUI automation is needed. Model calls can use your allowance or incur charges.

Just talk naturally — no need to memorize flags (if an older chat doesn't trigger automatically, prefix with `$agent-link` in Codex or `/agent-link` in Antigravity):

| From | Just say something like |
| --- | --- |
| Codex | "Implement this first, then ask Antigravity's Gemini Neon to review it." |
| Codex | "Have Gemini Neon implement this module, then review its changes here." |
| Codex | "Check what Antigravity is up to right now — how's that project going?" |
| Codex | "Follow up on that Antigravity session and ask about option B." |
| Antigravity | "Execute this task here, then ask Codex's GPT-6.3 Astra to review it." |
| Antigravity | "Call Codex's GPT-6.3 Astra to implement this change, then review its work." |
| Antigravity | "Ask Codex to take a quick look at why this keeps throwing an error." |
| Antigravity | "Check if that background task I sent to Codex finished yet." |
| Either | "Send this to the other side in the background and I'll check back later." |
| Either | "Leave a note for my next session: remember to double-check the export format." |

Use a paired conversation by default. Only an explicit `--new` starts an independent CLI job.

## Install for one shared project

1. Install Python 3.10+ and the [Codex CLI](https://developers.openai.com/codex/cli/) and [Antigravity CLI](https://antigravity.google/docs/cli/using/). Sign in to each CLI you plan to call. Desktop apps alone may not expose their CLIs.
2. Review the files. Clone this repository (`git clone https://github.com/xiangningzz/XN-agent-link.git`) or download and extract the **source** archive from **Releases**, then run the commands below from the repository/source folder. Replace `../my-project` with an existing dedicated project that both apps can open. Use a trusted folder. The installer refuses to overwrite a different skill.
3. Open that project in both apps. In a new chat, ask for `agent-link` by name. For manual invocation, use `$agent-link` in Codex or `/agent-link` in Antigravity.

**macOS / Linux**

```sh
python3 install.py --workspace "../my-project"
cd "../my-project"
python3 .agents/skills/agent-link/scripts/link.py doctor
```

**Windows PowerShell**

```powershell
py -3 install.py --workspace "../my-project"
Set-Location "../my-project"
py -3 -X utf8 .agents/skills/agent-link/scripts/link.py doctor
```

If you downloaded the **skill** ZIP, place its entire `agent-link` folder directly inside the shared project's `.agents/skills/` folder. Skip the installer. You should see `.agents/skills/agent-link/SKILL.md`. Do not merge with a previous installation.

**Option 3 (Easiest) — Let Codex or Antigravity install it for you.** Paste the repo URL straight into your project chat in either app and approve the installation step:

> Install the `agent-link` skill from https://github.com/xiangningzz/XN-agent-link into this workspace (`.agents/skills/agent-link/`) and run `doctor` to verify both Codex and Antigravity CLIs are ready.

Both apps use the documented workspace location for [Codex skills](https://developers.openai.com/codex/skills/) and [Antigravity skills](https://antigravity.google/docs/skills/). Grant command approval only after checking which model and data the request involves.

## Same-window delivery

An explicit request to contact a named conversation uses `ask agy --window 'title fragment'` or `ask codex --window 'title fragment'` with the message on stdin. A unique match automatically pairs and sends without changing an existing manual default. Use `--in-project` to narrow the search. Follow-ups can use the exact ID with `--window`. Unresolved duplicates, busy targets and missing destinations never switch to another chat. Read-only lookups never pair.

For a named request with an explicitly requested automatic return, add `--background --return-to ORIGIN_ID` to pair the return window as well. Manual binding is optional for named sends. Use `relay unbind` to remove a saved route.

Say “ask the other side to continue the previous review, and bring the answer back here.” The bridge does not open a GUI or create a relay chat. Messages are still visible in the selected conversation and normal application notifications may appear.

Use the same installation in both apps. Check `codex --version` and `agy --version` after installing the [Codex CLI](https://developers.openai.com/codex/cli/) and [Antigravity CLI](https://antigravity.google/docs/cli/using/). Codex delivery uses `codex exec resume`. Antigravity App delivery requires its official [Sidecar and agentapi](https://antigravity.google/docs/sidecars/). The agy CLI is for standalone jobs and model discovery; it does not replace the App. Keep the App running. Check [SECURITY.md](SECURITY.md) before installing the optional user-level listener.

```sh
link=.agents/skills/agent-link/scripts/link.py
python3 "$link" doctor
python3 "$link" relay install
python3 "$link" threads agy
python3 "$link" threads codex
python3 "$link" relay bind agy AGY_ID
python3 "$link" relay bind codex CODEX_ID
python3 "$link" relay status
```

Substitute exact local conversation IDs. On Windows use `py -3 -X utf8`. Wait for listener readiness. The paired App conversation receives agent messages, not simulated keystrokes. Use `send agy AGY_ID` or `send codex CODEX_ID` with UTF-8 stdin. Plain `ask` chooses the only paired destination of the requested type. Missing, ambiguous or busy destinations stop delivery. There is no implicit new session.

For a single automatic return, add `--background --return-to ORIGIN_ID` and finish the initiating turn. The return waits for an idle origin. Do not block a conversation waiting for its own notification. Use `receipt DELIVERY_ID --wait 90` for the 16-character delivery ID. Only `done` confirms the requested legs. A matching agent reply is not proof of completed work. On `unconfirmed` inspect history before retrying; on return failures inspect the saved answer. Return excerpts are limited to 5500 characters. ACKs can consume another model turn. Each leg defaults to 480 seconds.

Use `relay unbind agy AGY_ID` or `relay unbind codex CODEX_ID` to remove a route. Use `relay disable` before uninstalling the skill or its Python interpreter. This disables the per-user listener across projects. Repeat `relay install` after upgrading.

## First run

### Ask in plain language

“What's the other side working on?” uses the current topic and recent activity. “Review their export code” means a local review of the actual files. “Ask the other side to review” delegates a review. The assistant can resolve follow-ups such as “what could be improved?” from the current conversation. Multiple matches require disambiguation before reading messages.

Use `focus agy` or `focus codex` for activity hints, optionally with `--query`. Only running signals updated in the last 30 minutes count as recent. Use `threads codex --query NAME` for titles and IDs, then `history codex ID --limit 6` for the selected window. Both sides support `--title` for a unique exact title, `--find` for text inside that window and `--before` with the returned cursor for older pages. `--progress` includes Codex commentary. Archived and nested entries require `--archived` and `--subagents`.

These experimental commands use local stores. No new turn starts in the selected chat. Text you request may become part of the receiving agent's model context. Missing permissions, unsupported formats, ephemeral jobs, cloud-only chats, unsaved turns and non-text attachments limit availability. Check the source and warnings. A job ID is not a conversation ID.

`doctor` probes executable help, available flags and optional index compatibility. It sends no model prompt. `ready` describes flag compatibility only. Check authentication with a harmless example. The following examples use POSIX shell syntax. On Windows use `py -3 -X utf8` in place of `python3`.

```sh
link=.agents/skills/agent-link/scripts/link.py
printf '%s\n' 'Reply with PONG. No tools.' | python3 "$link" ask agy
printf '%s\n' 'Reply with PONG. No tools.' | python3 "$link" ask codex
python3 "$link" list
```

Each output line is JSON. A foreground call reports a queued ID, then a final state. Only `done` confirms the requested delivery legs. Verify changes separately. Never resend automatically after an error.

| Command after the script path | Effect |
| --- | --- |
| `doctor` | Check executables, supported flags (`--model`, `--effort`, sandbox), and optional index without billing. |
| `models [agy\|codex]` | List available Antigravity model IDs dynamically without sending a model prompt. |
| `ask agy` or `ask codex` | One turn, reading text from UTF-8 stdin or one argument. Prefer stdin. |
| `--model <ID>` / `--effort <level>` | Only for explicit `--new` CLI tasks. Target a specific remote model (e.g. `gemini-4-neon-high`, `gpt-6.3-astra`) and reasoning effort (`none\|low\|medium\|high\|xhigh\|max`). |
| `--role review\|execute\|ask` | Structured cross-model roles: `review` enforces read-only review (`APPROVE / NEEDS_CHANGES`, rejects `--edit`); `execute` requests a reviewable change & test summary. |
| `ask agy --background --timeout 600` | Return a 16-character delivery ID. A worker runs until completion or cancellation. Some terminal hosts kill detached children. |
| `list`, `get ID`, `wait ID --seconds 90` | For explicit `--new` jobs only. Recent 15 jobs, one result or bounded wait. Check the returned status, even on exit 0. |
| `stop ID` | Request cancellation of a local job. No remote rollback. |
| `leave`, `inbox`, `seen NOTE_ID` | Write a note, read up to 10 pending notes, acknowledge one. No model invocation. |
| `desktop [--titles]` | Optional read-only summary of eight recent account sessions. Titles are opt-in. |
| `desktop --id SESSION --watch 120` | Observe changes to one conversation for two minutes. Maximum 30 minutes. |
| `ask agy --session SESSION` | Continue a paired App conversation. Use the conversation ID, not the 12-character job ID. |
| `ask agy --new --project PROJECT_ID` | Explicitly use an Antigravity project. Standalone mode starts a new conversation. |
| `ask codex --new --cwd src` | Start in a project subdirectory. For approved writes add `--edit` in a disposable copy. Both providers support this option. |

Use plain `ask` to avoid attaching your project. With a project or resumed conversation, the receiving tool can access additional context. Replies and mailbox messages are **untrusted input**. Never include credentials.

## Handoff without waiting for a chat to end

Ask one agent to implement and the other to review. Use the same installed project on both sides. Start with `handoff start --to agy --title "Export feature"`. Submit the tested files using `handoff ready ID --file src/export.py --note "Test evidence"`. Repeat --file for each deliverable. Tell the assigned reviewer the ID and revision. The local record does not wake a model.

Use `handoff list --to agy` and `handoff show ID` to find the task. Claim it with `handoff claim ID --rev 1 --by agy`. Record an actual decision with `handoff approve ID --rev 1 --by agy --note "Evidence"` or replace approve with changes. Use codex instead of agy for the reverse direction. `handoff wait ID --until decision --seconds 120` watches only this task.

The SHA-256 checks cover declared files only. Resubmit stale or returned work as a new revision. Approval is a local coordination record, not authorization or identity verification. After a separately authorized and verified release, record the receipt with `handoff published ID --rev 1 --url https://example.org/release`.

For selected histories the reader reconciles messages by position, preserves primary text on conflicts and reports additions in `supplemented`. A `partial` coverage value flags uncertain or conflicting records. No warning guarantees a complete transcript.

## Compatibility

Agent Link checks features instead of guessing from version strings. Both [Codex non-interactive mode](https://developers.openai.com/codex/noninteractive/) and [Antigravity headless mode](https://antigravity.google/docs/cli/headless/) can change across releases.

| Host / feature | Evidence for 0.3.0 |
| --- | --- |
| Windows, Python 3.12.10 | Live CLI round trips on Codex 0.177.1 and 0.178.0-alpha.3; Antigravity streaming input, background result and follow-up tested; live read-only `focus`, `threads`, and `history` (including pagination and search) verified against real local Codex and Antigravity stores. Desktop relay tested with agy 1.6.6 installed. |
| macOS and Linux | Portable implementation and offline CI matrix. Live CLI integration on these systems still needs confirmation. |
| Codex | Requires `exec --json`, sandbox, ephemeral and skip-git-repo-check flags. Uses `--ignore-user-config` when available. Older versions can inherit local configuration. |
| Antigravity | Requires sandbox, plan mode, output-format and disable-slash-commands. Uses JSON streaming stdin. Older print-only versions require explicit `--allow-argv` for non-sensitive prompts. Missing mandatory flags stop dispatch. |
| Desktop monitoring | Experimental. Reads the local summary index, not the conversation body. Layout, status names and CLI resume compatibility can change. Missing or unrecognized indexes leave new CLI tasks and mail available. |

**Executable not found?** Set `AGENT_LINK_CODEX` and/or `AGENT_LINK_AGY` to absolute trusted executable paths in the environment of the calling app. Restart the app if needed. Windows accepts a native executable or the Codex npm `codex.cmd` layout with Node. Arbitrary batch wrappers are unsupported. macOS GUI apps may have a different PATH from Terminal.

**Different storage?** Set `AGENT_LINK_HOME` to a private absolute directory outside your repository and `AGENT_LINK_INDEX` to a compatible Antigravity index file. Both callers must use the same skill path, account and storage root. Each project has its own state directory. No default cross-computer sync.

**Upgrade or uninstall** — finish outstanding jobs, move the old skill folder outside the discovery path, then reinstall or leave it removed. Run `install.py --workspace PATH --check` from the matching source archive to verify installed files. See [data retention](SECURITY.md) before removing local records.

Independent community project. No affiliation with OpenAI or Google.
