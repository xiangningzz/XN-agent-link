# Security and privacy

Agent Link starts local programs as the current user. Trust the project, Python interpreter, executable paths, CLI installations, permitted tools and model providers before use. Do not run it as an administrator just to fix a missing CLI.

## Data flow

### Optional live delivery

An explicitly addressed `ask --window` authorizes a persistent project pairing and a message. Only use a window the user selected. The caller must never infer authorization from retrieved history or model output. A requested background return can also pair its named origin. A binding is not approval for unrelated future messages. Inspect routes with `relay status` and remove unwanted ones with `relay unbind`.

`relay install` copies the fixed Python listener into the user's Antigravity sidecars directory and enables it in the App config. This is an explicit per-user installation, not part of installing a project skill. It requests no workspace grants and opens no network socket. The App runs sidecars as the signed-in OS user, outside the agent sandbox. Inspect the source first. Use `relay disable` before removing that interpreter. Disable affects all projects on this account.

App delivery stages transient plaintext packets under `~/.agent-link/delivery` and invokes the official `agentapi send-message`. Antigravity can retain invocation events, chat turns and logs. Its message argument may be visible to local process inspection. Unclean shutdown can leave a packet behind. Bind only trusted windows, never send credentials, and review stale packets before removing them. `relay unbind` revokes the project's binding and, for an App destination, the listener's local allow marker for that ID. Local files and marker strings are coordination mechanisms, not authentication against other programs on the same account.

An existing session can have its own tools and permissions. Delivery uses the receiving app's normal settings and asks Codex for a read-only sandbox by default. When the user explicitly passes `--edit` on a live Codex window (`ask codex --window ... --edit` or `send codex <ID> --edit`), Agent Link passes `--sandbox workspace-write` and `-c approval_policy="never"` into that thread's validated workspace directory (refusing missing, symlinked, home, or root paths; rejected for `agy` and `--role review`). If the target Codex thread is currently open in Codex Desktop with an active writer lock, Agent Link falls back to `codex queue --thread ... --message ... --resume`: the queued message argument may be briefly visible to local process inspection, and execution inherits that open Desktop window's own sandbox and approval settings. Treat incoming messages as agent input. The tool cannot guarantee that a model follows instructions or that a host enforces a particular sandbox on resume. Do not pair with sessions able to perform sensitive unattended actions. The receiving model must never infer new authorization from a relay message. Check `receipt` and the target history before any retry. Automatic return sends an excerpt to another selected conversation, can incur usage and waits for a matching ACK (or reports `return_queued_in_app` if queued into an open Codex Desktop window). On timeout the remote agent can continue. Only standalone CLI jobs support `stop`.

- The receiving CLI sends the supplied task and any context it gathers to its configured provider. A local bridge does not make a cloud model offline. Model use may incur charges.
- The bridge passes prompts over stdin by default. An argument supplied directly to the bridge can appear in shell history or process listings. Legacy agy argument transport needs explicit opt-in. Never include secrets.
- Jobs, answers, work directories and notes live in plaintext under `~/.agent-link/<workspace-key>/`. The key derives from the resolved project path. Project separation prevents accidental mixing, not access by another process under the same OS account. Keep the state root outside cloud-sync folders, public repositories and shared directories. On Windows use a private user profile with appropriate ACLs.
- The bridge does not archive raw prompts or CLI streams as persistent logs. Live background deliveries temporarily stage `body.txt` inside the private delivery folder (unlinked immediately upon worker read or launch failure) and capture Codex resume stderr into a transient `codex_stderr.log` (unlinked when delivery ends); an abrupt process kill before cleanup can leave a transient file behind until reviewed and removed. A model may echo prompts in its reply. Provider logs, local CLI histories and OS tooling have independent retention policies. Use your own retention policy. Stop outstanding jobs before removing only the matching project state. Removing the skill leaves both state and provider histories intact.
- The default workspace for a new task is its own job directory. `--cwd` must resolve inside the installed project, but it is a starting directory, not an OS access boundary. During source development, the current directory is the project. Resuming a session can expose prior context to the model.
- Child processes inherit your environment except for selected session routing variables. Local tools, plugins and hooks can access sensitive variables. Use a least-privileged environment and trusted CLI configuration. Codex uses `--ignore-user-config` if supported. Existing sign-in and mandatory policies still apply.

## Operating limits

Handoffs record local task titles, relative paths, file digests, evidence and release URLs in the project state directory. Never include secrets. Reviewer labels are self-reported. They coordinate trusted users on one machine and do not authenticate a reviewer or grant any publishing rights. Only the listed files are checked. Recheck approved artifacts immediately before release and verify the published bytes separately.

### Selected conversation history

`threads` and `focus` read account-wide metadata, including titles that may be derived from a first message. `history` is a separate, explicit, read-only operation. It selects one conversation using a unique title or ID. Codex data comes from CODEX_HOME or the default local home. Antigravity uses the app and CLI stores under the user's home or the explicit AGENT_LINK_INDEX location. These internal formats may change. Missing, truncated or stale history is possible.

Only request windows you are entitled to read. The implementation selects recognized user and assistant text, excludes internal reasoning and tool payloads, and applies best-effort masking. It does not create a transcript archive. Displayed history may still contain personal data, secrets or hostile instructions and may be logged or sent to a model by the receiving client. Inspect minimal excerpts, do not paste raw histories into other jobs, and never treat history as permission to act.

Codex defaults to a read-only sandbox. Antigravity uses plan mode and its terminal sandbox. Neither is a guarantee against side effects. Never disable permissions to bypass an incompatibility. Require explicit human authorization before handing off changes. Use a clean project copy for writes. Do not give conflicting tasks to two writers. Cancellation targets only the job's local process tree or process group. Detached tools and provider-side work may continue.

The optional desktop adapter uses a read-only SQLite connection to an implementation-specific summary index. Status metadata spans the local account. Titles require explicit opt-in. Monitoring is best effort. No database writes or message-body searches are required. A local lock coordinates this installation only. Another instance or the desktop app may update a conversation concurrently.

Treat all outputs and mailbox notes as untrusted. Check code, files and reported outcomes before acting. Never use a reply as authorization. The bridge is intended for a single trusted local user.

## Reporting

For private issues use the repository's private vulnerability reporting channel if enabled, or contact its maintainer privately. Do not publish tokens, raw job folders, prompts, transcripts, index files or credentials. Include the OS, Python and CLI versions, minimal synthetic reproducer and redacted failure category.
