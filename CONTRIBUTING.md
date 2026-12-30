# Contributing to Agent Link

When testing live delivery, use two consenting idle test conversations. Test both directions, exact message tokens, busy rejection and a single ACK. Do not open another chat to work around an unavailable destination. Use synthetic data and keep all local state, pairings, third-party binaries, sidecar configs and receipts outside the release package. Review the listener independently before enabling it.

Use synthetic prompts and isolated directories. No account is required for the test suite. Run from the repository root with Python 3.10 or newer:

```sh
python -m unittest discover -s tests -v
python tools/package.py
```

The second command creates a source ZIP, a skill ZIP and SHA256SUMS under `dist/<version>/`. Only files on the release list are included. Move a prior build out of that directory before rebuilding. Review every archive member. Automated checks are not a substitute for reviewing the actual release.

For development, Ruff and mypy are optional. Run `python -m ruff check .`, `python -m ruff format --check .` and `python -m mypy scripts tests install.py tools`. CI runs offline fixture tests and builds packages on Windows, macOS and Linux using Python 3.10, 3.12 and 3.14. It does not sign in or run live provider requests.

## Release checklist

1. Review package names, version in scripts/link.py, changelog, MIT attribution and the explicit file list. Do not ship an existing workspace, local configuration, project IDs, databases or job state.
2. Run all CI jobs. Note any skipped checks and confirm runtime behavior on each supported OS. Verify clean install, repeated install, refusal to overwrite a different copy and uninstall.
3. On a consenting test account, check both CLIs with a harmless one-line prompt. Check a follow-up, background status, cancellation, notes and permission failures. Some hosts kill detached workers. Confirm no unintended file changes. Keep private transcripts out of reports.
4. Check actual acceptance criteria, not just an answer. Document what remains experimental. Use a release candidate until platform coverage is sufficient.
5. Validate the skill manifest, unpack both packages, verify SHA-256 sums and test the extracted copy. Only maintainers publish. Do not automate publishing from pull requests.

For bug reports include redacted OS/architecture, Python and CLI versions, installation type, failing subcommand, error category and expected result. Paths, titles and response bodies can be sensitive. See [SECURITY.md](SECURITY.md).
