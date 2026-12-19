"""Keep the original unittest discovery command working."""

import unittest
from pathlib import Path


def load_tests(loader, tests, pattern):
    root = Path(__file__).resolve().parents[2]
    return unittest.TestLoader().discover(
        str(root / "automation" / "quality"), top_level_dir=str(root)
    )
