"""Exercise publication with a file-only Git transport and fake GitHub CLI."""

import contextlib
import json
import os
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from automation.pull_request import REPO, publish

RUN = subprocess.run
PR_URL = f"https://github.com/{REPO}/pull/42"


class PublishTests(unittest.TestCase):
    def setUp(self):
        home = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.bare = home / "upstream.git"
        checkout = home / "checkout"
        checkout.mkdir()
        self.enterContext(contextlib.chdir(checkout))
        self.env = {
            "PATH": os.environ["PATH"],
            "HOME": str(home),
            "GIT_CONFIG_NOSYSTEM": "1",
            "GIT_ALLOW_PROTOCOL": "file",
            "GIT_CONFIG_GLOBAL": str(home / ".gitconfig"),
        }
        self.git("config", "--global", "user.name", "Test")
        self.git("config", "--global", "user.email", "test@example.invalid")
        self.git("init", "-q", "-b", "main")
        Path("README.md").write_bytes(b"original\n")
        self.git("add", "README.md")
        self.git("commit", "-qm", "initial")
        self.git("clone", "--bare", ".", str(self.bare))
        self.git("remote", "add", "origin", f"https://github.com/{REPO}.git")
        self.revision = self.git("rev-parse", "HEAD")
        self.pulls = []
        self.pushes = 0
        self.enterContext(
            patch.dict(os.environ, GIT_DIR="invalid", GIT_INDEX_FILE="invalid")
        )
        self.enterContext(
            patch("automation.pull_request.subprocess.run", self.intercept)
        )

    def git(self, *args):
        return RUN(
            ["git", *args], env=self.env, capture_output=True, check=True, text=True
        ).stdout.strip()

    def intercept(self, command, **kwargs):
        self.assertNotIn("GIT_DIR", kwargs["env"])
        self.assertNotIn("GIT_INDEX_FILE", kwargs["env"])
        if command[0] == "git":
            args = list(command)
            if "push" in args:
                self.pushes += 1
                self.assertFalse(any(arg.startswith(("--force", "+")) for arg in args))
            if any(op in args for op in ("ls-remote", "push", "fetch")):
                args[args.index("origin")] = str(self.bare)
            kwargs["env"] = self.env
            return RUN(args, **kwargs)
        self.assertEqual(command[0], "gh")
        if command[1] == "api":
            self.assertTrue(command[2].startswith(f"repos/{REPO}/pulls?"))
            result = json.dumps(self.pulls)
        else:
            self.assertEqual(command[1:3], ("pr", "create"))
            self.assertIn("--draft", command)
            self.assertEqual(command[command.index("--repo") + 1], REPO)
            branch = command[command.index("--head") + 1]
            self.assertTrue(branch.startswith("codex/"))
            sha = self.git("--git-dir", str(self.bare), "rev-parse", branch)
            self.pulls.append(
                {
                    "state": "open",
                    "draft": True,
                    "html_url": PR_URL,
                    "base": {"ref": "main"},
                    "head": {"repo": {"full_name": REPO}, "ref": branch, "sha": sha},
                }
            )
            result = PR_URL + "\n"
        return subprocess.CompletedProcess(command, 0, stdout=result.encode())

    def publish(self, path="README.md", original="original\n"):
        return publish(
            revision=self.revision, path=path, original=original, candidate="edited\n"
        )

    def test_only_approved_change_and_retry(self):
        Path("other").write_bytes(b"private")
        self.git("add", "other")
        self.git("config", "user.name", "Local Author")
        self.git("config", "user.email", "local@example.invalid")
        index = self.git("write-tree")
        self.assertEqual(self.publish(), PR_URL)
        self.assertEqual(self.publish(), PR_URL)
        self.assertEqual(len(self.pulls), 1)
        self.assertEqual(self.pushes, 1)
        self.assertEqual(self.git("write-tree"), index)
        self.assertEqual(Path("README.md").read_bytes(), b"original\n")
        self.assertEqual(self.git("rev-parse", "HEAD"), self.revision)
        branch = self.pulls[0]["head"]["ref"]
        bare = ("--git-dir", str(self.bare))
        self.assertEqual(
            self.git(*bare, "show", "-s", "--format=%an <%ae>", branch),
            "Local Author <local@example.invalid>",
        )
        self.assertEqual(self.git(*bare, "ls-tree", "--name-only", branch), "README.md")
        self.assertEqual(self.git(*bare, "show", f"{branch}:README.md"), "edited")
        self.pulls[0]["draft"] = False
        with self.assertRaisesRegex(ValueError, "open draft"):
            self.publish()
        self.pulls.clear()
        self.git(*bare, "update-ref", f"refs/heads/{branch}", self.revision)
        with self.assertRaisesRegex(ValueError, "differs"):
            self.publish()
        self.assertEqual(self.pushes, 1)

    def test_retry_after_push_before_pr_creation(self):
        self.publish()
        head = self.pulls[0]["head"]
        self.pulls.clear()
        self.assertEqual(self.publish(), PR_URL)
        self.assertEqual(self.pulls[0]["head"], head)
        self.assertEqual(self.pushes, 1)

    def test_refusals_before_push(self):
        with self.assertRaisesRegex(ValueError, "Original"):
            self.publish(original="local edit\n")
        with self.assertRaisesRegex(ValueError, "regular"):
            self.publish("missing.md")
        with self.assertRaisesRegex(ValueError, "Invalid"):
            self.publish("../README.md")
        self.git("--git-dir", str(self.bare), "update-ref", "-d", "refs/heads/main")
        with self.assertRaisesRegex(ValueError, "main changed"):
            self.publish()
        self.git(
            "remote", "set-url", "--push", "origin", "https://github.com/other/repo.git"
        )
        with self.assertRaisesRegex(ValueError, "origin"):
            self.publish()
        self.assertFalse(self.pulls)
        self.assertEqual(self.pushes, 0)
