"""LangSmith Studio workflow for one operator-reviewed draft pull request."""

import subprocess
from typing import TypedDict

from langgraph.graph import END, START, StateGraph
from langgraph.types import interrupt

from automation.graphs.maintenance import Task, build_maintenance, read_target
from automation.providers.local import local_model
from automation.pull_request import publish, review_id
from automation.repository import git


class Request(TypedDict):
    path: str
    goal: str


class Contribution(Task, total=False):
    pull_request: str
    approved: str


def build_contribution(ask=local_model, *, publisher=publish, saver=None):
    def prepare(state):
        path = state["path"]
        original = read_target(path)
        revision = git("rev-parse", "HEAD")
        if (
            subprocess.check_output(["git", "show", f"{revision}:{path}"])
            != original.encode()
        ):
            raise ValueError("Choose a file without uncommitted changes")
        if not state["goal"].strip():
            raise ValueError("Supply the maintenance goal")
        return {
            "original": original,
            "revision": revision,
            "attempt": 0,
            "status": "preparing",
            "review": "",
            "validation": "",
            "diff": "",
            "candidate": "",
            "approved": "",
            "pull_request": "",
        }

    def approval(state):
        token = review_id(state["revision"], state["path"], state["candidate"])
        confirm = "draft " + token[:12]
        answer = interrupt(
            {
                "action": "Push this edit and open a draft PR against abhidya/GotYaForce main",
                "revision": state["revision"],
                "path": state["path"],
                "diff": state["diff"],
                "patch_and_syntax_checks": state["validation"],
                "model_review": state["review"],
                "instructions": "Resume with this JSON string to publish. Any other answer rejects.",
                "confirm": confirm,
            },
            response_schema={"type": "string", "enum": ["reject", confirm]},
        )
        if answer != confirm:
            return {"status": "rejected"}
        return {"approved": token, "status": "approved"}

    def open_draft(state):
        if (
            state["approved"]
            != review_id(state["revision"], state["path"], state["candidate"])
            or state["validation"] != "pass"
            or state["review"] != "pass"
            or git("rev-parse", "HEAD") != state["revision"]
            or read_target(state["path"]) != state["original"]
        ):
            return {"status": "stale"}
        url = publisher(
            revision=state["revision"],
            path=state["path"],
            original=state["original"],
            candidate=state["candidate"],
        )
        return {"status": "draft_open", "pull_request": url}

    graph = StateGraph(Contribution, input_schema=Request)
    graph.add_node(prepare)
    graph.add_node("propose", build_maintenance(None, ask, proposal_only=True))
    graph.add_node(approval)
    graph.add_node(open_draft)
    graph.add_edge(START, "prepare")
    graph.add_edge("prepare", "propose")
    graph.add_conditional_edges(
        "propose",
        lambda s: s["status"],
        {"awaiting_approval": "approval", "blocked": END},
    )
    graph.add_conditional_edges(
        "approval", lambda s: s["status"], {"approved": "open_draft", "rejected": END}
    )
    graph.add_edge("open_draft", END)
    return graph.compile(checkpointer=saver)


graph = build_contribution()
