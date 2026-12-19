"""End-to-end checks use an isolated Git repository and the real policy CLI."""

import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

POLICY = Path(__file__).with_name("policy.py").resolve()


class PolicyTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
        self.env.update(
            QUALITY_BASE="", GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM="1"
        )
        self.git("init", "-q")
        self.write("scripts/swarm/old.py", b"pass\n")
        self.write("research/notes.md", b"existing")
        self.write("research/analysis_sessions/legacy.json", b"legacy")
        self.write("research/prior.bin", b"x" * 1024**2)
        self.commit()

    def write(self, name, data):
        path = self.root / name
        path.parent.mkdir(exist_ok=True, parents=True)
        path.write_bytes(data)
        return path

    def git(self, *args):
        return subprocess.check_output(
            ["git", *args], cwd=self.root, env=self.env, text=True
        ).strip()

    def commit(self):
        self.git("add", "-A")
        self.git(
            "-c",
            "user.name=Test",
            "-c",
            "user.email=test@example.invalid",
            "commit",
            "-qm",
            "fixture",
        )

    def policy(self, *args, fail=False):
        proc = subprocess.run(
            [sys.executable, POLICY, *args],
            cwd=self.root,
            env=self.env,
            text=True,
            capture_output=True,
            check=False,
        )
        self.assertEqual(proc.returncode, int(fail), proc.stdout + proc.stderr)
        self.assertFalse(proc.stderr)
        return proc.stdout

    def test_new_paths_and_existing_evidence(self):
        self.write("research/new notes.md", b"evidence")
        self.write(".editorconfig", b"root = true")
        self.policy()
        self.write("clutter.txt", b"note")
        self.write("scratch/notes.md", b"note")
        output = self.policy(fail=True)
        self.assertIn("clutter.txt", output)
        self.assertIn("scratch/notes.md", output)

    def test_automation_migration(self):
        self.write("pyproject.toml", b"[project]\n")
        self.write("uv.lock", b"version = 1\n")
        module = self.write("automation/graphs/example.py", b"pass\n")
        self.policy()
        self.git("add", ".")
        self.policy("--staged")
        module.write_bytes(b"path = '" + b"D" + b":/rig/state'\n")
        self.assertIn("machine-specific", self.policy(fail=True))
        self.policy("--staged")
        self.git("add", ".")
        self.assertIn("machine-specific", self.policy("--staged", fail=True))

    def test_forced_artifacts_and_staged_deletion(self):
        self.write("research/transcripts/one.json", b"{}")
        self.write("scripts/swarm/agent.sqlite-wal", b"cache")
        self.write("research/llm_interactions_1.json", b"{}")
        self.policy("--staged")
        self.git("add", "-f", ".")
        output = self.policy("--staged", fail=True)
        self.assertEqual(output.count("keep local"), 3)
        self.git("reset", "--quiet")
        self.git("rm", "-q", "research/analysis_sessions/legacy.json")
        self.policy("--staged")

    def test_staged_bytes_and_revision(self):
        path = self.write(
            "scripts/swarm/old.py", b"p = '" + b"/" + b"Users/test/private'\n"
        )
        self.git("add", ".")
        path.write_text("pass\n")
        self.policy()
        self.assertIn("machine-specific", self.policy("--staged", fail=True))
        base = self.git("rev-parse", "HEAD")
        self.write("scripts/swarm/old.py", b"path = '" + b"D" + b":/rig/state'\n")
        self.commit()
        self.policy()
        self.assertIn("machine-specific", self.policy("--base", base, fail=True))
        self.env["QUALITY_BASE"] = base
        self.policy(fail=True)
        self.policy("--staged")

    def test_duplicate_and_oversized_binary(self):
        self.write("research/copy.bin", b"x" * 1024**2)
        self.assertIn("duplicates research/prior.bin", self.policy())
        path = self.write("research/new.bin", b"\0" * (5 * 1024**2))
        self.assertIn("binary", self.policy(fail=True))
        self.git("add", "-A")
        path.unlink()
        self.assertIn("binary", self.policy("--staged", fail=True))


if __name__ == "__main__":
    unittest.main()
