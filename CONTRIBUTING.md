# Contributing to GotYaForce

GotYaForce accepts small, evidence-backed improvements to the browser game,
research corpus, tooling, and atlas. A contribution should be reproducible from
a clean checkout and should distinguish demonstrated behavior from inference.

> **Licensing note:** this repository does not currently include a root license
> file. Do not assume permission to redistribute its contents. Contact the
> maintainer before reusing code or submitting substantial work.

## Clean setup

Requirements: Node.js 20 or newer, Corepack, pnpm 9, Git, and a browser with
WebGL support.

```bash
git clone https://github.com/abhidya/GotYaForce.git
cd GotYaForce
corepack enable
pnpm install --frozen-lockfile
pnpm verify:contributor
```

The last command checks repository policy, type-checks the workspace, runs
regression tests and builds the production game. Run `pnpm dev` for the game or
`pnpm atlas:dev` for the research atlas.

## Choose a task

- For gameplay or research, follow the [completion checklist](docs/port-completion.md).
  Pick one entry from the [coverage audit](research/decomp/family-state-machine-coverage.md).
  Document its evidence, test the affected transitions and flag unresolved behavior.
- For maintenance, follow the [cleanup plan](docs/repository-cleanup-plan.md).
  With uv installed, `pnpm swarm audit` runs a read-only inventory and fast checks.
- For AI-assisted editing, use the [LangGraph guide](automation/README.md).
  The audit and `pnpm test:swarm` run without a GPU or model. Editing uses a
  running model server. Test it with `pnpm swarm doctor --smoke` before
  sharing project files. Review each proposed diff before approval.

## Working on automation

Run `pnpm swarm audit` or `uv run --locked python -m automation audit` from the
repository root. The [Python project](pyproject.toml) and [lockfile](uv.lock)
cover the workflows and quality tooling. Keep implementation changes in
[`automation/`](automation/README.md). The entry points under `scripts/swarm/`
and `scripts/quality/` let existing jobs keep using their old commands.

## Before a pull request

Install [uv](https://docs.astral.sh/uv/getting-started/installation/) for the quality checks.
Follow the [lint and documentation guide](docs/quality.md). Run `pnpm docs:generate`
if the [generated reference](docs/generated-reference.md) is stale.

```bash
pnpm check
pnpm verify:contributor
pnpm verify:docs
git status --short
```

`verify:docs` regenerates atlas data and lets VitePress reject broken internal
links. It also refreshes tracked files in `docs-site/public/chunks/`. Check
`git diff -- docs-site/public/chunks` and review all generated changes.
Run `pnpm swarm links` for guide changes, `pnpm test:swarm` for workflow changes and `pnpm selfcheck:rom` for
combat changes. See [CI](.github/workflows/ci.yml) for the full checks.

Keep each commit focused. In the pull request, name the input evidence, the
command you ran, its result, and the product behavior it proves.

## Evidence and promotion terms

- **Compiled:** the candidate passes its compiler and import/link checks.
- **Oracle-verified:** an independent behavioral check matches the evidence.
- **Integrated:** verified code is selected by the production runtime.
- **Playable:** the browser acceptance route reaches and operates the intended
  game state; compilation alone never establishes this.

Current research uses [matching decompilation](docs/matching-loop.md).
Keep `MATCH` and `MATCH_UNVERIFIED` distinct. Never add either to historical
WASM verification counts. Keep unknown behavior labeled `PARTIAL`, `TUNED` or
`BLOCKED`.

The WASM driver is retired. Do not relaunch `finish-port --drive`. A
`compile_only` result proves compilation and linking alone. Report write,
callee-boundary, transcript, dispatch and GX evidence separately. See the
[verification standards](docs/verification-status.md), [archived pipeline
record](docs/ops/retired-windows-rig.md) and [atlas porting guide](docs-site/contributing/porting.md)
for tier definitions and limitations.

## Legal and repository boundaries

Never commit disc images, extracted proprietary binaries, encryption keys,
proprietary SDK files, secrets, local model transcripts, runtime telemetry, or
machine-specific state. Use only lawfully obtained personal inputs under
ignored `user-data/`; publish reproducible hashes, manifests, and derived
evidence where appropriate.

The [atlas contributor guide](docs-site/contributing/) covers verification,
port artifacts, assets, and clean-checkout troubleshooting in more detail.
