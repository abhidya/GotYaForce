"""Same lint rules in CI and locally, with an index-only mode for Git hooks."""

import argparse
import os
import shutil
import subprocess
import sys
from pathlib import Path

from automation.quality.doc_links import ENTRY_POINTS

CONFIG = ["--config", "pyproject.toml"]
AUTOMATION = [
    "automation",
    "scripts/swarm",
    "scripts/quality",
    "scripts/deobfuscate.py",
]
# The generated file is checked for exact content. Only fix hand-written guides.
GUIDES = [name for name in ENTRY_POINTS if name != "docs/generated-reference.md"]


def run(*args, data=None):
    # Direct uv invocations don't inherit pnpm's local bin directory.
    tool = (
        shutil.which("markdownlint", path=str(Path("node_modules/.bin").resolve()))
        if args[0] == "markdownlint"
        else shutil.which(args[0])
    )
    if not tool:
        raise SystemExit(f"Missing {args[0]}. Install locked dependencies first.")
    subprocess.run([tool, *args[1:]], check=True, input=data)


def changes(staged):
    diff = ["git", "diff", "--name-only", "--diff-filter=AMT", "--no-renames", "-z"]
    if staged:
        raw = subprocess.check_output([*diff, "--cached", "HEAD", "--"])
    else:
        raw = subprocess.check_output(
            [*diff, os.getenv("QUALITY_BASE") or "HEAD", "--"]
        )
        raw += subprocess.check_output(
            ["git", "ls-files", "-z", "--others", "--exclude-standard"]
        )
    return sorted({os.fsdecode(item) for item in raw.split(b"\0") if item})


def python_file(path):
    return path.endswith(".py") and (
        path.startswith(("automation/", "scripts/swarm/", "scripts/quality/"))
        or Path(path).parent == Path("scripts")
    )


def staged_checks():
    for path in changes(True):
        if python_file(path):
            data = subprocess.check_output(["git", "show", ":" + path])
            run("ruff", "check", *CONFIG, "--stdin-filename", path, "-", data=data)
            run(
                "ruff",
                "format",
                "--check",
                *CONFIG,
                "--stdin-filename",
                path,
                "-",
                data=data,
            )
        elif path in GUIDES:
            print(f"Checking {path}", flush=True)
            run(
                "markdownlint",
                "--stdin",
                data=subprocess.check_output(["git", "show", ":" + path]),
            )
        elif path.startswith(".github/workflows/") and path.endswith((".yml", ".yaml")):
            run(
                "actionlint",
                "-",
                data=subprocess.check_output(["git", "show", ":" + path]),
            )


def main():
    parser = argparse.ArgumentParser()
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--staged", action="store_true")
    mode.add_argument("--fix", action="store_true")
    mode.add_argument("--format", action="store_true")
    args = parser.parse_args()
    if args.staged:
        staged_checks()
        return

    files = AUTOMATION + [
        p
        for p in changes(False)
        if python_file(p) and Path(p).parent == Path("scripts") and p not in AUTOMATION
    ]
    if not args.format:
        run("ruff", "check", *CONFIG, *(["--fix"] if args.fix else []), *files)
    run(
        "ruff",
        "format",
        *CONFIG,
        *([] if args.format or args.fix else ["--check"]),
        *files,
    )
    if not args.format:
        run("markdownlint", *(["--fix"] if args.fix else []), *GUIDES)
        run("actionlint")


if __name__ == "__main__":
    try:
        main()
    except subprocess.CalledProcessError as error:
        sys.exit(error.returncode)
