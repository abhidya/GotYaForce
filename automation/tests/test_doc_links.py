import tempfile
import unittest
from pathlib import Path

from automation.quality.doc_links import ENTRY_POINTS, check_commands, check_links


class DocLinkTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        for name in ENTRY_POINTS:
            path = self.root / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.touch()
        self.doc = self.root / "docs/port-completion.md"

    def test_local_files_directories_and_images(self):
        (self.root / "a b(1).png").touch()
        (self.root / "AGENTS.md").write_text("# Usage\n")
        self.doc.write_text(
            "[guide](../AGENTS.md?raw=1#usage) [folder](../scripts/)\n"
            "![alt](../a%20b(1).png)\n[asset]: <../a b(1).png>\n"
        )
        self.assertEqual(check_links(self.root), [])

    def test_reports_source_line_and_target(self):
        self.doc.write_text(
            "[guide](../README.md)\n[old](gone.md)\n[image]: absent.png\n"
        )
        self.assertEqual(
            check_links(self.root),
            [
                "docs/port-completion.md:2: invalid local link to gone.md",
                "docs/port-completion.md:3: invalid local link to absent.png",
            ],
        )

    def test_ignores_code_and_external_urls(self):
        self.doc.write_text(
            "```md\n[example](missing.md)\n```\n`[example](missing.md)`\n"
            "[url](https://example.invalid/) [email](mailto:a@example.invalid)\n"
            "## Setup\n[section](#setup) [asset](/public/image.png)\n"
        )
        self.assertEqual(check_links(self.root), [])

    def test_missing_entry_point_and_parent_escape(self):
        (self.root / "README.md").unlink()
        self.doc.write_text("[parent](../../)")
        errors = check_links(self.root)
        self.assertEqual(len(errors), 2)
        self.assertIn("README.md: cannot read", errors[0])
        self.assertIn("invalid local link", errors[1])

    def test_heading_drift(self):
        self.doc.write_text("## Setup\n[works](#setup) [broken](#retired)\n")
        errors = check_links(self.root)
        self.assertEqual(len(errors), 1)
        self.assertIn("#retired", errors[0])

    def test_recursive_html_directory_and_cycle(self):
        (self.root / "README.md").write_text('<a href="guides/">Guides</a>')
        directory = self.root / "guides"
        directory.mkdir()
        (directory / "index.md").write_text(
            "[back](../README.md) [next](nested.md#missing)\n"
        )
        (directory / "nested.md").write_text(
            '# Usage\n<img src="gone.svg">\n`<img src="example.png">`'
        )
        self.assertEqual(
            check_links(self.root),
            [
                "guides/index.md:1: invalid local link to nested.md#missing",
                "guides/nested.md:2: invalid local link to gone.svg",
            ],
        )

    def test_command_drift(self):
        (self.root / "package.json").write_text('{"scripts":{"swarm":"example"}}')
        self.doc.write_text(
            "pnpm swarm doctor\nTry `pnpm swarm retired` or `pnpm old:command`.\n"
        )
        self.assertEqual(len(check_commands(self.root, {"doctor"})), 2)
