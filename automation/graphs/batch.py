"""Batch coordination for the existing local analysis CLI."""

import operator
from pathlib import Path
from typing import Annotated, TypedDict

from langgraph.graph import END, START, StateGraph
from langgraph.types import Send


class Batch(TypedDict, total=False):
    jobs: list[tuple[str, str]]
    completed: Annotated[list[str], operator.add]
    errors: Annotated[list[str], operator.add]


def plan_batch(paths, output=None):
    inputs = sorted(paths)
    if not inputs:
        raise ValueError("No matching inputs")
    if output and len(inputs) > 1:
        raise ValueError("A single output cannot hold multiple results")
    targets = [
        Path(output) if output else path.with_suffix(".clean.c") for path in inputs
    ]
    destinations = {path.resolve() for path in targets}
    if len(destinations) != len(inputs) or destinations.intersection(
        path.resolve() for path in inputs
    ):
        raise ValueError("Output aliases another input or output")
    # Different paths can still share the same file through hard links.
    seen = set()
    for index, path in enumerate([*inputs, *targets]):
        try:
            info = path.stat()
        except FileNotFoundError:
            continue
        identity = info.st_dev, info.st_ino
        if index >= len(inputs) and identity in seen:
            raise ValueError("Output aliases another input or output")
        seen.add(identity)
    return [(str(src), str(dst)) for src, dst in zip(inputs, targets, strict=True)]


def build_batch(transform):
    def dispatch(state):
        return [
            Send("process", {"source": src, "target": dst})
            for src, dst in state["jobs"]
        ]

    def process(state):
        try:
            source = Path(state["source"]).read_text(encoding="utf-8")
            result = transform(source)
            if not result.strip():
                raise ValueError("Empty response")
            Path(state["target"]).write_text(result, encoding="utf-8")
            return {"completed": [state["target"]]}
        except (
            OSError,
            ValueError,
            RuntimeError,
            KeyError,
            IndexError,
            TypeError,
        ) as error:
            return {"errors": [f"{state['source']}: {error}"]}

    graph = StateGraph(Batch)
    graph.add_node("process", process)
    graph.add_conditional_edges(START, dispatch, ["process"])
    graph.add_edge("process", END)
    return graph.compile()
