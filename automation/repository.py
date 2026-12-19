"""Git operations target the caller's checkout, including temporary worktrees."""

import subprocess


def git(*args: str, data: str | None = None) -> str:
    return subprocess.run(
        ["git", *args],
        input=data,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=30,
        check=True,
    ).stdout.rstrip("\n")
