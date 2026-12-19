"""Compatibility entry point. Implementation lives in automation.quality."""

import runpy
import sys
from pathlib import Path

if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
    runpy.run_module("automation.quality.workflow_reference", run_name="__main__")
