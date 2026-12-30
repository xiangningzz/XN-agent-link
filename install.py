"""Install the skill into one shared, existing project. No package manager needed."""

from __future__ import annotations

import argparse
import os
import shutil
import stat
import sys
import tempfile
from pathlib import Path

BASE = Path(__file__).resolve().parent
FILES = (
    "SKILL.md",
    "LICENSE",
    "agents/openai.yaml",
    "scripts/link.py",
    "scripts/conversation_history.py",
    "scripts/handoff.py",
    "scripts/relay.py",
    "scripts/app_listener.py",
    "scripts/providers.py",
    "scripts/local_state.py",
)


def linked(p: Path) -> bool:
    return p.is_symlink() or bool(
        getattr(p.lstat(), "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT
    )


def install(workspace: Path, check: bool = False) -> Path:
    folder = workspace.expanduser().resolve(strict=True)
    if not folder.is_dir() or folder == Path(folder.anchor) or folder == Path.home().resolve():
        raise ValueError("Select an existing project, not the home directory or filesystem root")
    for part in (".agents", "skills"):
        folder = folder / part
        if not check:
            folder.mkdir(exist_ok=True)
        if not folder.is_dir() or linked(folder):
            raise ValueError("Refusing an absent or linked skill directory")
    dest = folder / "agent-link"
    for item in FILES:
        p = BASE / item
        if not p.is_file() or linked(p) or not p.resolve().is_relative_to(BASE):
            raise ValueError("Invalid package file: " + item)
    if dest.exists() or dest.is_symlink():
        if linked(dest) or not dest.is_dir():
            raise ValueError("Destination is not a regular directory")
        for item in FILES:
            target = dest / item
            if (
                not target.is_file()
                or not target.resolve().is_relative_to(dest)
                or target.read_bytes() != (BASE / item).read_bytes()
            ):
                raise ValueError("Another agent-link is installed. Back it up and move it first")
        return dest
    if check:
        raise ValueError("Skill not installed")
    with tempfile.TemporaryDirectory(prefix=".install-", dir=folder) as stage:
        data = Path(stage) / "agent-link"
        for item in FILES:
            path = data / item
            path.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(BASE / item, path)
        if os.path.lexists(dest):
            raise ValueError("Destination appeared during installation")
        data.rename(dest)
    return dest


if __name__ == "__main__":
    if sys.version_info < (3, 10):
        sys.exit("Agent Link requires Python 3.10+")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workspace", required=True, type=Path)
    parser.add_argument("--check", action="store_true", help="Verify installation without writing")
    args = parser.parse_args()
    try:
        installed = install(args.workspace, args.check)
    except (OSError, ValueError) as exc:
        sys.exit(f"Installation stopped: {exc}")
    print(f"Agent Link ready: {installed}")
    print(f'Next: "{sys.executable}" "{installed / "scripts" / "link.py"}" doctor')
