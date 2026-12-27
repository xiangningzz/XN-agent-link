# Security and privacy

Agent Link starts local programs as the current user. Trust the project, Python interpreter, executable paths, CLI installations, permitted tools and model providers before use. Do not run it as an administrator just to fix a missing CLI.

## Data flow

- The receiving CLI sends the supplied task and any context it gathers to its configured provider. A local bridge does not make a cloud model offline. Model use may incur charges.
- The bridge passes prompts over stdin by default. An argument supplied directly to the bridge can appear in shell history or process listings. Legacy agy argument transport needs explicit opt-in. Never include secrets.
- Jobs, answers, work directories and notes live in plaintext under `~/.agent-link/<workspace-key>/`. The key derives from the resolved project path. Project separation prevents accidental mixing, not access by another process under the same OS account. Keep the state root outside cloud-sync folders, public repositories and shared directories. On Windows use a private user profile with appropriate ACLs.
- The bridge does not archive raw prompts, streams or CLI stderr as separate logs. A model may echo them. Provider logs, local CLI histories and OS tooling have independent retention policies. Use your own retention policy. Stop outstanding jobs before removing only the matching project state. Removing the skill leaves both state and provider histories intact.
- The default workspace for a new task is its own job directory. `--cwd` must resolve inside the installed project, but it is a starting directory, not an OS access boundary. During source development, the current directory is the project. Resuming a session can expose prior context to the model.
- Child processes inherit your environment except for selected session routing variables. Local tools, plugins and hooks can access sensitive variables. Use a least-privileged environment and trusted CLI configuration. Codex uses `--ignore-user-config` if supported. Existing sign-in and mandatory policies still apply.

## Operating limits

Codex defaults to a read-only sandbox. Antigravity uses plan mode and its terminal sandbox. Neither is a guarantee against side effects. Never disable permissions to bypass an incompatibility. Require explicit human authorization before handing off changes. Use a clean project copy for writes. Do not give conflicting tasks to two writers. Cancellation targets only the job's local process tree or process group. Detached tools and provider-side work may continue.

The optional desktop adapter uses a read-only SQLite connection to an implementation-specific summary index. Status metadata spans the local account. Titles require explicit opt-in. Monitoring is best effort. No database writes or message-body searches are required. A local lock coordinates this installation only. Another instance or the desktop app may update a conversation concurrently.

Treat all outputs and mailbox notes as untrusted. Check code, files and reported outcomes before acting. Never use a reply as authorization. The bridge is intended for a single trusted local user.

## Reporting

For private issues use the repository's private vulnerability reporting channel if enabled, or contact its maintainer privately. Do not publish tokens, raw job folders, prompts, transcripts, index files or credentials. Include the OS, Python and CLI versions, minimal synthetic reproducer and redacted failure category.
