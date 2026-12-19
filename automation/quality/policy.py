"""Review paths introduced or changed since a Git revision, without modifying Git."""

import argparse
import os
import re
import stat
import subprocess
from pathlib import Path, PurePosixPath

MIB = 1024**2
ROOT_FILES = {
    ".editorconfig",
    ".markdownlint.json",
    "biome.json",
    "langgraph.json",
    "pyproject.toml",
    "uv.lock",
}
ROOT_DIRS = {".githooks", "automation"}
# Each exception must name an exact repo path and approved Git blob ID.
BINARY_EXCEPTIONS: set[tuple[str, str]] = set()
LOCAL_DIRS = {
    ".superpowers",
    ".claude",
    ".codex",
    ".tmp",
    "analysis_sessions",
    "checkpoints",
    "source-checkpoints",
    "transcripts",
}
LOCAL_NAME = re.compile(
    r"(?:.*\.(?:sqlite3?|db)(?:-(?:wal|shm|journal))?|"
    r"(?:llm_interactions|transcript|checkpoint|raw-response|chat-session)(?:[-_.].*)?"
    r"\.(?:txt|log|jsonl?|md)|\.env(?:\.local)?)$",
    re.IGNORECASE,
)
AUTOMATION = (
    "automation/",
    "scripts/quality/",
    "scripts/swarm/",
    ".github/workflows/",
    ".githooks/",
)
MACHINE_PATH = re.compile(r"(?<![\w/])(?:[A-Za-z]:[\\/]|/(?:Users|home)/[^/\s]+/)")


def git(*args):
    return subprocess.check_output(["git", *args])


def paths(*args):
    return {os.fsdecode(p) for p in git(*args).split(b"\0") if p}


def snapshot(base):
    files = set()
    duplicates = {}
    for entry in git("ls-tree", "-rlz", base).split(b"\0"):
        if not entry:
            continue
        metadata, raw = entry.split(b"\t", 1)
        _, kind, oid, size = metadata.split()
        path = os.fsdecode(raw)
        files.add(path)
        if kind == b"blob" and int(size) >= MIB:
            duplicates[path] = oid.decode()
    return files, duplicates


def inspect_file(path, staged, automation):
    """Read index bytes for hooks. Avoid following symlinks or reading submodules."""
    if staged:
        mode, oid, _ = git(
            "--literal-pathspecs", "ls-files", "--stage", "--", path
        ).split(b" ", 2)
        if not mode.startswith(b"100"):
            return None
        size = int(git("cat-file", "-s", oid))
        data = b""
        if size >= 5 * MIB:
            # Limit memory when contributors stage large assets. The binary probe
            # follows Git's default heuristic (NUL within the first 8,000 bytes).
            with subprocess.Popen(
                ["git", "cat-file", "blob", oid], stdout=subprocess.PIPE
            ) as process:
                assert process.stdout
                data = process.stdout.read(8000)
                while process.stdout.read(MIB):
                    pass
                if process.wait():
                    raise RuntimeError(f"Unable to inspect staged blob for {path}")
        if automation and b"\0" not in data:
            data = git("cat-file", "blob", oid)
        return size, oid.decode(), data
    file = Path(path)
    metadata = file.lstat()
    if not stat.S_ISREG(metadata.st_mode):
        return None
    size = metadata.st_size
    oid = (
        git("hash-object", "--no-filters", "--", path).decode().strip()
        if size >= MIB
        else ""
    )
    with file.open("rb") as stream:
        data = stream.read() if automation else stream.read(8000)
    return size, oid, data


def check(base, staged):
    revision = (
        git("rev-parse", "--verify", "--end-of-options", base + "^{commit}")
        .decode()
        .strip()
    )
    files, large = snapshot(revision)
    roots = {path.split("/", 1)[0] for path in files if "/" in path} | ROOT_DIRS
    records = git(
        "diff",
        "--name-status",
        "--no-renames",
        "-z",
        *(["--cached"] if staged else []),
        revision,
        "--",
    ).split(b"\0")[:-1]
    changes = {
        os.fsdecode(path): status
        for status, path in zip(records[::2], records[1::2], strict=True)
    }
    if not staged:
        changes.update(
            dict.fromkeys(
                paths("ls-files", "--others", "--exclude-standard", "-z"), b"A"
            )
        )
    known = {oid: path for path, oid in large.items() if path not in changes}
    errors = []
    for path, status in sorted(changes.items()):
        if status == b"D":
            continue
        parts = PurePosixPath(path).parts
        if (
            path not in files
            and path not in ROOT_FILES
            and (len(parts) == 1 or parts[0] not in roots)
        ):
            errors.append(f"{path}: new root entry needs an explicit policy exception")
        if (
            {part.lower() for part in parts[:-1]} & LOCAL_DIRS
            or LOCAL_NAME.fullmatch(parts[-1])
            or path.startswith("logs/")
        ):
            errors.append(
                f"{path}: keep local transcripts, secrets and checkpoints out of Git"
            )
        automation = (
            path == "pyproject.toml"
            or path.startswith(AUTOMATION)
            and (
                path.startswith(".githooks/")
                or path.endswith(
                    (".py", ".mjs", ".sh", ".js", ".ts", ".yml", ".yaml", ".toml")
                )
            )
        )
        info = inspect_file(path, staged, automation)
        if info is None:
            continue
        size, oid, data = info
        if size >= MIB:
            if oid in known:
                print(f"warning: {path} duplicates {known[oid]} ({size} bytes)")
            known[oid] = path
        if (
            size >= 5 * MIB
            and b"\0" in data[:8000]
            and (path, oid) not in BINARY_EXCEPTIONS
        ):
            errors.append(
                f"{path}: binary >= 5 MiB needs explicit approval of blob {oid}"
            )
        if automation and b"\0" not in data[:8000]:
            for line, value in enumerate(
                data.decode("utf-8", "replace").splitlines(), 1
            ):
                if MACHINE_PATH.search(value):
                    errors.append(
                        f"{path}:{line}: replace machine-specific path with portable configuration"
                    )
    return errors


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--base", help="Compare the working tree against this revision")
    group.add_argument(
        "--staged", action="store_true", help="Check only the index against HEAD"
    )
    args = parser.parse_args()
    if git("rev-parse", "--show-prefix").strip():
        parser.error("Run from the repository root")
    base = "HEAD" if args.staged else args.base or os.getenv("QUALITY_BASE") or "HEAD"
    errors = check(base, args.staged)
    for error in errors:
        print(error)
    if not errors:
        print("Repository policy passed.")
    return int(bool(errors))


if __name__ == "__main__":
    raise SystemExit(main())
