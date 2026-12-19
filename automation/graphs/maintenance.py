"""Local model author, independent review, bounded repair and durable approval."""

import difflib
import json
import re
import subprocess
from pathlib import Path
from typing import Required, TypedDict

from langgraph.graph import END, START, StateGraph
from langgraph.types import interrupt

from automation.providers.local import local_model
from automation.repository import git as git


class Task(TypedDict, total=False):
    revision: Required[str]
    path: Required[str]
    goal: Required[str]
    original: Required[str]
    attempt: int
    candidate: str
    diff: str
    validation: str
    review: str
    status: str


def read_target(path):
    if not re.fullmatch(
        r"(README\.md|CONTRIBUTING\.md|docs/[\w./-]+\.md|(?:scripts|automation)/[\w./-]+\.(py|mjs))",
        path,
    ):
        raise ValueError("Choose a tracked Markdown document or Python/MJS script")
    file = Path(path)
    if (
        file.resolve() != Path.cwd() / path
        or file.as_posix() != path
        or ".." in file.parts
    ):
        raise ValueError("Use a canonical repository path without symlinks")
    git("ls-files", "--error-unmatch", "--", path)
    if file.stat().st_size > 48000:
        raise ValueError("Split tasks into files under 48 KB")
    source = file.read_bytes().decode()
    if not source.endswith("\n") or "\r" in source or "\0" in source:
        raise ValueError("Expected LF text with final newline")
    return source


def build_maintenance(saver, ask=local_model, *, proposal_only=False):
    def author(state):
        context = {
            k: state[k]
            for k in ("goal", "path", "original", "review", "validation", "diff")
            if k in state
        }
        reply = ask(
            'Implement the goal with one minimal exact replacement in original. Return {"old":"...", "new":"..."}.',
            context,
        )
        candidate = ""
        try:
            edit = json.loads(reply)
            old, new = edit["old"], edit["new"]
            if (
                isinstance(old, str)
                and old
                and isinstance(new, str)
                and state["original"].count(old) == 1
            ):
                candidate = state["original"].replace(old, new, 1)
        except (ValueError, KeyError, TypeError):
            pass
        path = state["path"]
        diff = (
            "".join(
                difflib.unified_diff(
                    state["original"].splitlines(True),
                    candidate.splitlines(True),
                    "a/" + path,
                    "b/" + path,
                )
            )
            if candidate
            else ""
        )
        return {
            "attempt": state.get("attempt", 0) + 1,
            "candidate": candidate,
            "diff": diff,
        }

    def validate(state):
        text, path = state["candidate"], state["path"]
        if (
            len(text.encode()) > 48000
            or not state["diff"]
            or not text.strip()
            or not text.endswith("\n")
            or re.search(r"[\x00-\x08\x0b-\x1f]", text)
        ):
            return {
                "validation": "Provide a unique replacement producing changed LF text"
            }
        try:
            git("apply", "--check", "--whitespace=error", "-", data=state["diff"])
            if path.endswith(".py"):
                compile(text, path, "exec")
            if path.endswith(".mjs"):
                subprocess.run(
                    ["node", "--input-type=module", "--check"],
                    input=text,
                    text=True,
                    check=True,
                    capture_output=True,
                    timeout=20,
                )
        except subprocess.CalledProcessError as error:
            return {"validation": error.stderr[-1500:] or "Patch rejected"}
        except SyntaxError as error:
            return {"validation": str(error)}
        return {"validation": "pass"}

    def review(state):
        if not state["diff"]:
            return {"review": "Missing or invalid replacement"}
        reply = ask(
            'Independently check scope, correctness, regressions and evidence. Return {"accept":true,"reason":"..."} or reject with accept false.',
            {k: state[k] for k in ("goal", "path", "original", "diff")},
        )
        try:
            decision = json.loads(reply)
            if decision.get("accept") is True:
                return {"review": "pass"}
            return {"review": "Rejected: " + str(decision.get("reason", ""))[:1500]}
        except (ValueError, AttributeError, TypeError):
            return {"review": "Malformed review"}

    def decide(state):
        if state["validation"] == state["review"] == "pass":
            return {"status": "awaiting_approval"}
        return {"status": "retry" if state["attempt"] < 3 else "blocked"}

    def approval(state):
        approved = interrupt({"path": state["path"], "diff": state["diff"]})
        return {"status": "approved" if approved is True else "rejected"}

    def apply_change(state):
        try:
            current = read_target(state["path"])
        except (OSError, ValueError, subprocess.CalledProcessError):
            return {"status": "stale"}
        if git("rev-parse", "HEAD") != state["revision"]:
            return {"status": "stale"}
        if current == state["candidate"]:
            return {"status": "applied"}
        if current != state["original"]:
            return {"status": "stale"}
        git("apply", "--whitespace=error", "-", data=state["diff"])
        return {"status": "applied"}

    graph = StateGraph(Task)
    for node in (author, validate, review, decide):
        graph.add_node(node)
    graph.add_edge(START, "author")
    graph.add_edge("author", "validate")
    graph.add_edge("author", "review")
    graph.add_edge(["validate", "review"], "decide")
    graph.add_conditional_edges(
        "decide",
        lambda s: s["status"],
        {
            "retry": "author",
            "blocked": END,
            "awaiting_approval": END if proposal_only else "approval",
        },
    )
    if proposal_only:
        return graph.compile(checkpointer=saver)
    graph.add_node(approval)
    graph.add_node(apply_change)
    graph.add_conditional_edges(
        "approval", lambda s: s["status"], {"approved": "apply_change", "rejected": END}
    )
    graph.add_edge("apply_change", END)
    return graph.compile(checkpointer=saver)
