# Changelog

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
