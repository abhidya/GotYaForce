"""Publish one approved edit without changing the caller's branch or index."""

import hashlib
import json
import os
import re
import subprocess
import tempfile
from pathlib import Path, PurePosixPath
from urllib.parse import urlencode

REPO = "abhidya/gotyaforce"
ORIGIN = re.compile(
    rf"(?:https://github\.com/|git@github\.com:|ssh://git@github\.com/){REPO}(?:\.git)?",
    re.IGNORECASE,
)


def review_id(revision: str, path: str, candidate: str) -> str:
    return hashlib.sha256(f"{revision}\0{path}\0{candidate}".encode()).hexdigest()


def publish(*, revision: str, path: str, original: str, candidate: str) -> str:
    """Return the draft URL. The goal and review transcript stay local."""
    target = PurePosixPath(path)
    if (
        not re.fullmatch("[0-9a-f]{40}", revision)
        or not re.fullmatch(r"[\w./-]+", path)
        or target.is_absolute()
        or path != target.as_posix()
        or ".." in target.parts
        or candidate == original
    ):
        raise ValueError("Invalid revision, path or unchanged candidate")

    digest = review_id(revision, path, candidate)
    branch = f"codex/maintenance-{digest[:24]}"
    ref = f"refs/heads/{branch}"
    root = Path.cwd()
    env = {k: v for k, v in os.environ.items() if not k.startswith(("GIT_", "GH_REPO"))}
    env.update(GIT_TERMINAL_PROMPT="0", GH_HOST="github.com", GH_PROMPT_DISABLED="1")

    with tempfile.TemporaryDirectory() as folder:
        clone = Path(folder) / "review"
        hooks = Path(folder) / "empty-hooks"
        hooks.mkdir()

        def run(*args: str, cwd: Path = clone, data: bytes | None = None) -> str:
            return subprocess.run(
                args,
                cwd=cwd,
                env=env,
                input=data,
                capture_output=True,
                check=True,
                timeout=180,
            ).stdout.decode()

        def git(*args: str, cwd: Path = clone, data: bytes | None = None) -> str:
            return run(
                "git",
                "-c",
                f"core.hooksPath={hooks}",
                "--no-replace-objects",
                *args,
                cwd=cwd,
                data=data,
            ).rstrip("\n")

        def check_origin(cwd: Path) -> str:
            url = git("remote", "get-url", "--all", "origin", cwd=cwd)
            push = git("remote", "get-url", "--push", "--all", "origin", cwd=cwd)
            if not ORIGIN.fullmatch(url) or not ORIGIN.fullmatch(push):
                raise ValueError(f"Expected GitHub origin {REPO}")
            return url

        url = check_origin(root)
        if git("rev-parse", "HEAD", cwd=root) != revision:
            raise ValueError("Local HEAD changed")
        git(
            "clone",
            "--local",
            "--shared",
            "--no-checkout",
            str(root),
            str(clone),
            cwd=root,
        )
        git("remote", "set-url", "origin", url)
        check_origin(clone)

        # Build the approved tree from Git objects, without checkout filters or
        # any staged, untracked or unrelated edits from the caller's worktree.
        git("read-tree", revision)
        entry = git("ls-tree", "-z", revision, "--", path)
        if not re.fullmatch(
            r"100(?:644|755) blob [0-9a-f]{40}\t" + re.escape(path) + r"\0", entry
        ):
            raise ValueError("Expected a tracked regular file")
        mode, _, blob = entry.split("\t")[0].split()
        if run("git", "--no-replace-objects", "cat-file", "blob", blob) != original:
            raise ValueError("Original differs from the committed file")
        oid = git("hash-object", "-w", "--stdin", data=candidate.encode())
        git("update-index", "--cacheinfo", mode, oid, path)
        tree = git("write-tree")

        def remote_head() -> str | None:
            refs = {
                name: sha
                for sha, name in (
                    line.split()
                    for line in git(
                        "ls-remote", "--heads", "origin", "refs/heads/main", ref
                    ).splitlines()
                )
            }
            if refs.get("refs/heads/main") != revision:
                raise ValueError("Origin main changed")
            return refs.get(ref)

        query = urlencode({"head": f"abhidya:{branch}", "state": "all"})
        pulls = json.loads(run("gh", "api", f"repos/{REPO}/pulls?{query}"))
        head = remote_head()
        title = f"Update {path}"
        if head:
            git("fetch", "--no-tags", "origin", ref)
            if (
                git("rev-parse", "FETCH_HEAD") != head
                or git("show", "-s", "--format=%P %T", head) != f"{revision} {tree}"
            ):
                raise ValueError("Branch differs from approved change")
        elif pulls:
            raise ValueError("Existing PR has no matching branch")
        else:
            # The disposable clone does not inherit checkout-local author settings.
            name = git("config", "--get", "user.name", cwd=root)
            email = git("config", "--get", "user.email", cwd=root)
            commit = git(
                "-c",
                f"user.name={name}",
                "-c",
                f"user.email={email}",
                "commit-tree",
                tree,
                "-p",
                revision,
                "-m",
                title,
            )
            git("push", "--no-follow-tags", "origin", f"{commit}:{ref}")
            head = commit

        if remote_head() != head:
            raise ValueError("Published branch changed")
        if pulls:
            pr = pulls[0]
            if not (
                len(pulls) == 1
                and pr["state"] == "open"
                and pr["draft"]
                and pr["head"]["repo"]["full_name"].lower() == REPO
                and pr["head"]["sha"] == head
                and pr["head"]["ref"] == branch
                and pr["base"]["ref"] == "main"
            ):
                raise ValueError("Existing PR is not the expected open draft")
            return pr["html_url"]
        return run(
            "gh",
            "pr",
            "create",
            "--repo",
            REPO,
            "--draft",
            "--base",
            "main",
            "--head",
            branch,
            "--title",
            title,
            "--body",
            "Single approved maintenance edit. Review the diff and CI results before merging.",
        ).strip()
