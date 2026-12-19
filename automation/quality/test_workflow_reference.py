import tempfile
import unittest
from pathlib import Path

from automation.quality.workflow_reference import graph_factory, variables


class ReferenceTests(unittest.TestCase):
    def test_new_graph_registration(self):
        with tempfile.TemporaryDirectory() as folder:
            module = Path(folder) / "new_graph.py"
            module.write_text("def example(): return StateGraph(State)")
            with self.assertRaisesRegex(ValueError, "build_new_graph"):
                graph_factory(module)
            module.write_text("def build_new_graph(): return StateGraph(State)")
            self.assertEqual(graph_factory(module), "build_new_graph")

    def test_env_names_only(self):
        with tempfile.TemporaryDirectory() as folder:
            module = Path(folder) / "client.py"
            module.write_text(
                "token = os.environ['TOKEN']\nmode = os.getenv('MODE', 'private')"
            )
            self.assertEqual(variables(module), ["MODE", "TOKEN"])
            self.assertIsNone(graph_factory(module))
