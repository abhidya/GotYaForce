"""Check a local server without sending repository files."""

import contextlib
import os
import sys
import tempfile
from importlib.metadata import version
from pathlib import Path

from langchain_core.runnables import RunnableConfig
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.types import Command

from automation.graphs.maintenance import build_maintenance
from automation.providers.local import endpoint, listed_models, selected_model


def doctor(smoke):
    print(f"Python {sys.version.split()[0]}, LangGraph {version('langgraph')}")
    print(f"API {endpoint()}", flush=True)
    model = selected_model()
    print(f"Selected model {model!r}")
    if not smoke:
        # Explicit IDs bypass discovery when running a task, so probe them here.
        if os.getenv("LLM_MODEL", "").strip() and model not in listed_models():
            raise ValueError(
                "Configured ID is not listed. Check LLM_MODEL or try doctor --smoke with an explicit alias."
            )
        print("Model listed. Run pnpm swarm doctor --smoke to test generation.")
        return 0

    print("Testing the author and reviewer with a synthetic file...", flush=True)
    with tempfile.TemporaryDirectory() as folder, contextlib.chdir(folder):
        Path("sample.py").write_bytes(b"x = 1\n")
        graph = build_maintenance(InMemorySaver())
        config: RunnableConfig = {"configurable": {"thread_id": "smoke"}}
        result = graph.invoke(
            {
                "revision": "synthetic",
                "path": "sample.py",
                "original": "x = 1\n",
                "goal": "Change only the numeral 1 to 2, preserving spaces and newline.",
            },
            config,
        )
        if result.get("__interrupt__"):
            graph.invoke(Command(resume=False), config)
            if result["candidate"] == "x = 2\n":
                print(
                    "Passed author, patch validation, review and rejection. No repository files were sent or edited."
                )
                return 0
        raise ValueError(
            "Model did not produce and approve the expected edit. Check JSON instruction following or try another chat model."
        )
