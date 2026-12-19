# Repository consolidation plan

Use this plan for repository maintenance. For product priorities, see the
[completion checklist](port-completion.md).

## Current work

| Phase | Where to start | How to check |
| --- | --- | --- |
| Documentation | [Contributor setup](../CONTRIBUTING.md) and [agent guide](../AGENTS.md) | Use `pnpm swarm links` to check links to current priorities and the [historical runbook](ops/retired-windows-rig.md). Treat old prompts as records. |
| Automation | [LangGraph guide](../automation/README.md) | Run `pnpm swarm audit` and `pnpm test:swarm`. Both work without a GPU. Test a configured server separately with `pnpm swarm doctor --smoke`. |
| Lint and CI | [Quality guide](quality.md) | Run `pnpm check` and verify staged changes with `pnpm lint:staged`. |
| Documentation drift | [Generated reference](generated-reference.md) | Use `pnpm docs:check` and inspect affected guides with `pnpm swarm review-docs`. |
| History cleanup | [Batch 4](#batch-4) | Compare each recovered file with its Git blob before retiring the working copy. |

## Batch 5

The [automation package](../automation/README.md) groups the CLI in
[`cli.py`](../automation/cli.py), [graphs](../automation/graphs/),
[model providers](../automation/providers/), [quality tooling](../automation/quality/)
and [tests](../automation/tests/). The repository root holds
[`pyproject.toml`](../pyproject.toml) and [`uv.lock`](../uv.lock).
The game, packages, research and atlas keep their existing locations.

Compare `pnpm swarm audit` with `uv run --locked python -m automation audit` on
the same checkout. Verify the legacy launchers in `scripts/swarm/` and
`scripts/quality/` and run `pnpm check` before retiring any compatibility path.
The [deployment guide](ops/deployment.md) now lives with the other operational
guides. [DEPLOY-PLAN.md](../DEPLOY-PLAN.md) preserves the original entry point.

## Batch 4

Git commit `dc9ba238aadf45bc635c581f75b9f4cb80c5049d` is the recovery point.
This batch removes 78 paths totaling 411,820,813 uncompressed bytes (392.7 MiB)
from the checkout. Full clones retain the historical objects.

| Group | Removed | Evidence and retention |
| --- | ---: | --- |
| `research/analysis_sessions/` | 25 | Kept the eight sessions named in [inferred knowledge](../research/decomp/data/inferred-knowledge.json), the [local analysis input](../research/decomp/poc/eagle-jet-local-llm/run_poc.py) and the [cited first-pass session](../packages/combat/src/rom/PORTING.md). No other checked-in consumer was found. |
| `.superpowers/sdd/` | 44 | Completed review artifacts. [Audit decisions](audits/README.md), the [fleet handoff](../research/decomp/state-machine-fleet-plan-2026-07-12.md) and the [worker brief](#reusable-worker-brief) preserve ongoing work. |
| `research/tasks/swarm/2026-06-30/` | 9 | Completed inventory assignments. The [atlas roadmap](../docs-site/roadmap/index.md) identifies the retained reports and historical status. |

The atlas reads the separate `research/tools/OGhidra/analysis_sessions/` tree.
Keep the generated trials and historical prompts under `research/decomp/` because
the [navigation indexer](../scripts/build-decomp-navigation-indexes.mjs) scans
their contents. Database snapshots, oracle traces, assets, saves and archives
remain in place. The retired driver stays off.

### Recover a file

In a checkout with the historical commit available, list the removed paths and
inspect a file without replacing local edits. The diff includes any later
deletions in these directories, so confirm the path before restoring it.

```sh
git diff --no-renames --name-only --diff-filter=D dc9ba238 -- .superpowers/sdd research/tasks/swarm/2026-06-30 research/analysis_sessions
git show dc9ba238:.superpowers/sdd/fleet-progress.md
```

For a separate recovery directory, run the following from the repository root.
Replace the example path with one from the list. The two blob IDs should match.

```sh
file=.superpowers/sdd/fleet-progress.md
dest=$(mktemp -d)
git archive dc9ba238 -- "$file" | tar -x -C "$dest"
git rev-parse "dc9ba238:$file"
git hash-object "$dest/$file"
```

## Baseline

At `dc9ba238`, Git lists 20,525 files totaling 2,177,490,157 bytes. These are uncompressed bytes counted per tracked path. Identical files may share one Git object. Removing paths from the latest tree leaves historical objects intact. See the [earlier readiness audit](audits/public-repo-readiness.md) for the original findings.

| Area | Files | MiB | Decision |
| --- | ---: | ---: | --- |
| `apps/game/public/` | 15,867 | 950.8 | Preserve runtime assets and their URLs. Check a production build for missing files. |
| `research/analysis_sessions/` | 35 | 541.6 | Keep 10 inputs and recover the other 25 from Git. |
| `research/decomp/GotchaForce.rep.before_force_create/` | 17 | 167.5 | Retain. 76 Python files reference this snapshot name. |
| `research/decomp/poc/` | 66 | 56.8 | Compare backups file by file. Both copies of `db.4.gbf` share a blob. This does not prove the directories are interchangeable. |
| `.superpowers/sdd/` | 44 | 7.3 | Retired in Batch 4 after handoff. |
| `research/decomp/generated/` | 75 | 5.3 | Separate maintained inputs from run output. Preserve `finish-game-port/knowledge-registry.json`. |

Reproduce the baseline from the repository root. Substitute the candidate commit for the comparison.

```sh
git ls-tree -rl dc9ba238 | awk '$2 == "blob" {n++; bytes += $4} END {printf "%d files, %.0f bytes\\n", n, bytes}'
git ls-files -ci --exclude-standard
git grep -l 'rep.before_force_create' dc9ba238 -- '*.py' | wc -l
```

The second command inspects the working index and current ignore rules. It reported 63 tracked paths at baseline, including 14 curated oracle traces, four historical driver files, one lookup table and the 44 review records. Treat each as a review item. Never remove the entire list automatically.

## Further storage reviews

Assign one writer per path. Check literal paths, identifiers and directory scans.
Record the source commit, Git blob ID, size and consumers for each candidate.
Rehearse removal and restoration in a disposable checkout. Compare the curated
atlas data, session counts and published chunks. Preserve any file with unresolved
consumers. Keep transcripts out of the repository and review changes by path family.

## Reusable worker brief

Copy this outline into a local task record. Keep transcripts and machine-specific
state out of tracked documentation. Summarize durable decisions in the relevant guide.

```text
Goal and owner
Base revision, branch and working directory
Allowed paths and existing edits to preserve
Evidence and specific acceptance criteria
Checks to run, including an isolation or failure case
Results, skipped checks and unresolved questions
Reviewer decision and rollback step
```

**Pilot decision.** The historical runtime brief required two independent
instances to demonstrate isolation. Its report recorded that a concurrent branch
change interrupted the handoff after verification. Retain the isolation check
in future briefs. Before handing work to a reviewer, compare the current branch,
revision and changed paths with the brief. If they changed unexpectedly, stop
before staging and reconcile ownership. The original records are available at the recovery commit.

## Verification for consolidation batches

Use the [CI workflow](../.github/workflows/ci.yml) as the minimum check for changes affecting build or research inputs. Run the workflow package's own tests for changes to automation. For public asset changes, also load the built site and check browser requests for missing resources.

```sh
pnpm install --frozen-lockfile
pnpm check
pnpm verify:contributor
python3 -m unittest discover -s research/tools/matching-decomp -p 'test_*.py'
pnpm test:oracle
GF_ATLAS_SKIP_MODELS=1 pnpm verify:docs
git diff --exit-code -- docs-site/public/chunks
git status --short
```

A batch is complete when all its consumers have a verified source, its outputs are reproducible or recoverable, and the reviewer can account for every tracked change. Record any dependency that prevents verification and keep the original files until that check passes.
