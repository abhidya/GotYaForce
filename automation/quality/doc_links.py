"""Offline file checks for the maintained Markdown entry points."""

import json
import re
from pathlib import Path
from urllib.parse import unquote, urlsplit

ENTRY_POINTS: tuple[str, ...] = (
    "README.md",
    "AGENTS.md",
    "CONTRIBUTING.md",
    "docs/port-completion.md",
    "docs/quality.md",
    "docs/generated-reference.md",
    "docs/repository-cleanup-plan.md",
    "automation/README.md",
    "scripts/swarm/README.md",
)

# Inline links and images, plus single-line reference definitions.
LINK = re.compile(r"(?:\]\(\s*|^ {0,3}\[[^]]+\]:\s*)(<[^>]+>|(?:[^\s()]|\([^()]*\))+)")
FENCE = re.compile(r"^ {0,3}(`{3,}|~{3,})")
HTML_LINK = re.compile(r"""<(?:a|img)\s+[^>]*?\b(?:href|src)=["']([^"']+)["']""", re.I)


def _prose(text: str):
    fence = ""
    for number, line in enumerate(text.splitlines(), 1):
        if fence:
            if line.strip().rstrip(fence[0]) == "" and len(line.strip()) >= len(fence):
                fence = ""
            continue
        if marker := FENCE.match(line):
            fence = marker[1]
            continue
        yield number, line


def _headings(path: Path) -> set[str]:
    anchors: set[str] = set()
    for _, line in _prose(path.read_text(encoding="utf-8")):
        heading = re.match(r"^#{1,6} +(.+)", line)
        if heading:
            slug = re.sub(r"[^\w -]", "", heading[1].strip().lower()).replace(" ", "-")
            anchor = slug
            n = 1
            while anchor in anchors:
                anchor = f"{slug}-{n}"
                n += 1
            anchors.add(anchor)
    return anchors


def _destinations(text: str):
    for number, line in _prose(text):
        line = re.sub(r"(`+).*?\1", "", line)
        for match in LINK.finditer(line):
            yield number, match[1].strip("<>")
        for match in HTML_LINK.finditer(line):
            yield number, match[1]


def check_links(root: Path) -> list[str]:
    """Follow local Markdown links once per page, including directory landing pages."""
    root = root.resolve()
    errors = []
    pending = list(ENTRY_POINTS)
    seen = set(ENTRY_POINTS)
    for name in pending:
        source = root / name
        try:
            text = source.read_text(encoding="utf-8")
        except (OSError, UnicodeError) as error:
            errors.append(f"{name}: cannot read entry point ({error})")
            continue
        for line, target in _destinations(text):
            try:
                url = urlsplit(target)
                if url.scheme or url.netloc or url.path.startswith("/"):
                    continue
                path = (
                    (source.parent / unquote(url.path)).resolve()
                    if url.path
                    else source
                )
                if not path.is_relative_to(root):
                    raise ValueError("Outside repository")
                if path.is_dir():
                    for landing in ("README.md", "index.md"):
                        if (path / landing).is_file():
                            path = (path / landing).resolve()
                            break
                if not path.is_relative_to(root) or not path.exists():
                    raise ValueError("Missing target")
                if path.suffix == ".md":
                    child = path.relative_to(root).as_posix()
                    if child not in seen:
                        seen.add(child)
                        pending.append(child)
                    if url.fragment and unquote(url.fragment) not in _headings(path):
                        raise ValueError("Missing heading")
                continue
            except (ValueError, OSError, RuntimeError):
                pass
            errors.append(f"{name}:{line}: invalid local link to {target}")
    return errors


def check_commands(root: Path, subcommands: set[str]) -> list[str]:
    """Check simple pnpm examples against the root manifest and CLI parser."""
    scripts = json.loads((root / "package.json").read_text(encoding="utf-8"))["scripts"]
    errors = []
    example = re.compile(
        r"(?:^|`)pnpm (?:--silent )?(?:run )?([a-z][\w:-]*)(?: ([a-z][\w-]*))?"
    )
    for name in ENTRY_POINTS:
        if name == "docs/generated-reference.md" or not (root / name).is_file():
            continue
        for number, line in enumerate(
            (root / name).read_text(encoding="utf-8").splitlines(), 1
        ):
            for match in example.finditer(line):
                script, subcommand = match.groups()
                if script not in scripts and script not in {
                    "install",
                    "exec",
                    "add",
                    "list",
                }:
                    errors.append(f"{name}:{number}: unknown root script {script}")
                elif script == "swarm" and subcommand and subcommand not in subcommands:
                    errors.append(
                        f"{name}:{number}: unknown swarm command {subcommand}"
                    )
    return errors
