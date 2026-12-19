"""Inspect the CLI and compiled graphs without invoking tasks or reading secrets."""

import argparse
import ast
import importlib
import json
from pathlib import Path

AUTOMATION = Path(__file__).resolve().parents[1]
ROOT = AUTOMATION.parent


def variables(path: Path) -> list[str]:
    """Only show literal variable names. Never read values or defaults."""
    names = set()
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        if (
            isinstance(node, ast.Call)
            and node.args
            and ast.unparse(node.func)
            in {
                "os.getenv",
                "os.environ.get",
            }
        ):
            key = node.args[0]
        elif (
            isinstance(node, ast.Subscript) and ast.unparse(node.value) == "os.environ"
        ):
            key = node.slice
        else:
            continue
        if isinstance(key, ast.Constant) and isinstance(key.value, str):
            names.add(key.value)
    return sorted(names)


def graph_factory(path: Path):
    """Find modules that construct StateGraph, requiring a predictable factory."""
    tree = ast.parse(path.read_text(encoding="utf-8"))
    if not any(
        isinstance(n, ast.Call) and ast.unparse(n.func).split(".")[-1] == "StateGraph"
        for n in ast.walk(tree)
    ):
        return None
    name = "build_" + path.stem
    if not any(isinstance(n, ast.FunctionDef) and n.name == name for n in tree.body):
        raise ValueError(f"{path.name} needs a {name} factory for documentation")
    return name


def reference():
    from automation.cli import build_parser

    parser = build_parser()
    commands = next(
        action.choices
        for action in parser._actions
        if isinstance(action, argparse._SubParsersAction)
    )
    cli = []
    for name, sub in sorted(commands.items()):
        args = []
        for action in sub._actions:
            if action.dest == "help":
                continue
            if action.option_strings:
                arg = action.option_strings[-1]
                if action.nargs != 0:
                    arg += " " + action.dest.upper()
                args.append(arg if action.required else f"[{arg}]")
            else:
                args.append(action.dest.upper())
        cli.append(" ".join([name, *args]))

    graphs = {}
    config = {}
    sources = [*AUTOMATION.glob("*.py"), ROOT / "scripts/deobfuscate.py"]
    for area in ("graphs", "providers", "quality"):
        sources.extend((AUTOMATION / area).rglob("*.py"))
    for path in sorted(sources):
        if path.name.startswith("test_"):
            continue
        if names := variables(path):
            config[path.relative_to(ROOT).as_posix()] = names
        factory_name = graph_factory(path)
        if not factory_name:
            continue
        module = importlib.import_module(
            ".".join(path.relative_to(ROOT).with_suffix("").parts)
        )
        factory = getattr(module, factory_name)
        compiled = factory(None) if path.stem in {"maintenance", "batch"} else factory()
        graphs[path.stem] = sorted(
            (edge.source, edge.target, edge.data or "")
            for edge in compiled.get_graph().edges
        )
    return {"cli": cli, "graphs": graphs, "config": config}


if __name__ == "__main__":
    print(json.dumps(reference()))
