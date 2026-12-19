# Local LangGraph workflows

Run from the repository root with Git, Node 22, pnpm 9 and [uv](https://docs.astral.sh/uv/getting-started/installation/).
The first command installs the locked Python dependencies into an ignored
environment with Python 3.12–3.14. You can skip the game build and Node
dependency installation for these commands.

## Package map

Run `pnpm swarm` commands from the repository root. The equivalent Python
invocation is `uv run --locked python -m automation` followed by the same
arguments. Both use the [root project](../pyproject.toml) and [lockfile](../uv.lock).

| Area | Responsibility |
| --- | --- |
| [CLI](cli.py) | Command parsing, thread IDs, locks, recovery and approval |
| [Graphs](graphs/) | Inventory, maintenance, document review and batch processing |
| [Model provider](providers/local.py) | Discovery and chat for the maintenance and review graphs |
| [Quality tools](quality/) | Lint, repository policy, guide links and generated references |
| [Tests](tests/) | Workflow, command and compatibility checks |

The original `scripts/swarm/run.py` and `scripts/quality/` commands delegate to
this package. Existing SQLite threads stay under the same Git directory. If a
pending proposal targets a moved file, review it again at its new path.
Product and research tools keep their original entry points under `scripts/`.

## First run without a model

```sh
pnpm swarm links
pnpm swarm audit
pnpm test:swarm
```

The link check follows local Markdown links from the maintained guides,
including the README, and checks relative HTML links and images.
The audit inventories HEAD and runs fast checks. The test suite exercises
the graphs with a temporary repository and a simulated model server. CI runs
the tests and link check. No GPU or credentials are needed for any of these.

## Connect a GPU machine

LangGraph coordinates the work. The model server manages the GPU and its
memory. Choose an instruction-following chat model that can return JSON.
Confirm GPU use in the server's own activity monitor. A successful chat
response alone cannot tell you which device served it.

1. In [LM Studio](https://lmstudio.ai/docs/developer/core/server), load a local
   chat model and select **Developer → Start server**. The default workflow
   URL is `http://127.0.0.1:1234/v1`. For a different setup, see below.
2. Run the two checks. The first lists or selects an ID. The second sends
   only a synthetic Python example through the real author and reviewer,
   validates the patch and automatically rejects the edit. It can make up to
   six generation calls. No project files are sent.
3. Once the smoke test passes, try a small [maintenance task](#run-one-maintenance-task).

```sh
pnpm swarm doctor
pnpm swarm doctor --smoke
```

### Other setups

| Setup | What to do |
| --- | --- |
| [Ollama](https://docs.ollama.com/api/openai-compatibility) | Start the service with a locally installed chat model. Set `LLM_API_BASE` to `http://127.0.0.1:11434/v1`. |
| Remote GPU | Run the checkout on the GPU host or forward the server over SSH. For port 1234, keep `ssh -N -L 127.0.0.1:1234:127.0.0.1:1234 user@gpu-host` open in another terminal. Only use servers trusted to process the selected file. |
| Multiple IDs | Set `LLM_MODEL` to an exact chat ID reported by the doctor. With one ID the maintenance client selects it automatically. |
| Server requires login | Set `LLM_API_KEY` in the calling shell. Keep it out of files and Git. |
| No model listing endpoint | Set `LLM_MODEL` explicitly and use `doctor --smoke` directly. This bypasses the listing request. |
| Chat works but smoke fails | Check for valid JSON replies, timeouts, or model-specific chat templates. Try a smaller file if a later task exceeds the model's context window. |

Optional overrides in the same shell, shown for Ollama with multiple models.
Replace the example ID with your own.

```sh
export LLM_API_BASE=http://127.0.0.1:11434/v1
export LLM_MODEL='your-chat-model-id'
```

```powershell
$env:LLM_API_BASE = 'http://127.0.0.1:11434/v1'
$env:LLM_MODEL = 'your-chat-model-id'
```

## Run a draft PR from LangSmith Studio

Use this when you want the model to propose an edit and ask you before
publishing it. The [official Agent Server](https://docs.langchain.com/oss/python/langgraph/local-server)
runs on your machine. [Studio](https://docs.langchain.com/langsmith/quick-start-studio)
is a LangSmith web interface that connects to that local server. It requires
browser access to LangSmith. No shared application server, PostgreSQL or Redis
is needed for this development mode.

1. Use a trusted checkout of `abhidya/GotYaForce` with HEAD at the latest
   `origin/main`. Configure your Git identity, push access and GitHub CLI
   authentication. Keep the target file clean. Use the same file types and
   size limits as [local maintenance](#run-one-maintenance-task).
2. Connect your model as above. From the repository root, run the following.

   ```sh
   gh auth status
   pnpm swarm doctor --smoke
   pnpm studio
   ```

3. Open the Studio URL printed by the CLI. Select the `contribution` graph
   and start a new thread. Provide a path and a goal, for example:

   ```json
   {
     "path": "CONTRIBUTING.md",
     "goal": "Ask contributors to report skipped checks in the PR checklist."
   }
   ```

4. Follow the proposal, validation and model review in the graph. The model
   gets up to three attempts. The [approval interrupt](graphs/contribution.py)
   shows the base revision, diff and check results. Validation checks patch
   application, whitespace and Python or MJS syntax. It does not run proposed
   code or the contributor suite.
5. To decline, resume with `"reject"`. To publish, review the exact change
   and resume with the JSON string shown in `confirm`, including the
   `draft` prefix, space and identifier. A different answer cannot authorize a push.
   Never edit thread state to bypass review.
6. On approval, the [publisher](pull_request.py) builds the commit from the
   reviewed base in a temporary clone. It pushes a `codex/maintenance-…`
   branch and opens a draft PR against `main`. The result includes the
   `pull_request` URL. Check GitHub CI and request review there. The workflow
   never merges. A retry can reuse the same branch or open draft if it still
   matches the reviewed commit. If the base or target changed, start a new run.

The [server configuration](../langgraph.json) disables hosted tracing.
Keep credentials out of prompts and do not enable external tracing for private
inputs. Treat the local API as trusted access to your GitHub account. Keep it on
loopback, do not tunnel the API and stop it with Ctrl+C when done. Use a
separate SSH tunnel for a remote model if necessary. The development runtime
stores local thread data including file contents in ignored `.langgraph_api/`.
After a normal restart, reopen the thread in Studio. These threads are
separate from the CLI's SQLite checkpoints. This process must stay running
to execute work. It does not watch issues or schedule new runs.

## Audit the repository

```sh
pnpm swarm audit
```

[The audit graph](graphs/audit.py) runs two branches in parallel. One reads the HEAD
tree and lists directory sizes, root archives and saves, and identical blobs
of at least 1 MiB. The other checks staged and unstaged whitespace plus repository
policy, network and family-audit tests in the working tree. A failed check
returns a nonzero exit code. Duplicate paths are review candidates. They may
have distinct consumers. The inventory excludes uncommitted changes.

Use `pnpm --silent swarm audit` for JSON output. The [cleanup plan](../docs/repository-cleanup-plan.md)
describes how to verify consumers before archiving anything.

## Run one maintenance task

The maintenance client accepts loopback API URLs only. Try one change and
review it before deciding whether to keep it.

```sh
pnpm swarm task CONTRIBUTING.md 'Add a short reminder in the pull request checklist to report skipped checks.'
```

Copy the printed thread ID. Review the exact proposed change before choosing
one of the two decisions.

```sh
pnpm swarm status THREAD_ID
pnpm swarm approve THREAD_ID
# Alternatively, discard the proposal
pnpm swarm reject THREAD_ID
```

[The task graph](graphs/maintenance.py) asks an author for one exact replacement.
A separate call to the same model reviews the diff while a deterministic
worker checks patch applicability, whitespace and Python or JavaScript syntax.
The graph feeds failures back to the author for up to three attempts total.
A reviewer cannot approve a write on the user's behalf.

See the [generated workflow diagrams](../docs/generated-reference.md#compiled-workflow-graphs)
for the current nodes and transitions. For documentation changes, use
[the documentation review workflow](../docs/quality.md#keep-guides-current).

- Choose one tracked LF-terminated UTF-8 file up to 48,000 bytes. Supported paths
  are `README.md`, `CONTRIBUTING.md`, Markdown under `docs/`, and Python or
  MJS under `scripts/` or `automation/`. Use simple paths without spaces or symlinks.
- The whole target, including local edits, is sent to the configured model.
  Keep secrets out of files and goals. Disable external tracing when handling
  private inputs. Checkpoints contain file contents and diffs under the worktree's
  Git directory in `swarm/THREAD_ID.sqlite`. They persist after completion.
- If execution stops on a connection error, restore the endpoint and use
  `pnpm swarm resume THREAD_ID`. Approval waits use `approve` or `reject`.
  Start a fresh task for a stale or blocked run. Each thread has a file lock.
- Approval applies an unstaged diff. Inspect it with `git diff` and run
  the relevant [contributor checks](../CONTRIBUTING.md). Syntax validation
  cannot establish correct behavior. This CLI command does not commit, push or deploy.

## Existing batch analysis

The `--batch` path in [the local analysis CLI](../scripts/deobfuscate.py) uses
[LangGraph Send](graphs/batch.py) for per-file jobs with one active request at a time.
Use a narrow glob over disposable inputs. This older client honors its own
`LLM_API_BASE`, including non-loopback endpoints. Check the destination first.

```sh
uv run --locked scripts/deobfuscate.py --batch '.tmp/samples/*.c'
```

The batch skips generated `.clean.c` inputs and writes sibling `.clean.c`
outputs directly. Repeated runs can overwrite prior outputs. Multiple inputs
cannot share a destination. Empty replies and file errors are reported and
cause a nonzero exit after other jobs finish. The existing client owns
connection retries. This graph has no durable resume or approval step.
Single-file mode is unchanged.

## Scope

This replaces the manual brief, implementation and review cycle for small
maintenance edits and the serial batch loop. The existing specialist matching
tools, external OGhidra installation and Windows supervisor are separate.
The retired WASM driver stays off. See [AGENTS.md](../AGENTS.md).
