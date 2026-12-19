# Generated repository reference

Run `pnpm docs:generate` after changing the inputs. CI compares this file with a fresh rendering.

## Recorded coverage

[Registry](../src-match/matched.json) records **750 functions** and **4804 instructions**.

[Family audit](../research/decomp/family-state-machine-coverage.md) classifies **325 action slots**.

| Classification | Slots |
| --- | ---: |
| delegated | 0 |
| inactive | 0 |
| missing | 0 |
| partial | 93 |
| ported | 232 |

These are recorded counts. See the [completion checklist](port-completion.md) for validation scope and limitations.

## Workspace packages

| Name | Manifest directory |
| --- | --- |
| `@gf/ai` | [`packages/ai`](../packages/ai/package.json) |
| `@gf/assets` | [`packages/assets`](../packages/assets/package.json) |
| `@gf/audio` | [`packages/audio`](../packages/audio/package.json) |
| `@gf/camera-math` | [`packages/camera-math`](../packages/camera-math/package.json) |
| `@gf/combat` | [`packages/combat`](../packages/combat/package.json) |
| `@gf/core` | [`packages/core`](../packages/core/package.json) |
| `@gf/formats` | [`packages/formats`](../packages/formats/package.json) |
| `@gf/missions` | [`packages/missions`](../packages/missions/package.json) |
| `@gf/physics` | [`packages/physics`](../packages/physics/package.json) |
| `@gf/render` | [`packages/render`](../packages/render/package.json) |
| `@gf/rom-runtime` | [`packages/rom-runtime`](../packages/rom-runtime/package.json) |
| `@gf/save` | [`packages/save`](../packages/save/package.json) |
| `@gf/test-fixtures` | [`packages/test-fixtures`](../packages/test-fixtures/package.json) |
| `game` | [`apps/game`](../apps/game/package.json) |
| `gotcha-force-atlas` | [`docs-site`](../docs-site/package.json) |
| `gotcha-force-web` | [`.`](.././package.json) |

## Workflow commands

See the [workflow guide](../automation/README.md) for setup and review steps.

```text
pnpm swarm approve THREAD
pnpm swarm audit
pnpm swarm doctor [--smoke]
pnpm swarm links
pnpm swarm reject THREAD
pnpm swarm resume THREAD
pnpm swarm review-docs [--base BASE] [--model]
pnpm swarm status THREAD
pnpm swarm task PATH GOAL
```

## Environment variables

Literal keys read by the automation and batch clients. Use the linked sources for defaults.

| Client | Keys |
| --- | --- |
| [automation/doctor.py](../automation/doctor.py) | `LLM_MODEL` |
| [automation/providers/local.py](../automation/providers/local.py) | `LLM_API_BASE`, `LLM_API_KEY`, `LLM_MODEL` |
| [automation/quality/lint.py](../automation/quality/lint.py) | `QUALITY_BASE` |
| [automation/quality/policy.py](../automation/quality/policy.py) | `QUALITY_BASE` |
| [scripts/deobfuscate.py](../scripts/deobfuscate.py) | `LLM_API_BASE`, `LLM_API_KEY`, `LLM_MAX_RETRIES`, `LLM_MAX_TOKENS`, `LLM_MODEL`, `LLM_TEMPERATURE`, `LLM_TIMEOUT` |

## Compiled workflow graphs

### audit

```mermaid
flowchart LR
  Start --> scan
  Start --> validate
  scan --> summarize
  summarize --> Finish
  validate --> summarize
```

### batch

```mermaid
flowchart LR
  Start --> process
  process --> Finish
```

### contribution

```mermaid
flowchart LR
  Start --> prepare
  approval -->|rejected| Finish
  approval -->|approved| open_draft
  open_draft --> Finish
  prepare --> propose
  propose -->|blocked| Finish
  propose -->|awaiting_approval| approval
```

### doc_review

```mermaid
flowchart LR
  Start --> identify
  advise --> Finish
  identify -->|False| Finish
  identify -->|True| advise
```

### maintenance

```mermaid
flowchart LR
  Start --> author
  apply_change --> Finish
  approval -->|rejected| Finish
  approval -->|approved| apply_change
  author --> review
  author --> validate
  decide -->|blocked| Finish
  decide -->|awaiting_approval| approval
  decide -->|retry| author
  review --> decide
  validate --> decide
```

## Root scripts

Use `pnpm run NAME` from the repository root. Some scripts write generated files.

| Name | Script |
| --- | --- |
| `atlas:build` | `pnpm atlas:curate && pnpm --filter gotcha-force-atlas build` |
| `atlas:curate` | `node docs-site/scripts/curate-data.mjs` |
| `atlas:dev` | `pnpm atlas:curate && pnpm --filter gotcha-force-atlas dev` |
| `atlas:preview` | `pnpm --filter gotcha-force-atlas preview` |
| `audit:family-state-machines` | `node scripts/audit-family-state-machines.mjs` |
| `audit:move-unblockers` | `node scripts/audit-move-unblockers.mjs` |
| `audit:move-wiring` | `node scripts/audit-move-wiring.mjs` |
| `audit:stage-readability` | `node scripts/audit-stage-readability.mjs` |
| `build` | `pnpm -r run build` |
| `check` | `pnpm lint && pnpm typecheck && pnpm typecheck:swarm && pnpm docs:check && pnpm test:quality && pnpm test:swarm` |
| `clean` | `pnpm -r exec rimraf dist tsconfig.tsbuildinfo` |
| `convert` | `node scripts/asset-convert.mjs` |
| `convert:glb` | `node scripts/convert-runtime-models-to-glb.mjs` |
| `dev` | `pnpm --filter game dev` |
| `docs:check` | `node automation/quality/docs.mjs --check && pnpm swarm links` |
| `docs:generate` | `node automation/quality/docs.mjs --write` |
| `export:borg-anim` | `node scripts/export-borg-animation-hsd.mjs` |
| `extract` | `node scripts/extract-user-disc.mjs` |
| `format` | `node automation/quality/biome.mjs --format && uv run --locked --group quality python -m automation.quality.lint --format` |
| `gen:command-move-tables` | `node scripts/gen-command-move-tables.mjs` |
| `import:oghidra-port` | `node scripts/import-oghidra-port-artifact.mjs` |
| `index:decomp` | `node scripts/build-decomp-evidence-index.mjs` |
| `inventory:archive-load` | `node scripts/inventory-archive-load-xrefs.mjs` |
| `inventory:challenge-flow` | `node scripts/inventory-challenge-flow-evidence.mjs` |
| `inventory:challenge-memory` | `python scripts/inventory-challenge-memory-evidence.py` |
| `lint` | `node automation/quality/biome.mjs && uv run --locked --group quality python -m automation.quality.lint && pnpm lint:policy` |
| `lint:fix` | `node automation/quality/biome.mjs --fix && uv run --locked --group quality python -m automation.quality.lint --fix` |
| `lint:policy` | `uv run --locked --group quality python -m automation.quality.policy` |
| `lint:staged` | `node automation/quality/biome.mjs --staged && uv run --locked --group quality python -m automation.quality.lint --staged && pnpm lint:policy --staged` |
| `manifest` | `node scripts/build-manifest.mjs` |
| `manifest:model-library` | `node scripts/build-model-library-manifest.mjs` |
| `manifest:stage-catalog` | `node scripts/build-stage-catalog-module.mjs` |
| `manifest:stage-render-state` | `node scripts/export-stage-render-state.mjs --all` |
| `manifest:stages` | `node scripts/build-stage-manifests.mjs && node scripts/build-stage-catalog-module.mjs` |
| `manifest:ui-scenes` | `node scripts/generate-ui-scene-layouts.mjs` |
| `port:finish:poc` | `node scripts/finish-game-port-poc.mjs` |
| `port:finish:poc:fresh` | `node scripts/finish-game-port-poc.mjs --refresh-artifact` |
| `port:finish:poc:resume` | `node scripts/finish-game-port-poc.mjs --resume-qwen-checkpoint` |
| `runtime:assets` | `pnpm convert:glb && pnpm manifest:model-library && pnpm manifest:stages && pnpm manifest:stage-render-state && pnpm manifest:ui-scenes` |
| `selfcheck:1p` | `node scripts/selfcheck-1p-challenge.mjs` |
| `selfcheck:arrow-projectiles` | `node scripts/run-battle-scene-arrow-selfcheck.mjs` |
| `selfcheck:battle-input-focus` | `node --test scripts/battle-input-focus.test.mjs scripts/touch-input-focus.test.mjs` |
| `selfcheck:battle-pause-edge` | `node --test scripts/battle-pause-input-edge.test.mjs scripts/battle-pause-presentation.test.mjs scripts/authored-swing-audio-lifetime.test.mjs` |
| `selfcheck:battle-scene-morph` | `tsc -p apps/game/tsconfig.json --noEmit && node scripts/run-battle-scene-morph-selfcheck.mjs` |
| `selfcheck:beam-projectiles` | `node scripts/run-battle-scene-beam-selfcheck.mjs` |
| `selfcheck:browser-cdp` | `node --test scripts/cdp-client.test.mjs scripts/network-gate.test.mjs` |
| `selfcheck:browser-poc-gate` | `node --test scripts/finish-game-port-browser-gate.test.mjs` |
| `selfcheck:camera` | `node scripts/run-source-camera-tests.mjs` |
| `selfcheck:challenge-flow` | `node scripts/run-challenge-flow-tests.mjs` |
| `selfcheck:challenge-stages` | `node scripts/selfcheck-challenge-stages.mjs` |
| `selfcheck:double-clone-mirror` | `node scripts/run-double-clone-mirror-selfcheck.mjs` |
| `selfcheck:first-stage-wall` | `node scripts/selfcheck-first-stage-wall.mjs` |
| `selfcheck:force-builder` | `node scripts/selfcheck-force-builder.mjs` |
| `selfcheck:force-model-lookup` | `node scripts/selfcheck-force-model-lookup.mjs` |
| `selfcheck:game-session` | `node scripts/selfcheck-game-session.mjs && node scripts/selfcheck-challenge-presets.mjs && node --test scripts/affordable-force-prefix.test.mjs && node scripts/run-challenge-real-win.mjs` |
| `selfcheck:gatling-projectiles` | `node scripts/run-battle-scene-gatling-selfcheck.mjs` |
| `selfcheck:gblack-charge` | `node scripts/run-battle-scene-gblack-charge-selfcheck.mjs` |
| `selfcheck:gblack-wave` | `node scripts/run-battle-scene-gblack-wave-selfcheck.mjs` |
| `selfcheck:get-settlement` | `pnpm --filter @gf/missions build && node packages/missions/dist/gotchaBoxSettlement.selfcheck.js && node scripts/selfcheck-get-storage.mjs` |
| `selfcheck:gred-ranged` | `node scripts/run-battle-scene-gred-ranged-selfcheck.mjs` |
| `selfcheck:hud` | `node scripts/selfcheck-hud.mjs` |
| `selfcheck:menu-flow` | `node scripts/selfcheck-menu-flow.mjs && node --test scripts/menu-key-repeat.test.mjs scripts/controller-pause-race.test.mjs scripts/bgm-transition-race.test.mjs scripts/animation-cache-recovery.test.mjs && node scripts/run-battle-scene-morph-selfcheck.mjs` |
| `selfcheck:ninja-projectiles` | `node scripts/run-battle-scene-ninja-selfcheck.mjs` |
| `selfcheck:powered-launch-flashes` | `node scripts/run-battle-scene-powered-flash-selfcheck.mjs` |
| `selfcheck:readability-flagged-stages` | `node scripts/selfcheck-readability-flagged-stages.mjs` |
| `selfcheck:revolver-launch-flashes` | `node scripts/run-battle-scene-revolver-flash-selfcheck.mjs` |
| `selfcheck:rom` | `node scripts/run-rom-tests.mjs` |
| `selfcheck:source-animation` | `node scripts/run-battle-scene-source-animation-selfcheck.mjs && node scripts/run-ninja-source-blend-assets-selfcheck.mjs && node scripts/run-ninja-presentation-assets-selfcheck.mjs && node scripts/run-source-reciprocal-estimate-selfcheck.mjs && node scripts/check-ninja-idle-source-witness.mjs && node scripts/check-ninja-source-joint-topology.mjs && node scripts/check-ninja-special-source-witness.mjs && node scripts/check-ninja-dash-source-witness.mjs` |
| `selfcheck:source-terrain-grid` | `node scripts/run-source-terrain-grid-tests.mjs` |
| `selfcheck:switching-field` | `node scripts/run-battle-scene-switching-selfcheck.mjs` |
| `selfcheck:teleport` | `node scripts/run-battle-scene-teleport-selfcheck.mjs` |
| `selfcheck:time-bomber-projectiles` | `node scripts/run-battle-scene-time-bomber-selfcheck.mjs` |
| `selfcheck:title-frontend` | `node scripts/selfcheck-title-frontend.mjs && node --test scripts/title-load-failure.test.mjs scripts/startup-failure.test.mjs` |
| `selfcheck:xammo` | `node scripts/run-xammo-tests.mjs` |
| `smoke:browser` | `node scripts/smoke-browser-game.mjs` |
| `smoke:rom-runtime` | `node scripts/smoke-rom-runtime-phase.mjs` |
| `studio` | `uv run --locked --group studio --env-file automation/studio.env langgraph dev --host 127.0.0.1 --no-reload` |
| `swarm` | `uv run --locked python -m automation` |
| `sync:assets` | `node scripts/sync-exported-assets.mjs` |
| `test:camera-exports` | `node --test packages/camera-math/exports.test.mjs` |
| `test:collision-grid` | `node --test packages/physics/collision-grid.test.mjs` |
| `test:oghidra-port` | `node --test scripts/test-oghidra-port-import.mjs` |
| `test:oracle` | `node research/decomp/oracle-harness/tests/run-oracle-tests.mjs` |
| `test:quality` | `node --test automation/quality/biome.test.mjs automation/quality/docs.test.mjs && uv run --locked python -m unittest discover -s automation/quality` |
| `test:render-disposal` | `node --test packages/render/src/disposeObject3D.test.mjs` |
| `test:render-loop` | `node scripts/run-render-loop-tests.mjs` |
| `test:repo-policy` | `node --test scripts/repository-policy.test.mjs` |
| `test:swarm` | `uv run --locked python -m unittest discover -s automation/tests -v` |
| `typecheck` | `tsc -b tsconfig.json apps/game/tsconfig.json` |
| `typecheck:swarm` | `uv run --locked pyright --project pyproject.toml` |
| `verify:contributor` | `pnpm test:repo-policy && pnpm typecheck && pnpm test:camera-exports && pnpm test:collision-grid && pnpm selfcheck:first-stage-wall && pnpm selfcheck:force-model-lookup && pnpm selfcheck:source-terrain-grid && pnpm selfcheck:browser-poc-gate && pnpm selfcheck:hud && pnpm selfcheck:menu-flow && pnpm selfcheck:force-builder && pnpm selfcheck:game-session && pnpm selfcheck:battle-pause-edge && pnpm selfcheck:battle-input-focus && pnpm selfcheck:title-frontend && pnpm selfcheck:camera && pnpm selfcheck:challenge-flow && pnpm test:render-disposal && pnpm selfcheck:powered-launch-flashes && pnpm selfcheck:gatling-projectiles && pnpm selfcheck:time-bomber-projectiles && pnpm selfcheck:gblack-wave && pnpm selfcheck:gblack-charge && pnpm selfcheck:gred-ranged && pnpm selfcheck:ninja-projectiles && pnpm selfcheck:double-clone-mirror && pnpm selfcheck:teleport && pnpm selfcheck:switching-field && pnpm selfcheck:source-animation && pnpm selfcheck:revolver-launch-flashes && pnpm selfcheck:beam-projectiles && pnpm selfcheck:arrow-projectiles && pnpm selfcheck:rom && pnpm --filter @gf/combat test:lifecycle && pnpm test:oghidra-port && pnpm --filter game build` |
| `verify:docs` | `pnpm atlas:build` |
| `verify:oghidra-port` | `node scripts/verify-oghidra-eagle-jet-live.mjs` |
