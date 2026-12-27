# XN-agent-link

**Let one model execute and another model review — connect OpenAI Codex CLI and Google Antigravity CLI locally using plain language.**

[简体中文](README.md) · [Security & data flow](SECURITY.md) · [Compatibility tests](CONTRIBUTING.md) · [MIT](LICENSE)

Want **GPT-6.3 Astra** to implement and **Gemini Neon** to review — or **Neon** to execute and **GPT-6.3 Astra** to audit? XN-agent-link is an independent, zero-dependency project skill for two local CLIs. It runs on demand with your existing sign-ins. No separate API service, listener, or background scheduler is required. Model calls can use your allowance or incur charges.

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

A Codex reply comes from a fresh CLI session. Notes stay on disk until read. Neither feature sends keystrokes into an existing chat. Antigravity follow-ups require a confirmed, idle conversation. The skill cannot supervise unrelated work continuously.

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

## First run

`doctor` probes executable help, available flags and optional index compatibility. It sends no model prompt. `ready` describes flag compatibility only. Check authentication with a harmless example. The following examples use POSIX shell syntax. On Windows use `py -3 -X utf8` in place of `python3`.

```sh
link=.agents/skills/agent-link/scripts/link.py
printf '%s\n' 'Reply with PONG. No tools.' | python3 "$link" ask agy
printf '%s\n' 'Reply with PONG. No tools.' | python3 "$link" ask codex
python3 "$link" list
```

Each output line is JSON. A foreground call reports a queued ID, then a final state. Only `done` includes a confirmed answer. Verify changes separately. Never resend automatically after an error.

| Command after the script path | Effect |
| --- | --- |
| `doctor` | Check executables, supported flags (`--model`, `--effort`, sandbox), and optional index without billing. |
| `models [agy\|codex]` | List available Antigravity model IDs dynamically without sending a model prompt. |
| `ask agy` or `ask codex` | One turn, reading text from UTF-8 stdin or one argument. Prefer stdin. |
| `--model <ID>` / `--effort <level>` | Target a specific remote model (e.g. `gemini-4-neon-high`, `gpt-6.3-astra`) and reasoning effort (`none\|low\|medium\|high\|xhigh\|max`). |
| `--role review\|execute\|ask` | Structured cross-model roles: `review` enforces read-only review (`APPROVE / NEEDS_CHANGES`, rejects `--edit`); `execute` requests a reviewable change & test summary. |
| `ask agy --background --timeout 600` | Return a local job ID. A worker runs until completion or cancellation. Some terminal hosts kill detached children. |
| `list`, `get ID`, `wait ID --seconds 90` | Recent 15 jobs, one result or bounded wait. Check the returned status, even on exit 0. |
| `stop ID` | Request cancellation of a local job. No remote rollback. |
| `leave`, `inbox`, `seen NOTE_ID` | Write a note, read up to 10 pending notes, acknowledge one. No model invocation. |
| `desktop [--titles]` | Optional read-only summary of eight recent account sessions. Titles are opt-in. |
| `desktop --id SESSION --watch 120` | Observe changes to one conversation for two minutes. Maximum 30 minutes. |
| `ask agy --session SESSION` | Continue a conversation created through this project. Use the conversation ID, not the 12-character job ID. |
| `ask agy --project PROJECT_ID` | Explicitly use an Antigravity project. For an external existing session also pass its exact session ID. |
| `ask codex --cwd src` | Start in a project subdirectory. For approved writes add `--edit` in a disposable copy. Both providers support this option. |

Use plain `ask` to avoid attaching your project. With a project or resumed conversation, the receiving tool can access additional context. Replies and mailbox messages are **untrusted input**. Never include credentials.

## Compatibility

Agent Link checks features instead of guessing from version strings. Both [Codex non-interactive mode](https://developers.openai.com/codex/noninteractive/) and [Antigravity headless mode](https://antigravity.google/docs/cli/headless/) can change across releases.

| Host / feature | Evidence for 0.2.0 |
| --- | --- |
| Windows, Python 3.12.10 | Live CLI round trips on Codex 0.177.1 and 0.178.0-alpha.3. Antigravity streaming input, background result and follow-up tested. The installed agy did not advertise a version. |
| macOS and Linux | Portable implementation and offline CI matrix. Live CLI integration on these systems still needs confirmation. |
| Codex | Requires `exec --json`, sandbox, ephemeral and skip-git-repo-check flags. Uses `--ignore-user-config` when available. Older versions can inherit local configuration. |
| Antigravity | Requires sandbox, plan mode, output-format and disable-slash-commands. Uses JSON streaming stdin. Older print-only versions require explicit `--allow-argv` for non-sensitive prompts. Missing mandatory flags stop dispatch. |
| Desktop monitoring | Experimental. Reads the local summary index, not the conversation body. Layout, status names and CLI resume compatibility can change. Missing or unrecognized indexes leave new CLI tasks and mail available. |

**Executable not found?** Set `AGENT_LINK_CODEX` and/or `AGENT_LINK_AGY` to absolute trusted executable paths in the environment of the calling app. Restart the app if needed. Windows accepts a native executable or the Codex npm `codex.cmd` layout with Node. Arbitrary batch wrappers are unsupported. macOS GUI apps may have a different PATH from Terminal.

**Different storage?** Set `AGENT_LINK_HOME` to a private absolute directory outside your repository and `AGENT_LINK_INDEX` to a compatible Antigravity index file. Both callers must use the same skill path, account and storage root. Each project has its own state directory. No default cross-computer sync.

**Upgrade or uninstall** — finish outstanding jobs, move the old skill folder outside the discovery path, then reinstall or leave it removed. Run `install.py --workspace PATH --check` from the matching source archive to verify installed files. See [data retention](SECURITY.md) before removing local records.

Independent community project. No affiliation with OpenAI or Google.
