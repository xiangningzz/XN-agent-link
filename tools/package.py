"""Build deterministic source and skill archives from explicit paths, never a directory walk."""

from __future__ import annotations

import hashlib
import os
import re
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from install import FILES  # noqa: E402

SOURCE = (
    *FILES,
    ".github/workflows/ci.yml",
    ".gitattributes",
    ".gitignore",
    "README.md",
    "README.en.md",
    "SECURITY.md",
    "CHANGELOG.md",
    "CONTRIBUTING.md",
    "install.py",
    "pyproject.toml",
    "tests/fake_cli.py",
    "tests/test_link.py",
    "tests/test_history.py",
    "tests/test_handoff.py",
    "tests/test_relay.py",
    "tools/package.py",
)
MARKERS = (
    r"(?i)(?:[a-z]:[\\/](?:users|tools|projects)[\\/]|/(?:Users|home)/[^/\s]+/)",
    r"(?i)-----BEGIN [A-Z ]*PRIVATE KEY-----|(?:sk-|ghp_|github_pat_)[a-zA-Z0-9_-]{20,}",
    r"(?i)\b[0-9a-f]{8}-(?:[0-9a-f]{4}-){3}[0-9a-f]{12}\b",
)


def content(name: str) -> bytes:
    file = ROOT / name
    if file.is_symlink() or file.resolve() != file or not file.is_file():
        raise ValueError("Not a regular release file: " + name)
    data = file.read_text(encoding="utf-8")
    if any(re.search(expr, data) for expr in MARKERS):
        raise ValueError("Review private data in " + name)
    return data.encode("utf-8")


def pack(target: Path, names: tuple[str, ...]) -> str:
    if os.path.lexists(target):
        raise FileExistsError(target)
    expected = {"agent-link/" + name: content(name) for name in sorted(names)}
    with zipfile.ZipFile(target, "x") as archive:
        for name, data in expected.items():
            entry = zipfile.ZipInfo(name, date_time=(2026, 1, 1, 0, 0, 0))
            entry.create_system = 3
            entry.external_attr = 0o100644 << 16
            archive.writestr(entry, data, compress_type=zipfile.ZIP_DEFLATED, compresslevel=9)
    with zipfile.ZipFile(target) as check:
        if check.namelist() != list(expected) or any(
            check.read(k) != v for k, v in expected.items()
        ):
            raise ValueError("Archive verification failed")
    return hashlib.sha256(target.read_bytes()).hexdigest() + "  " + target.name


if __name__ == "__main__":
    version = re.search(r'^VERSION = "([a-z0-9.-]+)"', content("scripts/link.py").decode(), re.M)
    if not version:
        raise ValueError("Missing version")
    tag = version.group(1)
    dest = ROOT / "dist" / tag
    if dest.exists():
        sys.exit("Move the previous dist version before rebuilding.")
    for item in SOURCE:
        content(item)
    dest.mkdir(parents=True)
    lines = [
        pack(dest / f"agent-link-{kind}-{tag}.zip", names)
        for kind, names in (("source", SOURCE), ("skill", FILES))
    ]
    with (dest / "SHA256SUMS").open("x", encoding="ascii", newline="\n") as f:
        f.write("\n".join(lines) + "\n")
    print("\n".join(lines))
