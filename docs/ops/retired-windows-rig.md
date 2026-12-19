# Retired Windows rig and WASM pipeline

> [!WARNING]
> This archive preserves the former operator instructions and verification record.
> **Do not restart `finish-port --drive`.** The Windows paths, admin APIs and Git
> remotes below describe a separate installation. For current automation, follow
> the [LangGraph guide](../../automation/README.md). For project priorities,
> use the [completion checklist](../port-completion.md).

## Historical Windows rig runbook

> [!IMPORTANT]
> **Retired on the current route, 2026-09-04.** The owner chose matching decompilation as
> the port route (`docs/matching-decompilation-spike.md`, `docs/matching-loop.md`), which
> makes the wasm-unit driver this runbook operates (`finish-port --drive`) obsolete — do
> not relaunch it. This file is kept as history and as the correct procedure if the driver
> is ever revived; it is not the active operating instructions for new port work.

The rig used three components for unattended porting.

- **rig supervisor** — Windows scheduled task `rig supervisor` (`D:\rig\supervisor\`).
  Owns the machine: starts/stops the driver, loads/unloads the model, enforces
  the manual gate, reaps zombie generations, writes `D:\rig\state\supervisor-state.json`.
- **port driver** — `src/port_wasm_units.py` in `D:\GotYaForce\research\tools\OGhidra`.
  Ports one unit per run (compile → LLM compile-fix loop → link → oracle → commit+push).
- **Unsloth serving slot** — `127.0.0.1:8888`, one model resident
  (`unsloth/Qwen3.8-27B-GGUF:UD-Q4_K_XL`). Admin API under `/api/inference/*`.

Goals, in order: (1) a playable, buildable version of the game; (2) steady
progress, no time wasted on dead ends; (3) git pushes flowing (no pushes = RCA);
(4) dead ends detected and killed fast.

---

## Stopping the port — THE ONE CORRECT WAY

**Never `Stop-Process` / `taskkill` the driver, the supervisor, or Unsloth.**
A raw kill orphans bash/emcc children (the Job Object in
`D:\rig\supervisor\driver.py` exists precisely because tree-kills miss
grandchildren), leaves the in-flight server generation running as a zombie
(one held the slot 79 minutes), and skips the stop checkpoint.
This was done once on 2026-08-20 and documented here so it is never repeated.

Correct stop — pause the manual gate:

```python
# write D:\rig\state\manual-gate.json
{"paused": true, "changed_at": "<iso8601 local>", "by": "widget",
 "note": "<why>"}
```

The supervisor then does everything: cooperative `stop_at_boundary`, a grace
period, then `kill_all()` via Job Object (clean tree kill), cancels the
abandoned generation, releases the model, checkpoints. Verified behaviour:
driver stopped and VRAM released within ~15 s of the gate flipping.

Verify stopped: `supervisor-state.json` shows `mode: manual-paused`,
`driver_pid: null`; total VRAM < ~3 GB.

Resume: write the same file with `"paused": false`. The supervisor reloads the
model and relaunches on its own; full recovery takes a few minutes (model load).

## Needing the GPU yourself (benchmarks, experiments)

Gate pause is NOT enough — a paused supervisor actively **unloads any model you
load** to enforce the pause (it tore down two benchmark loads this way).

1. Pause the gate (clean stop as above).
2. `Disable-ScheduledTask -TaskName "rig supervisor"; Stop-ScheduledTask -TaskName "rig supervisor"`
3. Do the work. **File a restore reminder immediately** — a disabled supervisor
   means the port is down until you undo this.
4. `Enable-ScheduledTask -TaskName "rig supervisor"; Start-ScheduledTask -TaskName "rig supervisor"`,
   then unpause the gate.

## Killing a dead-end unit

A unit grinding an unfixable contradiction is a design failure signal — kill it
and fix the design, but kill it properly:

1. Pause the gate; wait for `driver_pid: null`.
2. Settle it **through the journal** (design section 2.9 [V4-9] —
   settle-through-journal rule). **Hand-editing `wasm-units-state.json` is
   forbidden**: the 2026-08-20 migration wrote 15 verdicts straight into the
   state file with no journal event, and `events.jsonl` has disagreed with
   live state ever since. Any operation that settles, carries, or unsettles a
   verdict MUST go through a code path that emits the corresponding journal
   event. The sanctioned path (backs up the state file, edits, emits the
   journal checkpoint + `verdict_settled` event, saves atomically):

   ```text
   cd research/tools/OGhidra
   .venv\Scripts\python.exe -m src.port_wasm_units settle-unit \
     --unit <name> --status structural_ineligible \
     --reason "<proof: file:line of the contradiction in the verbatim .c>"
   ```

   Only do this for provable contradictions — the status is permanent.
3. Unpause. The settle CLI takes the driver lock, so it refuses to run while
   a driver is alive (`WinError 5` races and lost updates are proven failure
   modes here).

## Zombie generation on the serving slot

The server keeps generating for disconnected clients. To cancel:

```text
POST http://127.0.0.1:8888/api/inference/unload
  {"model_path": "unsloth/Qwen3.8-27B-GGUF", "force_cancel_active": true}
```

(`{}` alone is a 422 — `model_path` is required.) The supervisor also reaps
these automatically on release; prefer letting it.

---

## Git traps

- **OGhidra repo (`research/tools/OGhidra`): `origin` is LLNL upstream — never
  push to it.** The user's fork is remote `fork`; `main`'s upstream is
  `fork/main`, so bare `git push` is safe, `git push origin` is not.
- GotYaForce repo: product commits on `main`, machine journal on
  `port-progress` (worktree under `.tmp/port-progress-worktree`).
- **The driver publishes the sha it just committed on the CURRENT branch, with an
  explicit refspec `<sha>:refs/heads/port-staging` — fast-forward only.** It does
  not consult upstream config (a bare `git push` caused the gate-ledger bug, which
  is why the refspec is explicit). Two consequences, both proven by the 2026-08-23
  outage: moving `HEAD` off the lineage that `origin/port-staging` already points
  into makes every subsequent push non-fast-forward and **stops the port**; and a
  repair commit made on top of the wrong lineage can invalidate a promotion that
  was already pending. Before touching branches while the driver is alive, pause
  the gate — then check `git ls-remote origin refs/heads/port-staging` against your
  local lineage.
- No vendor branding / Co-Authored-By in commit messages. A guard test in
  OGhidra (`tests/test_port_wasm_units.py`) fails if it reappears.
- Verify pushes with `git ls-remote origin <branch>` — local tracking refs lie.

## Monitoring invariants (breach = RCA, not waiting)

- origin `port-staging` should receive a push whenever a unit goes green
  (owner-ordered interim, 2026-08-20: artifact pushes redirected off
  origin/main pending docs/git-topology-design.md in the OGhidra repo;
  local lineage and commits unchanged); >4 h with the driver `running`
  and no green → investigate the current unit for a dead end.
- `red_retryable` climbing across consecutive units → classify errors before
  assuming model quality; nearly all reds to date were infrastructure.
- Greens tiered `compile-only (UNVERIFIED)` are **not** progress toward a
  playable game by themselves — they need eventual oracle coverage.
- Dashboard: `http://127.0.0.1:7800/`. State: `D:\rig\state\supervisor-state.json`,
  unit state: `wasm-units-state.json`, events: `events.jsonl` (same dir).

## No ad-hoc orchestration scripts

Operate the machine through its documented controls directly -- the manual gate
file, the scheduled-task cmdlets, the sweep's own launch command, the admin API.
Do not write one-off orchestration scripts that chain these steps; they encode
stale assumptions, race the real controllers, and pile up. If a sequence is
needed repeatedly, it belongs in the rig or pipeline repo as reviewed, tested
code -- not in a scratchpad.

## Toolchain traps on this machine

- **PowerShell/bash heredocs corrupt backslashed paths** (`D:\rig` → `D:` + CR).
  Edit files by writing a Python script to a file and running it; verify bytes.
- Anaconda `python` on PATH is **3.7** (no walrus operator — it silently broke
  two tools). Use `D:\colibri\.venv-convert\Scripts\python.exe` (3.13) or
  `C:\Users\manny\AppData\Local\Programs\Python\Python313\python.exe`.
- `strings` does not exist (silently returns nothing); `grep -E` here lacks
  `\s`. Prefer Python for binary/regex scans.
- `CUSTOM_API_TIMEOUT` is schema-capped at 3600 (`src/config.py`,
  pydantic `le=3600`); values above crash the driver at startup.
- `.env` in OGhidra wins over process env (`load_dotenv(override=True)`).

---

## Track 2, historical — the wasm-unit port pipeline

> [!NOTE]
> **Superseded as the port route by matching decompilation, 2026-09-04**. This
> section is kept because the verified results below are real and `damage-core` is still
> live in the shipped game — not because the pipeline they came from is still how new port
> work happens. Do not relaunch `finish-port --drive`.

The pipeline takes decompiled PowerPC-derived C out of the Ghidra corpus, slices it into
compilable units, drives a local LLM to make each unit compile against a shim seed, links it
to WebAssembly with emscripten, and then tries to prove the result behaves like the real
console. The design contract — reviewed adversarially through four FAIL rounds to a **v5
PASS verdict** — is [`docs/playable-port-design.md`](../playable-port-design.md).

### Verification tiers — read these literally

| Tier | What was proven | What was **not** proven |
| --- | --- | --- |
| `compile_only` | The unit compiles and links to wasm | **Nothing about behavior.** This is inventory, not progress |
| `oracle_green` | Its full corpus replays byte-exact against an independent oracle, per call | Coverage beyond the replayed corpus |
| `boundary_green` | For a nonterminating spine function, every captured callee boundary and spine-owned write is byte-exact up to the cut | The same as `oracle_green` — it never upgrades into one. Nothing outside the declared owned regions; the callees are stubs replaying captured values |
| `transcript_green` | For an ordinary returning function, the port emits the identical out-of-unit call transcript (set, order, arguments) and returns the identical value over N recorded cases | **No write-set comparison at all.** Strictly weaker than `oracle_green` and never upgrades into one. A per-**function** artifact, deliberately not a unit tier in the driver's ledger |

`boundary_green` was **first reached on 2026-08-30** by `run_main_game_loop` — 274/274
calls, `research/decomp/data/oracle-results/spine-run-main-game-loop.boundary.json`. What
that verdict is and is not worth (the ROM passes it no arguments, and its one owned region
never varied) is written out in
[`docs/verification-status.md`](../verification-status.md) §5.1. The driver still has no
code path to record either weaker tier in unit state; both are per-artifact standards today.

> **How much of the ROM can ever be verified.** Measured, not projected: **652 of 10,954
> functions (6.0 %)** can carry an auto-derived `oracle_green` write-comparison spec at all,
> **8,197 (74.8 %)** are reachable by `transcript_green`, **8,849 (80.8 %)** by some tier,
> and **2,105 (19.2 %)** by none. Units with full export coverage: **378 of 1,396 (27.1 %)**.
> These are *eligibility* ceilings, not results. Artifact:
> [`research/decomp/data/verification-tier-survey.json`](../../research/decomp/data/verification-tier-survey.json);
> the full picture with the caveats is
> [`docs/verification-status.md`](../verification-status.md).

### Historical state (2026-08-30)

Repository-verifiable, from committed artifacts:

| | Count | Where |
| --- | --- | --- |
| Staged unit artifacts, **all tier `compile_only` (UNVERIFIED)** | **112** | `research/decomp/port-units-staging/*/provenance.json` |
| Promoted units | **3** — `damage-core`, `collision-core`, `knockback-core` | `research/decomp/port-units/` |
| Units in production | **1** — `damage-core` (+ its threads relink) | `apps/game/public/rom/` |
| Unit-level oracle verdicts on record | 2 `pass`, 3 `partial`, 2 `fail` | `research/decomp/data/oracle-results/*.json` |
| `transcript_green` results | 3 — 2 `pass`, 1 `fail` | `research/decomp/data/oracle-results/*.transcript.json` |
| `boundary_green` results | 1 `pass` — `run_main_game_loop`, 274/274 calls | `research/decomp/data/oracle-results/spine-run-main-game-loop.boundary.json` |
| Dolphin-captured corpora | **18** (+1 TS-differential POC), covering 5 units and the spine | `research/decomp/oracle-harness/corpora/` |

Queue-level, from the driver's own state file — **machine-local and untracked**, so these
numbers are not reproducible from a clone (`research/decomp/generated/finish-game-port/`
is gitignored except for the knowledge registry):

| | Count |
| --- | --- |
| Units in the queue | **1,396** |
| `pending` | 1,131 |
| `red_retryable` | 147 |
| `green` | 107 — of which 104 `compile_only`, 1 `oracle_green`, 2 untiered legacy |
| `structural_ineligible` (settled, permanent) | 10 |
| Driver's own **verified fraction** | **0.93 %** |

Two units replayed **behaviorally divergent** against a reference:

- **`auto-c0035-002`** — `FAIL`, **6,250 / 20,000 cases byte-exact**, 2 of 8 exports covered.
  It compiles, it links, and it passed an N=5 assembly gate. Its behavior is wrong. By
  design a FAIL flags `oracle_divergent` and changes no tier, so it is *still recorded as a
  green `compile_only` unit* — which is precisely why `compile_only` must never be read as
  progress.
- **`auto-c0001-005`** — `FAIL`, 0 / 200. The more useful one: root-causing it proved
  *Ghidra* was wrong, not the port. See the correction loop below.

And one that passed everything it was asked and still is not verified:

- **`auto-c0001-007`** — 120 / 120 captured cases byte-exact, verdict **`partial`**, because
  the spec covers 1 of its 8 exports. Full-coverage or it does not count.

`damage-core` is the one end-to-end success: 4 functions, **26,232 / 26,232 replayed cases
byte-exact**, relinked for shared memory and re-verified with a byte-identical verdict, and
serving the live game.

### Retired command reference

> [!WARNING]
> Archived for incident reconstruction only. Do not run the retired driver.

The driver lives in **OGhidra**, an external tool checkout at `research/tools/OGhidra` that
is **not vendored into this repository** (`tools/` and friends are gitignored; you clone it
separately). All driver verbs run from inside that checkout:

```powershell
cd research/tools/OGhidra

# The port run itself. Requires OGHIDRA_PORT_MODE=wasm_units in the env or .env;
# this is the argv the rig supervisor launches.
.venv\Scripts\python.exe main.py finish-port --drive --until-blocked

# Trace-verify one staged compile-only unit against the real game:
# refresh capture plans, capture per-export cases in a headless Null-backend
# Dolphin, replay through run-unit.mjs, record the verdict in canonical state.
.venv\Scripts\python.exe -m src.port_wasm_units verify-unit --unit <name> --cases 120

# Budgeted batch of the same, product-priority first. Operator-run, not
# supervisor-rotated. Refuses to start while a driver is alive.
.venv\Scripts\python.exe -m src.port_wasm_units verify-sweep --max-units 3 --max-seconds 3600

# Promote a staged green by re-running its recorded oracle sidecar.
.venv\Scripts\python.exe -m src.port_wasm_units reverify-unit --unit <name>

# Composability check over the last N green/staged units (--all sweeps everything).
.venv\Scripts\python.exe -m src.port_wasm_units assembly-gate --n 5

# Settle a provable contradiction PERMANENTLY, through the journal.
# --status takes only `green` or `structural_ineligible`.
# Hand-editing wasm-units-state.json is forbidden — see the journal rules above.
.venv\Scripts\python.exe -m src.port_wasm_units settle-unit --unit <name> \
    --status structural_ineligible --reason "<file:line of the contradiction>"
```

Other verbs: `revoke-unit`, `invalidate-diagnosis`, `backfill-artifact-digest`,
`d5-migrate`, `f4-recheck`. Every one of them takes the driver lock and emits a journal
event; none of them edit artifacts by hand.

Repository-side tooling. `research/tools/dolphin-trace/` **is** tracked here (the rest of
`research/tools/` is gitignored); none of these have npm wrappers:

```bash
# Capture per-call oracle fixtures from the real game in Dolphin (GDB-RSP stub).
python research/tools/dolphin-trace/capture_oracle.py --help   # launch|stop|probe|scout|capture

# Replay a unit's corpus (oracle_green standard).
node research/decomp/oracle-harness/run-unit.mjs --unit <name>

# Replay a nonterminating spine at its callee boundary (boundary_green standard).
node research/decomp/oracle-harness/run-spine.mjs --capture <capture.jsonl> [--wasm <path>]

# Composition ladder rungs (scratch lane; never the live pipeline).
python scripts/composition_ladder.py init   --scratch <dir>
python scripts/composition_ladder.py select --scratch <dir>
python scripts/composition_ladder.py rung   --scratch <dir> --tag rung0 --units <csv>
python scripts/composition_ladder.py ledger --scratch <dir> --rungs "rung0;rung1" \
    --out research/decomp/data/composition-ladder.json
```

### Where the pipeline is blocked

- **The composition ladder is stopped at rung 1.**
  ([`docs/composition-ladder.md`](../composition-ladder.md),
  [`research/decomp/data/composition-ladder.json`](../../research/decomp/data/composition-ladder.json))
  Rung 0 (N=5) linked clean — 40-thunk dispatch table, zero contested symbols. Rung 1 (N=10)
  now also passes clean after the registry correction of 2026-08-29: `substitution: null`,
  `conflicts: []`, ratio **0/38** against rung 0's 0/40, 78 companion thunks. Rung 2 has not
  been attempted successfully: it needs two rebuilds behind it (`auto-c0011-012`, then
  `auto-c0011-011`), so **rung 2 is now a rebuild-scheduling problem, not an ABI or owner
  decision** — a real change in kind, but the ceiling is still N=10. Rung 1 of a
  5 → 10 → 20 → 40 → … → 1,396 sequence is very early, and the whole run happened in a
  scratch lane, never the live pipeline.
- **Verification does not scale yet.** 1,396 units queued, 3 `oracle_green`. Of the 10,954
  functions, **80.8 % are eligible** for some verification standard and 19.2 % are eligible
  for none ([`docs/verification-status.md`](../verification-status.md)) — eligibility, not
  results; the gap between the two is three orders of magnitude. Trace capture needs
  the real game running in Dolphin with a user-supplied disc, which is the throughput
  ceiling. A 90-second scout across 201 callee-free staged functions in a live 2v2 fight
  found exactly **two** that fire at all.
- **No DTM movie exists.** The design's coverage prerequisite (G4/I3) is **unmet**: every
  capture so far rides a savestate plus synthesized input, so they are fresh samples, not
  replayable traces.
- **`@gf/rom-runtime` is a scaffold.** The composed-module execution runtime — worker,
  Atomics bridge, reentrant dispatch, adapters, ledger — exists and self-tests, but
  **nothing in `apps/game` imports it yet**. It is not on the production path.
- **The G2/H3 dispatch companion is opt-in**, behind
  `OGHIDRA_PORT_DISPATCH_COMPANION=1` (OGhidra `src/port_dispatch_companion.py`).

### The corpus-correction loop

When a unit is proven divergent, the fault may be in the *decompilation*, not the port.
[`research/decomp/corpus-correction-loop.md`](../../research/decomp/corpus-correction-loop.md)
is the sanctioned path, first executed 2026-08-26 on `auto-c0001-005` / `FUN_8000fc2c`:
Ghidra had mis-lifted the ROM's Y-zeroing store as a dead local (stack aliasing), so the
camera-distance solver used a 3D distance where the ROM uses a horizontal one.

It works because **`unit.c` is regenerated output and the chunk is the source of truth** —
fix `research/decomp/ghidra-export/chunk_NNNN.c`, revoke the verdict, and the driver's normal
loop rebuilds the unit from corrected source. No driver changes, no hand-edited artifacts,
no hand-edited state.

### Threads relink

A verified unit relinked for shared memory has **different bytes than what was verified**, so
[`docs/threads-relink-reverify.md`](../threads-relink-reverify.md) suspends its
`oracle_green` / `boundary_green` status until the full corpus replays byte-equal against the
relinked module. `damage-core` passed this on 2026-08-26 (26,232/26,232, verdict-delta none).
A compile-only threads build is inventory, not progress.
