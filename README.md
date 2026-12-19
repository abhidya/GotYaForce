<div align="center">
  <img src="docs-site/public/favicon.svg" width="88" height="88" alt="GotYaForce logo">

  <h1>GotYaForce</h1>

  <p>
    An evidence-first browser recreation of <strong>Gotcha Force</strong>,
    built from the GameCube original one system at a time.
  </p>

  <p>
    <a href="https://abhidya.github.io/GotYaForce/game/">Play in browser</a>
    ·
    <a href="https://abhidya.github.io/GotYaForce/">Research Atlas</a>
    ·
    <a href="docs/matching-decompilation-spike.md">Port route: matching decompilation</a>
    ·
    <a href="docs/verification-status.md">Verification status</a>
    ·
    <a href="research/decomp/PORT-1TO1-STATUS.md">Subsystem tracker</a>
  </p>

  <p>
    <img src="https://img.shields.io/badge/status-work_in_progress-f59e0b" alt="Status: work in progress">
    <img src="https://img.shields.io/badge/TypeScript-5.9-3178c6?logo=typescript&logoColor=white" alt="TypeScript 5.9">
    <img src="https://img.shields.io/badge/three.js-r169-black?logo=threedotjs" alt="three.js r169">
    <img src="https://img.shields.io/badge/target-GG4E_%2F_NTSC--U-ff6fb1" alt="Target: GG4E / NTSC-U">
  </p>
</div>

Challenge mode runs from the menus through results. Some Borg actions remain
partial. The [completion checklist](docs/port-completion.md) tracks the evidence
needed for full parity.

## Start here

| Goal | Entry point |
| --- | --- |
| Run the browser game | [Quick start](#quick-start) |
| Make a change | [Setup and verification](CONTRIBUTING.md) · [Repository map](#repository-map) |
| Run local AI workflows | [LangGraph guide](automation/README.md) · [Draft PRs in Studio](automation/README.md#run-a-draft-pr-from-langsmith-studio) · [Agent instructions](AGENTS.md) |
| Check a change | [Lint rules and CI](docs/quality.md) · [Commands, recorded counts and workflow diagrams](docs/generated-reference.md) |
| Review cleanup tasks | [Consolidation plan](docs/repository-cleanup-plan.md) |
| Choose a research task | [Roadmap and acceptance checks](docs/port-completion.md) |

## Two tracks, and why the distinction matters

| Track | Runtime and evidence |
| --- | --- |
| Browser game | The deployed TypeScript and three.js app includes the verified WASM damage core. See the [subsystem tracker](research/decomp/PORT-1TO1-STATUS.md). |
| Matching decompilation | Research compares compiled C functions with retail code. The [registry](src-match/matched.json) records matches. A match alone establishes neither integration nor gameplay parity. |

See the [audit index](docs/audits/README.md) for defects, provenance questions
and release blockers. The [Windows rig](docs/ops/retired-windows-rig.md)
is retired. Do not relaunch `finish-port --drive`.

---

## Track 1 — what is working

- Start-to-finish 1-player Challenge flow: force building, battles, results, Gotcha Box drops
- Browser model exports for **209 of the 219 Borg IDs on disc**; **185** have animation
  mappings; 208 have full metadata records
- Visual geometry and collision for **all 40 exported stage variants**
- ROM-derived damage, ammo, knockback, targeting, scoring, drop, and action-stream systems
- Real UI, music, voice, combat-audio, lighting, and effect assets where attribution is verified
- The **ROM wasm damage core is live in production** — the game's damage numbers come from
  recompiled ROM code, not from the TS reimplementation (see Track 2 below)
- Cross-origin isolation in dev and production, so shared-memory wasm builds can run
- A searchable research atlas over functions, data tables, Borgs, stages, mechanics, evidence

### Coverage snapshot

See the [generated coverage counts](docs/generated-reference.md#recorded-coverage)
and [family audit](research/decomp/family-state-machine-coverage.md). Some commands
below regenerate tracked reports.

| Area | Current state | Regenerate with |
| --- | --- | --- |
| Family action state machines | [Slot classifications and structural errors](research/decomp/family-state-machine-coverage.md) | `pnpm audit:family-state-machines` |
| TUNED constant debt | [Marker counts by file](research/tuned-burndown.md) | `node scripts/report-tuned-constants.mjs` |
| Borg model/animation coverage | 209 static exports, 185 animated, of 219 disc IDs | `node scripts/inventory-borg-assets.mjs` † |
| Stages | 40 / 40 visual and collision exports | `pnpm manifest:stages` † |
| Challenge mode | Playable end to end | `pnpm selfcheck:1p`, `pnpm smoke:browser` |

† These read a user-supplied disc dump under `user-data/`, which is gitignored and absent
from a clean clone. Their committed outputs cannot be refreshed without one.

These describe evidence coverage, not one overall completion percentage. A `TUNED` marker is
a value still waiting on ROM or trace evidence; `DERIVED` means the evidence is cited.

### August 2026 fixes

- **Animation freeze** — finished one-shot clips accumulated in the mixer blend and stalled
  actors mid-battle. The smoke run now asserts battle actors are actually playing clips.
- **Open-window hit sentinel** — a sentinel comparison discarded live hit windows;
  **2,190 hit records restored**.
- **Cross-origin isolation** — COOP/COEP in dev and preview via Vite headers, in production
  via the vendored `coi-serviceworker.js`, with a smoke phase asserting
  `crossOriginIsolated === true` in both serving modes.

---

## Track 2 — matching decompilation (the port route)

The project selected matching decompilation on 2026-09-04 after evaluating
[static recompilation](docs/static-recompilation-spike.md) and
[matching decompilation](docs/matching-decompilation-spike.md). The
[matching loop](docs/matching-loop.md) compares candidate functions with
the original executable. Model assistance is optional.

Use the [completion checklist](docs/port-completion.md) for measured coverage,
remaining work and verification commands. The [registry](src-match/matched.json)
records individual results. See the [corpus history](src-match/README.md),
[compiler census](docs/matching-compiler-census.md) and
[toolchain notes](research/tools/matching-decomp/TOOLCHAIN.md) for earlier
measurements and their limits.

## Track 2, historical — the wasm-unit port pipeline

The shipped game still uses the WASM damage core. The [verification record](docs/verification-status.md)
explains the evidence behind that integration. The [retired rig archive](docs/ops/retired-windows-rig.md)
preserves the earlier pipeline, commands, results and known limitations.

---

## Quick start

### Requirements

- Node.js 20 or newer
- pnpm 9
- A modern browser with WebGL support

```bash
git clone https://github.com/abhidya/GotYaForce.git
cd GotYaForce
corepack enable
pnpm install --frozen-lockfile
pnpm dev
```

Open the local URL printed by Vite, normally `http://localhost:5173`. No disc image is
needed for the normal development loop.

### Controls

| Action | Keyboard | Standard gamepad |
| --- | --- | --- |
| Move | `WASD` or arrow keys | Left stick |
| Jump / A | `Space` or `J` | A |
| Attack / B | `K` or `B` | B |
| Special / X | `L` or `X` | X |
| Hyper / Y | `Y` or `H` | Y |
| Dash | `Shift` | Stick-snap movement |
| Next / previous target | `R` or `Tab` / `Q` | Right / left trigger |
| Ally lock | `Z` | Left shoulder |

### Useful query parameters

| Parameter | Effect |
| --- | --- |
| `?romwasm=threads` | Load the shared-memory relink of the ROM damage core instead of the default exported-memory build |
| `?romwasm=0` | Force the TypeScript damage port and skip the ROM core entirely (debugging) |
| `?composed=<n>` | Boot the composed-module **dispatch pilot** for n frames. Synthetic adapters, unverified units, no behavioural claim — the page says so on screen while it runs |
| `?debugOverlay=1` | Show the sim-state overlay (also toggled with `` ` ``). Its first line names which damage core is producing the numbers |

Which damage core is live is always observable, never silent: `<html data-gf-rom-damage>` is
`rom-live`, `ts-port-forced` or `ts-port-degraded`, `window.__romDamageStatus` carries the
reason, `window.__romDamage` exists only while the ROM core is installed, and anything other
than `rom-live` raises an on-screen banner (a genuine failure also logs `console.error`,
which fails the production smoke).

---

## How the port is built

A ROM-derived claim needs supporting evidence from the executable, decoded tables,
assets, decompiled code or controlled Dolphin traces. Research results and
browser changes follow separate paths.

```text
Original evidence
  ├── Browser implementation → runtime checks → playable browser game
  └── Matching research → compiler comparison → match registry
```

The actor runtime mirrors the original cue dispatch, action tables, phase handlers, stream
VM, and physics integration. Families land independently; Borgs without a completed family
port continue through the generic combat path instead of being falsely labeled exact. See the
[`ROM porting guide`](packages/combat/src/rom/PORTING.md) for the implementation model.

---

## Repository map

| Path | Purpose |
| --- | --- |
| [`apps/game`](apps/game) | Vite + TypeScript + three.js browser game (the deployed app) |
| [`packages/combat`](packages/combat) | Battle simulation, ROM-faithful actor runtime, wasm damage-core loader |
| [`packages/missions`](packages/missions) | Challenge flow, scoring, stages, Gotcha Box logic |
| [`packages/assets`](packages/assets) | Borg and stage catalogs, generated asset metadata |
| [`packages/render`](packages/render) | three.js loading and rendering helpers |
| [`packages/physics`](packages/physics) | ROM-derived movement integration and collision |
| [`packages/formats`](packages/formats) | Disc/archive format parsers (AFS, PZZ, TPL, HSD anim, hit bins) |
| [`packages/rom-runtime`](packages/rom-runtime) | Composed-module execution runtime. Wired into the app behind `?composed=` only, as a **dispatch pilot with synthetic adapters and no behavioural claim** (`docs/composed-pilot.md`); it does not serve gameplay |
| [`packages/audio`](packages/audio) · [`packages/ai`](packages/ai) · [`packages/core`](packages/core) | Supporting runtime libraries |
| [`packages/save`](packages/save) | **Empty on purpose** — no save layer exists here. Persistence lives in `apps/game/src/sim/getStorage.ts` and `SelectForce.ts`; see the package's own header and `docs/audits/game-app-defect-ledger.md` §3.6 |
| [`packages/test-fixtures`](packages/test-fixtures) | Shared synthetic fixtures for tests |
| [`docs`](docs) | Port design contract, composition ladder, threads relink runbook |
| [`docs-site`](docs-site) | VitePress research atlas (deployed to Pages root) |
| [`automation`](automation/README.md) | LangGraph workflows, model clients, quality checks and tests. Python dependencies use the root [project](pyproject.toml) and [lockfile](uv.lock). |
| [`scripts`](scripts) | Extraction, conversion, generation, audit, self-check, and smoke tools |
| [`research/decomp`](research/decomp) | Ghidra corpus, evidence indexes, oracle harness, port units |
| [`research/tools/dolphin-trace`](research/tools/dolphin-trace) | Per-call oracle capture from the real game |
| [`research/format-specs`](research/format-specs) | File-format specifications and provenance |
| `research/tools/OGhidra` | Historical analysis sessions. The full OGhidra tool is external. |

---

## Useful commands

```bash
# Game
pnpm dev                     # dev server (COOP/COEP headers included)
pnpm build                   # build all workspace packages
pnpm --filter game build     # production build with the /GotYaForce/game/ base
pnpm typecheck

# Workflow tests and inventory (requires uv, no model needed)
pnpm test:swarm
pnpm swarm audit
pnpm swarm links

# Check a running local model server with a synthetic task
pnpm swarm doctor --smoke

# Contributor checks
pnpm verify:contributor      # repo policy + typecheck + browser gate + combat lifecycle
                             # + importer test + production game build
pnpm test:oracle             # deterministic oracle-harness evidence
pnpm verify:docs             # atlas build; VitePress fails on broken internal links

# Regression self-checks
pnpm selfcheck:game-session
pnpm selfcheck:1p
pnpm selfcheck:challenge-stages
pnpm selfcheck:rom
pnpm selfcheck:hud
pnpm audit:family-state-machines

# Headless browser smoke gates
pnpm smoke:browser                                              # playable route, animation liveness, COI
GF_SMOKE_ROM_HIT=1 pnpm smoke:browser                           # + assert the ROM wasm damage core is live
GF_SMOKE_ROMWASM=threads GF_SMOKE_ROM_HIT=1 pnpm smoke:browser  # + the shared-memory relink under COI
pnpm smoke:rom-runtime                                          # @gf/rom-runtime self-test phase

# Research atlas
pnpm atlas:dev
pnpm atlas:build
GF_ATLAS_SKIP_MODELS=1 pnpm atlas:build   # text/data only, skips the heavy model copy

# Regenerate derived reports
node scripts/report-tuned-constants.mjs   # research/tuned-burndown.md
node scripts/reorg-decomp.mjs             # research/decomp/organized/ (gitignored)
node scripts/build-decomp-evidence-index.mjs
```

The family audit defaults to structural validation. It is expected to report partial slots
until the port is complete; strict completeness is a finish-line gate.

---

## Disc data and generated assets

The repository targets the US release (`GG4E`, NTSC-U). A disc image is never required for
the normal browser-development loop and **must not be committed**. Extraction and
regeneration workflows expect a legally obtained, user-supplied dump under `user-data/`,
which is gitignored — as are `research/decomp/organized/`, all `dist/` output, savestates,
and local model transcripts.

The HSD asset pipeline runs offline:

```text
GameCube archives → HSDRaw / HSDRawViewer → Collada or GLB + PNG textures → browser assets
```

The `_mdl.arc` model container is **HSD DAT** (HAL Sysdolphin) — solved 2026-06-30, spec and
validation evidence in
[`research/format-specs/arc-hsd-format.md`](research/format-specs/arc-hsd-format.md). There is
intentionally **no runtime TypeScript parser** for it: conversion happens at build time, and
[`packages/formats/src/mdl-arc.ts`](packages/formats/src/mdl-arc.ts) is a documented stub
explaining why. (Older research notes, including
[`research/PHASE0_RESEARCH.md`](research/PHASE0_RESEARCH.md), still describe the model format
as the project's unsolved blocker; that snapshot predates the solution and carries a
correction banner.)

---

## Deployment

The [Pages workflow](.github/workflows/deploy-pages.yml) publishes the
[research atlas](https://abhidya.github.io/GotYaForce/) and the
[browser game](https://abhidya.github.io/GotYaForce/game/) together on
qualifying pushes to `main` or manual dispatch. See the
[deployment guide](docs/ops/deployment.md) for trigger paths, URL bases,
cross-origin isolation and verification.

`apps/game/server.mjs` is a standalone WebSocket room-server prototype. Nothing in the client
connects to it; treat online multiplayer as unimplemented.

---

## Contributing

Follow the [contributor guide](CONTRIBUTING.md) for setup, checks and evidence
standards. The [atlas contributor guide](docs-site/contributing/index.md) covers asset
handling and clean-checkout troubleshooting.

---

## Legal

Gotcha Force, its characters, names, and original assets are property of their respective
rightsholders. This is an unofficial preservation and reverse-engineering project and is not
affiliated with or endorsed by Capcom or Nintendo. No disc image, encryption keys, or
proprietary SDK is distributed by this project.
