import contextlib
import json
import os
import subprocess
import sys
import tempfile
import threading
import unittest
from concurrent.futures import ThreadPoolExecutor
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from unittest.mock import Mock, patch

from langchain_core.runnables import RunnableConfig
from langgraph.checkpoint.sqlite import SqliteSaver
from langgraph.types import Command

from automation.graphs.audit import build_audit
from automation.graphs.batch import build_batch, plan_batch
from automation.graphs.contribution import Request, build_contribution
from automation.graphs.doc_review import build_doc_review
from automation.graphs.maintenance import Task, build_maintenance, read_target
from automation.repository import git

ROOT = Path(__file__).resolve().parents[2]
LEGACY_CLI = ROOT / "scripts/swarm/run.py"


class WorkflowTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.enterContext(contextlib.chdir(tmp.name))
        # Keep fixture commits independent of the caller's index, hooks and signing.
        env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
        env.update(GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM="1")
        self.enterContext(patch.dict(os.environ, env, clear=True))
        git("init", "-q")
        self.file = Path("scripts/sample.py")
        self.file.parent.mkdir()
        self.file.write_bytes(b"x = 1\n")
        git("add", ".")
        git(
            "-c",
            "user.name=Test",
            "-c",
            "user.email=test@example.org",
            "commit",
            "-qm",
            "init",
        )
        self.task: Task = {
            "revision": git("rev-parse", "HEAD"),
            "path": self.file.as_posix(),
            "original": read_target(self.file.as_posix()),
            "goal": "Set x to two",
        }
        self.config: RunnableConfig = {"configurable": {"thread_id": "sample"}}

    def run_graph(self, ask, payload):
        with SqliteSaver.from_conn_string("graph.sqlite") as saver:
            return build_maintenance(saver, ask).invoke(payload, self.config)

    @staticmethod
    def accept(role, _):
        return '{"old":"1","new":"2"}' if "Implement" in role else '{"accept":true}'

    def test_studio_review_bound_to_checkpoint(self):
        publish = Mock(return_value="https://example.invalid/pull/1")
        request: Request = {"path": self.file.as_posix(), "goal": "Set x to two"}
        with SqliteSaver.from_conn_string("studio.sqlite") as saver:
            graph = build_contribution(self.accept, publisher=publish, saver=saver)
            graph.invoke(request, self.config)
            review = graph.get_state(self.config).interrupts[0].value
            self.assertIn("+x = 2", review["diff"])
            publish.assert_not_called()
        with SqliteSaver.from_conn_string("studio.sqlite") as saver:
            graph = build_contribution(self.accept, publisher=publish, saver=saver)
            state = graph.invoke(Command(resume=review["confirm"]), self.config)
            self.assertEqual(state["pull_request"], publish.return_value)
            publish.assert_called_once_with(
                path=self.file.as_posix(),
                revision=git("rev-parse", "HEAD"),
                original="x = 1\n",
                candidate="x = 2\n",
            )
        self.assertEqual(self.file.read_text(), "x = 1\n")

    def test_studio_reject_and_stale(self):
        publish = Mock()
        with SqliteSaver.from_conn_string("studio.sqlite") as saver:
            graph = build_contribution(self.accept, publisher=publish, saver=saver)
            request: Request = {"path": self.file.as_posix(), "goal": "Set x to two"}
            graph.invoke(request, self.config)
            rejected = graph.invoke(Command(resume=True), self.config)
            self.assertEqual(rejected["status"], "rejected")
            graph.invoke(request, self.config)
            review = graph.get_state(self.config).interrupts[0].value
            self.file.write_text("local edit\n")
            stale = graph.invoke(Command(resume=review["confirm"]), self.config)
            self.assertEqual(stale["status"], "stale")
            publish.assert_not_called()

    def test_parallel_threads(self):
        def propose(index):
            config: RunnableConfig = {"configurable": {"thread_id": str(index)}}
            with SqliteSaver.from_conn_string(f"{index}.sqlite") as saver:
                graph = build_maintenance(saver, self.accept)
                task = self.task.copy()
                task["goal"] = f"request {index}"
                result = graph.invoke(task, config)
                return result["goal"], result["status"]

        with ThreadPoolExecutor(max_workers=2) as pool:
            results = list(pool.map(propose, [1, 2]))
        self.assertEqual(
            results,
            [("request 1", "awaiting_approval"), ("request 2", "awaiting_approval")],
        )
        self.assertEqual(self.file.read_text(), self.task["original"])

    def test_revision_change(self):
        self.run_graph(self.accept, self.task)
        git(
            "-c",
            "user.name=Test",
            "-c",
            "user.email=test@example.org",
            "commit",
            "--allow-empty",
            "-qm",
            "advance",
        )
        self.assertEqual(self.run_graph(None, Command(resume=True))["status"], "stale")
        self.assertEqual(self.file.read_text(), self.task["original"])

    def test_stale_approval(self):
        self.run_graph(self.accept, self.task)
        self.file.write_text("x = 5\n")
        self.assertEqual(self.run_graph(None, Command(resume=True))["status"], "stale")
        self.assertEqual(self.file.read_text(), "x = 5\n")

    def test_deleted(self):
        self.run_graph(self.accept, self.task)
        self.file.unlink()
        self.assertEqual(self.run_graph(None, Command(resume=True))["status"], "stale")

    def test_rejection(self):
        self.run_graph(self.accept, self.task)
        self.assertEqual(
            self.run_graph(None, Command(resume=False))["status"], "rejected"
        )
        self.assertEqual(self.file.read_text(), self.task["original"])

    def test_syntax_failure(self):
        def bad(role, ctx):
            return (
                '{"old":"x = 1","new":"break"}'
                if "Implement" in role
                else '{"accept":true}'
            )

        result = self.run_graph(bad, self.task)
        self.assertEqual((result["attempt"], result["status"]), (3, "blocked"))

    def test_repair_and_resume_after_error(self):
        def broken(role, ctx):
            if "Implement" in role:
                return self.accept(role, ctx)
            raise ConnectionError("offline")

        with self.assertRaises(ConnectionError):
            self.run_graph(broken, self.task)
        replies = iter([None, '{"old":"1","new":"2"}', '{"accept":true}'])
        result = self.run_graph(lambda *args: next(replies), None)
        self.assertEqual(
            (result["attempt"], result["status"]), (2, "awaiting_approval")
        )

    def test_malformed(self):
        result = self.run_graph(lambda *_: "invalid", self.task)
        self.assertEqual(result["status"], "blocked")

    def test_scope(self):
        for name in (
            "../README.md",
            "scripts/../README.md",
            ".env",
            "scripts/sample.txt",
        ):
            with self.assertRaises(ValueError):
                read_target(name)

    def test_audit_failure(self):
        # Test fixture lacks the repository policy tests.
        report = build_audit().invoke({"revision": self.task["revision"]})
        self.assertEqual(report["status"], "blocked")
        self.assertEqual(report["inventory"]["files"], 1)

    def test_batch(self):
        paths = [Path("one.c"), Path("two.c")]
        for path in paths:
            path.write_text(path.name)
        with self.assertRaises(ValueError):
            plan_batch(paths, "same.c")
        with self.assertRaises(ValueError):
            plan_batch(paths[:1], "one.c")
        result = build_batch(lambda s: "" if s == "one.c" else s.upper()).invoke(
            {"jobs": plan_batch(paths)}
        )
        self.assertEqual(len(result["errors"]), 1)
        self.assertEqual(Path("two.clean.c").read_text(), "TWO.C")
        self.assertFalse(Path("one.clean.c").exists())

    def test_cli_across_processes(self):
        accept = self.accept
        fail_next = threading.Event()

        class LocalModel(BaseHTTPRequestHandler):
            def do_GET(self):
                self.send_response(200 if self.path == "/v1/models" else 404)
                self.end_headers()
                self.wfile.write(b'{"data":[{"id":"test"}]}')

            def do_POST(self):
                request = json.loads(
                    self.rfile.read(int(self.headers["Content-Length"]))
                )
                if fail_next.is_set():
                    fail_next.clear()
                    self.send_error(503, "simulated interruption")
                    return
                reply = (
                    "synthetic output"
                    if "stream" in request
                    else accept(request["messages"][0]["content"], None)
                )
                self.send_response(200)
                self.end_headers()
                self.wfile.write(
                    json.dumps({"choices": [{"message": {"content": reply}}]}).encode()
                )

        with ThreadingHTTPServer(("127.0.0.1", 0), LocalModel) as server:
            threading.Thread(target=server.serve_forever, daemon=True).start()
            env = dict(
                os.environ,
                LLM_MODEL="test",
                LLM_API_KEY="test",
                LLM_API_BASE=f"http://127.0.0.1:{server.server_port}/v1",
            )

            def cli(*args, legacy=False):
                entry = [LEGACY_CLI] if legacy else ["-m", "automation"]
                return subprocess.check_output(
                    [sys.executable, *entry, *args],
                    env=env if legacy else dict(env, PYTHONPATH=str(ROOT)),
                    text=True,
                    timeout=45,
                )

            try:
                Path("sample.c").write_text("synthetic input")
                subprocess.run(
                    [
                        sys.executable,
                        ROOT / "scripts/deobfuscate.py",
                        "--batch",
                        "--no-stream",
                        "*.c",
                    ],
                    check=True,
                    env=env,
                )
                self.assertEqual(Path("sample.clean.c").read_text(), "synthetic output")
                env.pop("LLM_MODEL")
                self.assertIn("Selected model 'test'", cli("doctor"))
                self.assertIn("Passed author", cli("doctor", "--smoke"))
                # Start through the original script. Resume the saved run through
                # the package entrypoint and use both to inspect the same thread.
                fail_next.set()
                with self.assertRaises(subprocess.CalledProcessError) as failed:
                    cli("task", self.task["path"], self.task["goal"], legacy=True)
                self.assertFalse(fail_next.is_set())
                thread = failed.exception.output.split()[1]
                self.assertIn("awaiting_approval", cli("resume", thread))
                self.assertEqual(self.file.read_text(), self.task["original"])
                self.assertIn("+x = 2", cli("status", thread, legacy=True))
                self.assertIn("applied", cli("approve", thread))
                self.assertEqual(self.file.read_text(), "x = 2\n")

                # The reverse path must also work, including a newly moved file.
                target = Path("automation/graphs/example.py")
                target.parent.mkdir(parents=True)
                target.write_bytes(b"x = 1\n")
                git("add", target.as_posix())
                proposal = cli("task", target.as_posix(), self.task["goal"])
                self.assertIn("awaiting_approval", proposal)
                self.assertEqual(target.read_bytes(), b"x = 1\n")
                other = proposal.split()[1]
                self.assertNotEqual(thread, other)
                self.assertIn("+x = 2", cli("status", other))
                self.assertIn("applied", cli("approve", other, legacy=True))
                self.assertEqual(target.read_text(), "x = 2\n")
            finally:
                server.shutdown()

    def test_no_inference_by_default(self):
        ask = Mock()
        self.file.write_text("x = 2\n")
        result = build_doc_review(ask).invoke({"base": "HEAD", "use_model": False})
        ask.assert_not_called()
        self.assertEqual(result["affected"], {})
        data = Path("research/decomp/data/family-state-machine-coverage.json")
        data.parent.mkdir(parents=True)
        data.write_text("{}")
        changed = build_doc_review(ask).invoke({"base": "HEAD", "use_model": False})
        self.assertEqual(
            changed["affected"]["docs/generated-reference.md"], [data.as_posix()]
        )
        ask.assert_not_called()

    def test_scoped_review(self):
        path = Path("scripts/swarm/example.py")
        path.parent.mkdir()
        path.write_text("mode = 1\n")
        git("add", str(path))
        moved = Path("automation/graphs/example.py")
        moved.parent.mkdir(parents=True)
        moved.write_bytes(b"mode = 1\n")
        git("add", moved.as_posix())
        Path("scripts/swarm/private.py").write_text("local-only")
        ask = Mock(return_value='{"suggestions":["Update setup"]}')
        result = build_doc_review(ask).invoke({"base": "HEAD", "use_model": True})
        self.assertCountEqual(
            result["reviewed_files"], [path.as_posix(), moved.as_posix()]
        )
        self.assertIn(moved.as_posix(), result["affected"]["automation/README.md"])
        self.assertNotIn("local-only", str(ask.call_args))
        self.assertEqual(result["suggestions"], ["Update setup"])
        self.assertEqual(path.read_text(), "mode = 1\n")
