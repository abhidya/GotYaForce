# Publishing GotYaForce

## What is actually deployed

The [GitHub Pages workflow](../../.github/workflows/deploy-pages.yml) publishes
both applications together.

| URL | Content | Source |
| --- | --- | --- |
| [Research atlas](https://abhidya.github.io/GotYaForce/) | VitePress site | `docs-site/` |
| [Browser game](https://abhidya.github.io/GotYaForce/game/) | Playable build | `apps/game/` |

You can start the workflow manually. It also runs on pushes to `main` that
change at least one of the following paths.

- `docs-site/**`, `research/**`, `apps/game/**`, `packages/**` or `scripts/**`
- `package.json`, `pnpm-lock.yaml`, `pnpm-workspace.yaml` or `tsconfig*.json`
- `.github/workflows/deploy-pages.yml`

The workflow installs locked dependencies, curates the atlas data and runs
`pnpm build` inside `docs-site` with `GH_PAGES_BASE=/GotYaForce/`. It then runs
`pnpm --filter game build` from the root, stages the site with the game under
`game/`, and publishes one Pages artifact. Build output stays out of Git.

## The two constraints that shape the build

### 1. Subpath base

The game is served from `/GotYaForce/game/`.
`apps/game/vite.config.ts` sets `base: "/GotYaForce/game/"` for `command === "build"` and
keeps `/` for dev. Any runtime `fetch()` or dynamically constructed asset URL must go
through the app's `publicUrl` helper. Absolute paths resolve to the domain root.

For the atlas, `docs-site/.vitepress/config.ts` reads
`GH_PAGES_BASE` (default `/GotYaForce/`).

### 2. Cross-origin isolation

The threaded WebAssembly build requires a cross-origin isolated document.
The game uses `Cross-Origin-Opener-Policy: same-origin` and
`Cross-Origin-Embedder-Policy: require-corp`.

- In development and preview, Vite sets both headers in
  [the game configuration](../../apps/game/vite.config.ts).
- On GitHub Pages, the app registers the
  [isolation service worker](../../apps/game/public/coi-serviceworker.js)
  in `index.html`. The worker serves the document with the headers and
  reloads the page once.

The [browser smoke test](../../scripts/smoke-browser-game.mjs) checks
`window.crossOriginIsolated === true`.

## Verifying a deploy before pushing

```bash
pnpm --filter game build          # production build with the Pages base
pnpm --filter game preview        # keep running and use another terminal below
pnpm smoke:browser                # headless playable-route gate
pnpm verify:docs                  # build the atlas and check its internal links
```

The browser smoke test uses headless Chrome. For extra coverage, run these checks.

```bash
GF_SMOKE_ROM_HIT=1 pnpm smoke:browser                        # assert the ROM wasm damage core is live
GF_SMOKE_ROMWASM=threads GF_SMOKE_ROM_HIT=1 pnpm smoke:browser  # the shared-memory relink under COI
```

## Asset size

Measure the built artifact before changing the model library. The game loads
Borg models on demand. Check asset URLs and manifests before moving any files.

## Multiplayer prototype

`apps/game/server.mjs` is a standalone room server. Run it locally with
`pnpm --filter game dev:server` on the default port 5174. The production client
does not connect to this prototype.

## Deployment history

The June 2026 plan proposed hosting the game on Vercel with a separate
WebSocket service. GitHub Pages ultimately hosted the game alongside the
atlas. The WebSocket service was never deployed.
