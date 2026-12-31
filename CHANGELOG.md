# Changelog

## 0.3.3 · 2026-12-31

- Added explicitly user-authorized live workspace edits for paired Codex windows (`ask codex --window ... --edit` / `send codex <ID> --edit`), inheriting each thread's validated workspace directory while still blocking `--edit` on Antigravity windows and `--role review`.
- Added automatic `codex queue` fallback when a target Codex thread is open in Codex Desktop (`already has an active writer`), returning `queued_in_app` (or `return_queued_in_app` on background return legs, preserving the saved answer) with the queued message ID, plus fail-fast diagnostics on non-zero `codex exec resume` exits.
- Hardened Windows background delivery workers with detached process flags and transient `body.txt` handoff cleaned up on read or launch failure.
- Sped up large Codex rollout log reads by skipping oversized non-chat JSONL lines and adding bounded in-memory caching keyed by file mtime and size.

## 0.3.2 · 2026-12-31

- Rewrote `README.md` and polished `README.en.md` for clearer onboarding, warmer plain-language guidance, and cleaner command reference structure.
- Replaced example window names in docs, `SKILL.md`, and synthetic test fixtures with generic software-engineering examples.

## 0.3.1 · 2026-12-31

- Added automatic pairing for explicitly named requests in both directions, disambiguation by project, and on-demand pairing of the requested return path. Existing manual default routes are preserved.

## 0.3.0 · 2026-12-31

- Added opt-in, GUI-free delivery to paired existing Codex and Antigravity App windows using Codex resume and an Antigravity sidecar. Added correlated receipts, one-time background return, pairing, unpairing, listener installation and shutdown.
- Changed the default `ask` to reuse an existing paired conversation. Users of 0.2.0 scripts must add `--new` if they explicitly want an independent CLI session. No automatic fallback on missing routes.
- Added revision-bound task handoffs, claim and decision tracking, stale-file detection, bounded waits and verified release receipt recording.
- Reconciled partial histories by position across Antigravity steps and text indexes and across Codex projections and logs. Added conflict, recovery and coverage diagnostics.
- Added contextual status selection (`focus`) and plain-language routing in `SKILL.md` for progress checks, local code reviews, and cross-window follow-ups ("那边在干嘛", "上次那个登录模块聊到哪了", "你去审一下某某的代码").
- Added read-only local conversation discovery (`threads`) and selected-window text history (`history`) for both Codex and Antigravity, with ambiguity checks, `--find` scoped search, `--before` cursor pagination, `--progress` commentary opt-in, and best-effort credential redaction.
- Normalized variable-precision ISO timestamps for Python 3.10 compatibility on Antigravity SQLite stores, filtered `non_top_level` / `spawner_conversation_id` CLI sub-sessions by default, and aligned `focus` `index_unavailable` reporting with `threads` / `history`.
- Kept local message reads completely separate from billable model calls and session control. No automatic history sync.

## 0.2.0 · 2026-12-28

- Added cross-model execute-and-review workflow support in `SKILL.md` and CLI (`--role review|execute|ask`), enabling natural-language handoffs such as "execute locally then have Gemini Neon review" or "call GPT-6.3 Astra to execute then review locally".
- Added explicit `--model <ID>` and `--effort <none|low|medium|high|xhigh|max>` routing on `ask` for both Antigravity (`--model` / `--effort`) and Codex (`--model` / `-c model_reasoning_effort=...`), with capability checks and `--role review` read-only enforcement.
- Added zero-token `models [agy|codex]` subcommand to dynamically discover available local Antigravity model IDs and reported `--model` / `--effort` readiness in `doctor`.
- Defaulted repository documentation to simplified Chinese (`README.md`) with natural-language prompt examples and English mirror (`README.en.md`).

## 0.1.0 · 2026-12-28

- Project-scoped installation with no third-party Python runtime dependencies.
- Two-way Codex and Antigravity CLI handoff with structured replies and feature checks.
- Per-project local job history, background work, bounded waits, cancellation and manual notes.
- Optional read-only Antigravity summary monitoring and explicit session routing.
- Portable command discovery (including standard Windows npm and Antigravity paths), POSIX process-group cleanup, non-growing lock files and an offline compatibility matrix.

This release is independent of any private workstation integration. It includes no personal setup, existing chat data or bundled model CLI.
