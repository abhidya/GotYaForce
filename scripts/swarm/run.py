"""Compatibility entry point for the original script invocation."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from automation.cli import build_parser, entrypoint, main  # noqa: E402

__all__ = ["build_parser", "main"]

if __name__ == "__main__":
    entrypoint()
