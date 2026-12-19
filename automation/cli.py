"""Run from the repository root with uv run --locked python -m automation."""

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path
from uuid import uuid4

import httpx
from filelock import FileLock
from langchain_core.runnables import RunnableConfig
from langgraph.checkpoint.sqlite import SqliteSaver
from langgraph.types import Command

from automation.doctor import doctor
from automation.graphs.audit import build_audit
from automation.graphs.maintenance import Task, build_maintenance, read_target
from automation.repository import git


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser()
    commands = parser.add_subparsers(dest="action", required=True)
    commands.add_parser("audit", help="Inventory HEAD and run fast checks")
    commands.add_parser("links", help="Check the maintained Markdown entry points")
    diagnose = commands.add_parser("doctor", help="Check local model setup")
    diagnose.add_argument(
        "--smoke", action="store_true", help="Run author and reviewer on synthetic text"
    )
    review = commands.add_parser(
        "review-docs", help="Suggest documentation updates for the current diff"
    )
    review.add_argument(
        "--base", default="HEAD", help="Local Git revision to compare against"
    )
    review.add_argument(
        "--model", action="store_true", help="Ask the local model for advisory feedback"
    )
    task = commands.add_parser(
        "task", help="Propose a single reviewed maintenance edit"
    )
    task.add_argument("path")
    task.add_argument("goal")
    for name in ("status", "resume", "approve", "reject"):
        commands.add_parser(name).add_argument("thread")
    return parser


def main():
    parser = build_parser()
    args = parser.parse_args()
    if Path(git("rev-parse", "--show-toplevel")) != Path.cwd():
        parser.error("Run from repository root")
    if args.action == "review-docs":
        from automation.graphs.doc_review import build_doc_review

        review = build_doc_review().invoke({"base": args.base, "use_model": args.model})
        print(json.dumps(review, indent=2))
        return 0
    if args.action == "doctor":
        return doctor(args.smoke)
    if args.action == "links":
        from automation.quality.doc_links import check_commands, check_links

        errors = check_links(Path.cwd())
        commands = next(
            a for a in parser._actions if isinstance(a, argparse._SubParsersAction)
        )
        errors.extend(check_commands(Path.cwd(), set(commands.choices)))
        print("\n".join(errors) if errors else "Maintained document links passed.")
        return int(bool(errors))
    revision = git("rev-parse", "HEAD")
    if args.action == "audit":
        report = build_audit().invoke({"revision": revision})
        print(json.dumps(report, indent=2))
        return int(report["status"] != "passed")

    thread = uuid4().hex if args.action == "task" else args.thread
    if not re.fullmatch("[a-f0-9]{32}", thread):
        parser.error("Invalid thread ID")
    db = Path(git("rev-parse", "--absolute-git-dir")) / "swarm" / (thread + ".sqlite")
    db.parent.mkdir(exist_ok=True, mode=0o700)
    config: RunnableConfig = {"configurable": {"thread_id": thread}}
    payload: Task | Command | None = None
    if args.action == "task":
        payload = {
            "revision": revision,
            "path": args.path,
            "goal": args.goal,
            "original": read_target(args.path),
        }
    elif not db.is_file():
        parser.error("Unknown thread")
    print("Thread", thread, flush=True)
    with (
        FileLock(str(db) + ".lock", timeout=1),
        SqliteSaver.from_conn_string(str(db)) as saver,
    ):
        graph = build_maintenance(saver)
        state = graph.get_state(config)
        if args.action in {"approve", "reject"}:
            if not state.interrupts:
                parser.error("No pending approval")
            payload = Command(resume=args.action == "approve")
        elif args.action == "resume":
            if not state.next or state.interrupts:
                parser.error(
                    "Resume only interrupted execution errors. Use approve/reject for pending edits."
                )
            payload = None
        if args.action != "status":
            graph.invoke(payload, config)
            state = graph.get_state(config)
        public = {
            k: v
            for k, v in state.values.items()
            if k not in ("original", "candidate", "diff")
        }
        print(json.dumps(public, indent=2))
        if state.interrupts:
            print(state.values["diff"])
        elif state.next:
            print("Execution interrupted. Fix the error and resume this thread.")
            return 1
        return int(public.get("status") in {"blocked", "stale"})


def entrypoint() -> None:
    try:
        sys.exit(main())
    except (
        ValueError,
        KeyError,
        OSError,
        httpx.HTTPError,
        httpx.InvalidURL,
        subprocess.SubprocessError,
    ) as exc:
        sys.exit(f"Swarm stopped: {exc}")
