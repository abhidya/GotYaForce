"""Legacy import used by the standalone analysis command."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from automation.graphs.batch import Batch, build_batch, plan_batch  # noqa: E402

__all__ = ["Batch", "build_batch", "plan_batch"]
