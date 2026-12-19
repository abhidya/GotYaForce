"""Read-only audit of committed inventory and current contributor checks."""

import subprocess
from collections import defaultdict
from pathlib import Path
from typing import Required, TypedDict

from langgraph.graph import END, START, StateGraph


class Audit(TypedDict, total=False):
    revision: Required[str]
    inventory: dict
    checks: dict
    status: str


def inventory(revision):
    raw = subprocess.check_output(
        ["git", "ls-tree", "-rlz", revision], timeout=60
    ).decode("utf-8", "replace")
    sizes = defaultdict(int)
    copies = defaultdict(list)
    roots = []
    files = 0
    for entry in raw.rstrip("\0").split("\0"):
        meta, path = entry.split("\t", 1)
        _, kind, oid, length = meta.split()
        if kind != "blob":
            continue
        files += 1
        length = int(length)
        group, sep, _ = path.partition("/")
        sizes[group if sep else "(root)"] += length
        if not sep and Path(path).suffix.lower() in {".zip", ".gci"}:
            roots.append(path)
        if length >= 1024 * 1024:
            copies[oid, length].append(path)
    return {
        "files": files,
        "bytes_by_directory": dict(sorted(sizes.items())),
        "root_files_to_review": roots,
        "duplicate_groups_over_1_mib": [
            paths for paths in copies.values() if len(paths) > 1
        ],
    }


def checks(state):
    commands = {
        "unstaged": ["git", "diff", "--check"],
        "staged": ["git", "diff", "--cached", "--check"],
        "policy": [
            "node",
            "--test",
            "scripts/repository-policy.test.mjs",
            "scripts/audit-family-state-machines.test.mjs",
            "scripts/network-gate.test.mjs",
        ],
    }
    results = {}
    for name, command in commands.items():
        try:
            run = subprocess.run(
                command, check=False, capture_output=True, text=True, timeout=90
            )
            results[name] = (
                "pass"
                if run.returncode == 0
                else f"exit {run.returncode}: " + (run.stdout + run.stderr)[-3000:]
            )
        except (OSError, subprocess.TimeoutExpired) as error:
            results[name] = str(error)
    return {"checks": results}


def summarize(state):
    passed = all(value == "pass" for value in state["checks"].values())
    return {"status": "passed" if passed else "blocked"}


def scan(state: Audit):
    return {"inventory": inventory(state["revision"])}


def build_audit():
    graph = StateGraph(Audit)
    graph.add_node("scan", scan)
    graph.add_node("validate", checks)
    graph.add_node("summarize", summarize)
    graph.add_edge(START, "scan")
    graph.add_edge(START, "validate")
    graph.add_edge(["scan", "validate"], "summarize")
    graph.add_edge("summarize", END)
    return graph.compile()
