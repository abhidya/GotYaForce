# dolphin-trace — per-call oracle capture from the real game

Design step 2 ("trace pilot") of docs/playable-port-design.md Stage B: the real
GG4E running in the bundled Dolphin is the byte-exact oracle for staged wasm
units. This tool breaks on a unit function's entry in the live game, records
per call **(args, referenced memory, return, memory writes)**, and emits a
JSONL fixture the EXISTING harness (`research/decomp/oracle-harness/
run-unit.mjs`) replays through a per-unit spec module. Python only (owner
rule); pure stdlib.

## Files

- `rsp_client.py` — GDB-RSP client for Dolphin 2606-97's stub, with every
  stub quirk this rig taught us encoded (see its docstring).
- `capture_oracle.py` — CLI: `launch` / `stop` / `probe` / `scout` /
  `capture`.
- `force_navigator.py` — CLI: `inspect` / `survey` / `inventory` / `stage` /
  `cover` / `families`. Makes an ARBITRARY borg family live in the running
  game by rewriting the ROM's own battle roster and re-running its own battle
  load, which is what lifts capture past the one family the single savestate
  provides. `cover` generates a measured scenario per blocked family; the
  mechanism, its evidence, and its two traps are documented in
  `scenarios/README.md` ("Roster-reload scenarios").
- `plans/<unit>.<fn>.json` — per-function capture plans, authored line-by-line
  from the unit's verbatim C (typed read/write sets with address expressions).
- `capture_spine.py` — CLI: `sites` / `capture`. The **boundary_green**
  capture side for NONTERMINATING spine functions (design I3), which
  `capture_oracle.py`'s run-to-LR strategy structurally cannot handle. See
  "Spine capture" below.
- `capture_transcript.py` — CLI: `sites` / `capture` / `dispatch-sites` /
  `dispatch-capture`. The **transcript_green** capture side for ordinary
  returning functions with no capturable write set, and — through the two
  `dispatch-*` subcommands, which reuse all of its machinery rather than
  forking it — the **dispatch_green** capture side for the 1,602 functions
  that dispatch through a ROM function-pointer table. See "Dispatch capture"
  below. Replayed by `oracle-harness/run-transcript.mjs` and
  `run-dispatch.mjs`.
- `capture_gx.py` — CLI: `sites` / `scout` / `capture` / `surface` /
  `framebuffer`. The **GX** capture side (standards `gx_callstream_green` and
  `gx_framebuffer_equivalent`, `docs/gx-hle-host.md` §6.3). A GX draw
  function's observable behaviour is CALLS INTERLEAVED WITH WRITE-GATHER-PIPE
  STORES, and a pipe store is neither a call nor a MEM1 write, so none of the
  three tools above can see it. `sites`/`capture` record that one ordered
  stream per invocation; `surface` breakpoints a chosen set of GX entry points
  and reports live call frequency plus the distinct argument tuples the ROM
  passes; `framebuffer` dumps one console XFB out of emulated RAM. Replayed by
  `oracle-harness/run-gx-callstream.mjs` and `run-gx-framebuffer.mjs`.
- `merge_fixtures.py` — combine the per-export fixtures of one unit into the
  single corpus `run-unit.mjs` loads (`spec.meta.fixture`). Needed by any spec
  covering MORE THAN ONE export, because capture emits one fixture per export
  (one emulator boot each) while the harness loads one file per unit. It
  renumbers `n` across the whole file (the harness keys per-case results by `n`)
  and keeps the original per-export index as `fn_n`.
- Harness side (not here): `oracle-harness/specs/<unit>.spec.mjs` replays the
  fixture (`reference_kind: "dolphin_trace"`), rebasing captured pointers into
  scratch regions and byte-swapping scalars element-wise (BE console RAM ->
  LE wasm arena, same rule as `gen_arena_rom_provenance.py`).

## Hard-won operational facts (2026-08-25, bundled Dolphin 2606-97)

1. **`--debugger` is load-bearing.** Without it, `Z0` breakpoints install
   (`OK`) but NEVER fire, on every CPU core. With it they fire under **JIT64**
   (`CPUCore=1`) too — use JIT, the game runs near full speed (a frame every
   0.2-0.3 s wall while a breakpoint loop is being serviced).
2. **One stub connection per emulator boot.** The stub never re-listens after
   its single client disconnects. `launch --wait` polls netstat (never
   connects); each attaching command (`probe`/`scout`/`capture`) consumes the
   boot — relaunch Dolphin between them (~15 s with a savestate).
3. **Null video backend works and keeps the GPU free** for the LLM slot (the
   game logic runs headless; savestates load fine). GPU-contention rule from
   the design doc respected by default.
4. **Controllers must be configured** (`SIDevice0..3=6`, launch does it) or
   PADRead reports no-pad and injected input is ignored by the game.
5. **Pad injection** (from `scripts/dolphin-gdb-trace.mjs` prior art): break
   at `0x8010d4d0` (game-side pad normalization, after PADRead), overwrite
   `PADStatus[4]` at fixed `0x803c72fc`. `--inject circle+b` rotates the
   stick + holds B — this is what makes per-actor helpers actually fire in an
   otherwise idle savestate.
6. **Savestate quality decides what fires.** `2v2 gred cotrolled players no
   cpu.sav` (repo root) loads into a LIVE battle (borg array at 0x803c4e84
   populated); the `dolphin/*.sav` damage states did not load into live
   battles on this build. Cold boot runs but nothing gameplay-relevant fires
   for many minutes. **No DTM movie exists in the repo** — the design's I3
   prerequisite (owner-supplied DTM before the trace pilot) is UNMET; capture
   currently rides savestate + synthesized input instead, which is
   non-deterministic across runs (each capture is a fresh sample, not a
   replayable trace). When the owner records a DTM, launch Dolphin with the
   movie and the same capture path applies unchanged.
6b. **Dolphin on this rig cannot WRITE a savestate** (measured 2026-08-29, and
   the reason coverage ships as scenarios rather than `.sav` files). Dolphin
   exposes state SAVING only through its hotkey/menu UI — `--save_state` is
   load-only — and the hotkey path needs synthetic keyboard input to reach the
   emulator. It does not: `keybd_event`/`SendInput` produce no key state at all
   from this session (`GetAsyncKeyState` reads 0 during an injected key-down,
   `GetForegroundWindow()` returns 0), i.e. there is no interactive input
   desktop to inject into. `Hotkeys.ini` + `Dolphin.Core.HotkeysRequireFocus`
   were both configured and neither produced a `StateSaves/` file, with or
   without `--batch`. So a derived game state cannot be frozen into a new
   savestate here; it is instead re-derived from the base savestate by a
   scenario `setup` block on every boot (a few seconds), which is also
   versionable text rather than a 20 MB blob.
6c. **The stub refuses MMIO, and the XFB is only in RAM under one backend**
   (measured 2026-08-31, for `capture_gx.py framebuffer`). `m cc00201c,4`
   returns `E00`, so the VI registers that hold the external framebuffer's
   address are NOT readable; get it from the ROM instead —
   `gnt4_VISetNextFrameBuffer` @0x80212284 takes it in r3. And the video
   backend string must be exactly `Software Renderer`: with `Null`, and with an
   unrecognised string (which silently falls back), both XFBs read back as ALL
   ZERO because Dolphin keeps XFB copies host-side. The software renderer is a
   CPU rasterizer, so it respects the GPU-lease rule exactly as Null does.
6d. **A stub session lasts about 40 s.** Measured repeatedly across scout,
   capture and a dedicated probe: the connection is reset by the peer after
   roughly 40 s of wall time or a few hundred breakpoint stops, whichever comes
   first, with the emulator still alive afterwards. Design captures to finish in
   seconds and to save whatever completed. To reach a GUARDED code path, run at
   FULL speed with no breakpoints and poll the guard (`capture_gx.py capture
   --arm-on <read>`) rather than waiting under a breakpoint loop, which is
   roughly 15x slower than real time.
6e. **Port 55555 and `user-data/dolphin-oracle` are shared with other work on
   this rig.** A second tenant launched its own Dolphin onto that port
   mid-session on 2026-08-31, which made one capture ambiguous about which
   instance it had attached to. For anything whose provenance must be exact,
   pass `--port` and `--user-dir` of your own.
7. `scout` empirics (90 s, 201 callee-free staged functions, live 2v2 +
   injection): only `FUN_8000fc2c` and `zz_0010980_` fire (4/frame each —
   per-player camera/UI updates). Family-specific actor helpers need their
   borg family present and acting; growing capture coverage is a game-state
   authoring problem (G4 in the design doc), not a tooling problem.

## End-to-end recipe

```sh
# 1. boot our own Dolphin (never the port driver's anything) headless+stub
python research/tools/dolphin-trace/capture_oracle.py launch \
  --save-state "D:/GotYaForce/2v2 gred cotrolled players no cpu.sav" --wait 90

# 2. (each attaching step consumes the boot; relaunch between them)
python .../capture_oracle.py probe                     # prove stub + GG4E
python .../capture_oracle.py scout --unit auto-c0010-009 --inject circle+b \
  --seconds 60                                         # what fires?
python .../capture_oracle.py capture \
  --plan research/tools/dolphin-trace/plans/auto-c0001-007.zz_0010980_.json \
  --n 120 --inject circle+b \
  --game-state "2v2 sav + circle+b injection" \
  --out .../auto-c0001-007.dolphin-trace.jsonl         # ~25 s for 120 cases

# 3. copy fixture into the harness and replay
cp <out> research/decomp/oracle-harness/corpora/<unit>.dolphin-trace.jsonl
node research/decomp/oracle-harness/run-unit.mjs --unit <unit>

# 4. stop the instance
python .../capture_oracle.py stop
```

### Capturing a unit whose borg family the savestate does not load

Most staged units are family-gated and the one battle savestate loads one
family, so the recipe above scouts 0 hits for them. Use that family's
roster-reload scenario instead — the `setup` block runs on attach and the rest
is identical:

```sh
# which families block how many staged units, biggest first
python .../force_navigator.py inventory

# generate one measured scenario per blocked family (own Dolphin boot each)
python .../force_navigator.py cover \
  --manifest research/tools/dolphin-trace/scenarios/coverage-manifest.json

# then scout/capture through the generated scenario
python .../capture_oracle.py launch --scenario battle-roster-0x801a10e8 --wait 120
python .../capture_oracle.py scout --unit auto-c0050-000 \
  --scenario battle-roster-0x801a10e8 --seconds 60
```

`--scenario` supplies the savestate, the pad injection, the recorded
`game_state`, AND the roster setup; the setup report is written into the
fixture header (`source.scenario_setup`) so a fixture says which borg family
was live when it was captured.

Authoring a new plan: read the function's verbatim C in
`research/decomp/port-units-staging/<unit>/unit.c`, list every load (typed,
with its address expression over the entry registers — `[e]` is a big-endian
u32 deref) and every store; the spec then rebases pointer-typed roots into
fixed scratch regions (`0x80600000+`, damage-core convention) and compares the
write set byte-for-byte.

## Pilot results (2026-08-25)

- **auto-c0001-007 / `zz_0010980_`** — 120 captured calls, replay
  **120/120 byte-exact** (`ORACLE TOTAL functions=1/1 cases=120 UNEXPLAINED: 0
  VERDICT: PARTIAL` — partial only because the other 7 exports have no corpus
  yet). Honesty note: the game state kept every call on the flag==0 fade path
  with alpha already 0 — mechanism proven, branch coverage thin (spec header
  documents it).
- **auto-c0001-005 / `FUN_8000fc2c`** — 200 captured calls (189 distinct
  camera vectors, both table rows), replay **0/200: REAL DIVERGENCE, root
  cause proven against the live ROM.** The ROM zeroes the Y component of the
  camera-target delta (horizontal-distance clamp); Ghidra mis-lifted that
  store as an unrelated stack local (`local_1c = FLOAT_80436aa8;`,
  chunk_0001.c:2790 — stack aliasing), so the staged wasm measures 3D
  distance and clamps on the wrong branch. Re-simulated with diff.y=0:
  196/200 byte-exact + 4/200 within 1 ulp (frsqrte-seed rounding channel).
  This FAIL is the trace oracle doing its job: a compile-green unit that is
  behaviorally wrong vs the console, caught and root-caused by per-call
  capture. Fix path: repair the aliasing in the unit's C (through the
  driver's sanctioned path), recompile, re-run the same corpus.

- **auto-c0020-007 (2026-08-29)** — the first MULTI-EXPORT trace spec, and the
  first unit taken from a bare skeleton to a real typed capture end to end.
  All 8 exports got hand-authored plans (typed read/write sets derived
  line-by-line from the verbatim C); 5 of them fire in `battle-2v2-combat` and
  captured **815 cases** (200 / 200 / 200 / 200 / 15). Replay:
  `ORACLE TOTAL functions=5/5 cases=815 UNEXPLAINED: 0 VERDICT: PARTIAL`,
  789/815 byte-exact, 26 within <= 3 ulp on the PSVECNormalize channel, zero
  stray writes, zero sentinel reads. **No divergence: this unit is behaviourally
  consistent with the console over everything the capture can observe.**
  PARTIAL is structural, not a defect — the other 3 exports fire 0 times in the
  repo's one savestate, and two of them are unreplayable anyway
  (`zz_00c4704_`'s stores all target an allocator return value, which capture
  cannot address off entry registers; `FUN_800c4838` ends in a dispatch through
  the ROM function table at `0x80305240`, which staged wasm has no mapping for).
  Live-capture side-findings that the hand derivation predicted and the console
  confirmed: the per-type parameter table is a 0x44-stride array based at
  `0x80303148` (from the `iVar3 + -0x7fcfceb8` expression), and
  `FLOAT_8043ca90/94` — PSVECNormalize's Newton constants — really are 0.5 / 3.0.
  Honesty note recorded in the spec header: on the 141 re-aim cases the ROM's
  `zz_006c440_` (chunk_0009.c:2031) *itself* renormalizes and advances the
  actor, so `a+0x38 / a+0x20 / a+0x180` are the callee's on that path and the
  spec compares only the subset the unit owns; the full write set (float channel
  included) is compared on the 59 non-re-aim cases.

- **Coverage unblock (2026-08-29)** — the first captures from borg families the
  repo's one savestate never loads, via roster-reload scenarios
  (`force_navigator.py`, scenarios/README.md). `force_navigator.py cover`
  attempted all 40 families the 104 staged greens are gated on and brought up
  **39**; each is asserted only on its own constructor breakpoint firing plus
  the ROM reporting live gameplay afterwards. Through the family gate that
  moves selection from **6 of 104 units (46 of 818 exports) to 104 of 104
  (818 of 818)**. Two units carried it end to end:

  | unit | family (was `family_not_live`) | export | cases |
  |---|---|---|---|
  | `auto-c0035-000` | `0x801301f8` / pl0103 | `FUN_80130c5c` | **200 / 200** |
  | `auto-c0050-000` | `0x801a10e8` / pl0906 | `zz_01a1bbc_` | **42** |

  Both had scouted 0 hits in every prior scenario. `auto-c0035-000` also scouts
  7 of its 8 exports firing (186 hits in 60 s) where it previously scored zero.
  `zz_01a1bbc_`'s 42 is a real ceiling, not a stopped battle: it stops firing
  while the battle is still live and raising the roster depth did not change
  the number, so it is called a fixed number of times per deployment rather
  than per frame. Both fixtures are plan SKELETONS (args/ret only — the
  generator's, not hand-authored read/write sets), so they prove reachability
  and per-call sampling, not yet memory behaviour.
  Fixtures: `research/decomp/oracle-harness/corpora/auto-c0035-000.FUN_80130c5c.dolphin-trace.jsonl`,
  `…/auto-c0050-000.zz_01a1bbc_.dolphin-trace.jsonl`; each header's
  `source.scenario_setup` records which borg family was live for it.

Verdicts and evidence artifacts: `research/decomp/data/oracle-results/
auto-c0001-007.json`, `auto-c0001-005.json`, `auto-c0020-007.json`.

### Multi-export specs (2026-08-29)

`run-unit.mjs` loads ONE fixture per unit and dispatches by each case's `fn`, so
a spec covering several exports needs `merge_fixtures.py` run after the capture
sweep. Two consequences worth knowing:

- the merged header deliberately carries no top-level `fn`, so the driver's
  in-place spec-corpus refresh (`port_wasm_units._trace_capture`, which only
  overwrites a corpus whose header `fn` matches the export it just captured)
  cannot silently replace a merged corpus with one export's fixture. It also
  records each source fixture's sha256, so `merge_fixtures.py --unit <u> --check`
  detects the remaining footgun: a `verify-unit` WITH capture rewrites the
  per-export fixtures without re-merging, and the spec would otherwise replay a
  stale corpus while the fresh capture sat unread. Run `--check` after any
  capture sweep for a unit whose spec covers more than one export. Teaching the
  driver to re-merge (or to run `--check`) is the obvious next tooling step and
  is NOT done yet;
- a spec that stands in for ROM callees must say which post-state bytes those
  callees own. `zz_00c4540_` is the worked example: it derives the ROM's branch
  from console evidence, requires the wasm to take the same branch and to call
  the callee with the derived arguments, and only then narrows the byte
  comparison. That keeps a callee-owned byte from being reported as a unit
  defect without quietly dropping the case.

## Scenarios (coverage authoring)

`scenarios/<name>.json` scripts a capture game state: the savestate `launch`
loads and the default `--inject`/`--game-state` for `scout`/`capture`
(`--scenario <name>` on any of those verbs; explicit flags override). The
library, the unit-family selection heuristic, and the schema live in
`scenarios/README.md`. **Owner-recorded DTMs slot in as scenarios when
provided** (reserved `dtm` field — the design's deterministic capture input,
playable-port-design.md G4/I3); until one exists, captures ride savestate +
synthesized input and are fresh samples, not replayable traces.

## Driver integration (verification at scale)

The port driver's maintenance verbs wrap this tool end-to-end — plan
refresh (typing from `research/decomp/data/oracle-registry.json`) -> capture
(one Dolphin boot per export; Null backend, GPU-free) -> harness replay ->
verdict recorded in the unit's canonical state (`oracle` block; FAIL flags
`oracle_divergent`, never auto-revokes). A FULL-coverage PASS publishes the
unit's `oracle-commands.json` entry and promotes through the existing
reverify path; anything less changes no tier. Operator-run (the rig
supervisor's seam has no stage rotation); both verbs take the driver lock
and refuse to fight a running driver or another Dolphin:

```sh
cd research/tools/OGhidra
.venv/Scripts/python.exe -m src.port_wasm_units verify-unit \
  --unit auto-c0001-007 --repo-root D:/GotYaForce     # one unit end-to-end
.venv/Scripts/python.exe -m src.port_wasm_units verify-sweep \
  --max-units 3 --max-seconds 3600 --repo-root D:/GotYaForce
```

`verify-unit --no-capture` replays the committed corpora only;
`--no-promote` records + publishes the sidecar and leaves promotion to the
driver's own verification lane.

## Spine capture — `boundary_green` for nonterminating functions (2026-08-29)

`capture_oracle.py` implements **`oracle_green`**: break on a function's entry,
snapshot args, *run to the caller's LR*, snapshot the return and the write set.
That control strategy cannot exist for a spine. `run_main_game_loop`
(`0x800527d8`, export `zz_00527d8_`, `research/decomp/ghidra-export/chunk_0006.c`
lines 5790-5833) is `do { ... } while( true )` — it never returns, so the LR
breakpoint never fires and every attempt scores a miss forever. Design amendment
I3 (`docs/playable-port-design.md`) answers this with a distinct standard,
**`boundary_green`**, and `capture_spine.py` is its capture side
(`research/decomp/oracle-harness/run-spine.mjs` is its replay side).

### The control strategy: breakpoint every instruction of the spine body

A spine's body is, by the definition that makes it a spine, a straight run of
out-of-unit calls. So every instruction in it is a call, a spine-owned store, or
the loop's back edge — a handful of addresses. `capture_spine.py` breakpoints
**all of them** and walks the loop. For `run_main_game_loop` that is 21
addresses; the callees still run at native JIT speed between stops.

Because the instructions are contiguous, each stop closes the previous one and
opens the current one:

| stop at | means |
|---|---|
| call site `S_i` | callee `i-1` has returned (read its return regs) **and** callee `i` is about to be called (read its arg regs and the owned-region bytes — the harness's `owned` check fires on call arrival, before deltas apply) |
| the spine's store | read the value the spine is about to write |
| the back edge | one iteration retired |

Termination is by iteration count, which is exactly `run-spine.mjs`'s `call_cap`
terminator: the harness services the captured calls and cuts on the next
incoming call, so the wasm spine *looping onward* is asserted rather than
hanging.

`sites` decodes the spine straight out of the retail ISO (the GCM header's BE
u32 at `0x420` locates `boot.dol`; no extracted copy is needed) and **refuses**
a function that has no backward branch — that function terminates and belongs to
`capture_oracle.py`. It also reports any conditional branch or indirect call in
the body, because those would break the walk's straight-line assumption.

### Where the argument register map comes from

The harness compares the wasm's actual call arguments against the capture, so
the capture must bind to the same ABI the module declares. That is not
hand-authored: `sites` reads the built module's **import section**, takes each
callee's wasm signature (which emcc induced from the verbatim Ghidra call site),
and runs the PowerPC EABI allocator over it — `f32`/`f64` to `f1..f8` in
declaration order, `i32` to `r3..r10` in declaration order, `i64` to an
(odd,even) GPR pair, overflow to the caller's outgoing parameter area at `r1+8`.
Both sides therefore derive from one C declaration, and the mapping is written
into the plan so it is auditable.

Non-finite floats are carried **boxed and bit-exact** (`{"t":"f64","bits":"..."}`)
because JSON cannot spell NaN/Infinity and a residue-carrying FPR routinely is
one. `run-spine.mjs` unboxes them. (JS canonicalises NaN, so a boxed NaN can
only be compared as "both are NaN".)

### Recipe

```sh
# 1. decode the spine and bind it to the module ABI (offline; no emulator)
python research/tools/dolphin-trace/capture_spine.py sites \
  --spine 0x800527d8 --export zz_00527d8_ \
  --wasm research/decomp/spine-boundary/unit.wasm \
  --out research/tools/dolphin-trace/plans/spine.0x800527d8.json

# 2. COLD boot — see "--from-entry" below
python research/tools/dolphin-trace/capture_oracle.py launch --wait 120

# 3. walk K iterations (~21 s for K=16)
python research/tools/dolphin-trace/capture_spine.py capture \
  --plan research/tools/dolphin-trace/plans/spine.0x800527d8.json \
  --iterations 16 --from-entry \
  --wasm-rel ../../spine-boundary/unit.wasm \
  --arena-rel ../arena-trace-empty.json \
  --out research/decomp/oracle-harness/corpora/spine-run-main-game-loop.boundary.jsonl

python research/tools/dolphin-trace/capture_oracle.py stop
node research/decomp/oracle-harness/run-spine.mjs --capture <that file>
```

**`--from-entry` needs a COLD boot, and that is the whole reason spine capture
does not use a savestate or a `force_navigator` scenario.** A spine's entry
arguments are observable at exactly one moment — the one time it is entered, at
boot. Every savestate in this repo was taken *inside* the loop, so attaching to
one lands mid-loop with the entry params unbound and the two pre-loop calls
(`zz_002a3e4_`, `zz_002a638_`) unobservable. Measured: from a cold boot the spine
entry breakpoint fires **~2 s after attach**, so this is indeed the cheapest
capture in the fleet — no roster reload, no pad injection, no family gating,
because the spine's body has no conditional branches and runs identically in
every game state. What game state changes is what happens *inside* the callees,
which boundary_green stubs out by construction.

### Declared exclusions (recorded in every capture header)

- **Memory deltas are watch-set-scoped.** A full MEM1 diff is 24 MB per boundary
  over a GDB-RSP socket; nothing like that runs at frame rate. Only regions the
  plan declares are diffed. For `run_main_game_loop` this costs nothing
  measurable: its loop body contains **zero loads**, so no callee write can
  change what the spine itself does.
- **Console stack addresses are excluded** — the wasm module has its own linear
  stack.
- **K is not owner-approved.** I3's gate says "K owner-approved iterations"; a
  capture taken without an owner in the loop records `k_owner_approved: false`.

### First real run (2026-08-29): `run_main_game_loop` is NOT `boundary_green`

Shape, decoded from the ROM and confirmed against the decompile: 2 pre-loop
calls, then a 17-call straight-line body with **zero** conditional branches,
**zero** indirect calls, **zero** loads, and exactly one spine-owned store —
`stw r3, -0x5410(r13)` at `0x80052804`, i.e. `DAT_80436190 = zz_008dbe0_()`.

K=16 from a cold boot gives 274 calls. Verdict artifact:
`research/decomp/data/oracle-results/spine-run-main-game-loop.boundary.json`
(`standard: "boundary_green"`, `verdict: "fail"`).

- **Call sequence: 274/274 exact.** Every callee, in order, across all 16
  iterations and both pre-loop calls.
- **Spine-owned write: 0 divergent bytes**, at all 274 boundaries and at the cut.
- **Arguments: 783 of 920 compared slots diverge.** The first — the one
  `run-spine.mjs` names — is call `i=0`, `zz_002a3e4_` arg 14 (`stack+8`).

Root cause, and it is a **corpus** finding, not a port bug: on PPC EABI `r3-r12`
and `f1-f13` are **volatile (caller-saved)**, and this spine emits no
instructions between its calls — it saves nothing, reloads nothing, and never
writes its outgoing parameter area. Ghidra nevertheless gave
`run_main_game_loop` a 16-parameter signature and models `param_2..param_16` as
flowing unchanged into `zz_002a3e4_`, `zz_00e9994_`, `zz_0018b10_`,
`zz_00efda8_` and `zz_002a4d4_`. On the console those callees are reading
whatever the *previous* callee left in the volatile registers and in the stack
slots at `r1+8`/`r1+12`. A compiled port faithfully forwards the parameters it
was handed, so it cannot reproduce that residue — this is exactly the
"**PPC register-residue reads**" class the design doc declares unreproducible
and requires be "flagged to the ledger when detected, never silently papered
over" (`docs/playable-port-design.md`, non-fatal review note 1).

The real ROM function is almost certainly `void run_main_game_loop(void)`. Its
16 parameters are a decompiler artifact synthesised from its callees' register
reads, and **no capture can make the verbatim C pass boundary_green while that
signature stands**. Correcting it is a signature change across the spine and
five callee call sites, not the same-line edit
`research/decomp/corpus-correction-loop.md` describes — an owner decision, not
an agent one.

### Corrected run (2026-08-30): `run_main_game_loop` IS `boundary_green`

The owner authorised the signature correction. It was proved from the ROM before
being applied, not assumed.

**Disassembly (boot.dol inside the retail ISO, capstone PPC32-BE, symbols
`research/symbols/GG4E-CSM-20220412.map`).** `0x800527d8` is `0x60` bytes — 24
instructions, entire: `stwu r1,-0x10(r1)`; `mflr r0`; `stw r0,0x14(r1)`; 19 `bl`;
`stw r3,-0x5410(r13)` at `0x80052804`; `b 0x800527ec` at `0x80052834`. There is
no `mr`, no `fmr`, no load, and **no store into the outgoing parameter area at
`r1+8`** — the `0x10` frame leaves only 8 bytes there and never writes them, so
Ghidra's `param_15`/`param_16` were uninitialised stack, which is why the first
divergence the failing run named was `stack+8`. Nothing reads `r3-r10` or
`f1-f13` before defining it. The function takes no arguments.

Each of the five callees Ghidra fed `param_N` is itself `void(void)` by its own
disassembly: `zz_002a3e4_` `@0x8002a3e4` and `zz_002a638_` `@0x8002a638` define
`r3-r6` with `li`/`lis`/`lwz` before every use; `zz_00e9994_` `@0x800e9994` and
`zz_002a4d4_` `@0x8002a4d4` read only `r13`-relative state; `zz_0018b10_`
`@0x80018b10` likewise (its `int` result reaches `r3` from `r31`); `zz_00efda8_`
`@0x800efda8` is a single `bl` and reads nothing.

**The correction** is in `research/decomp/ghidra-export/chunk_0006.c`
lines 5790-5833, line count preserved (44 in, 44 out) because queue extractions
are line-pinned, with inline `/* CORPUS CORRECTION 2026-08-30: ... */`
provenance. Blast radius, measured by re-extracting every queue-pinned range in
that chunk: **1 of 149 blocks changed sha** — `auto-c0006-013:5790-5833`
(`9c66263b…` → `61ff3ed9…`); the other 148 are byte-identical. `auto-c0006-013`
is `pending` with 0 attempts, so **no `revoke-unit` was needed**. The queue's
generated prelude prototype for the unit was corrected in the same commit to
`void zz_00527d8_(void);` — exactly what `port_unit_generator.signature_of`
re-derives from the corrected block, and required because the driver concatenates
that prelude ahead of the extraction.

**Result**, same recipe, fresh cold-boot capture, K=16, 274 calls:

```text
SPINE TOTAL calls=274/274 iterations=16 DIVERGENCE: none VERDICT: BOUNDARY_GREEN
```

This is the project's first `boundary_green` spine. Read its strength honestly:
with the ABI corrected there are **zero argument slots to compare** (the ROM
passes none), and `DAT_80436190` held `00000000` at all 274 boundaries and at the
cut during the boot window, so the owned-write channel was exercised but not
varied. The assertion that carries this verdict is the **274/274 exact call
sequence** — which is also the whole of what this function observably does. A
negative control confirms the harness still discriminates: swapping the adjacent
`zz_008c2dc_`/`zz_008c344_` calls in the module reports
`call divergence at i=15 … VERDICT: FAIL`.

**How many more spines are in this class: zero.** The corpus has **68** blocks
Ghidra rendered as `do{...}while(true)`, but only **4** are nonterminating in the
ROM (backward branch *and* no `blr` — the condition `capture_spine.py sites`
screens for). Of those four, `gnt4_PPCHalt` `@0x801fea1c` is already declared
`void(void)` and is 5 instructions that read nothing; `gnt4_Reset_bl`
`@0x80204800` genuinely reads `r3` (`stw r3,0x24(r8)` at `0x80204854`) before
defining it, so its one `undefined4 param_1` is real; `FUN_80291c24`
`@0x80291c24` reads `r3` and `r4` in its first two loads, so its `(uint*, uint*)`
is real — and it is a false positive of the "no `blr`" screen anyway, having no
map size entry so only its first `0x400` bytes were decoded. `run_main_game_loop`
was the only spine with invented parameters. (Scope note: this measures the
*spine* class only. The wider "Ghidra declared parameters the ROM never reads"
class is not measured here — capstone's `regs_access()` is unsupported for PPC in
this build, so any such survey needs a hand-written read-set decoder.)

**Still uncorrected, same defect class, caller side:** `start` `@0x80003154`
(`research/decomp/ghidra-export/chunk_0000.c` line 41) is the ROM entry point and
therefore also takes no arguments, yet Ghidra gave it 8 `param_N` plus
`in_r7..in_r10`, and its line 127 call passes all 16 of them into the spine. That
block belongs to `auto-c0000-000` (also `pending`, 0 attempts) and was left alone
here to keep this correction's blast radius to the one block it proved. It will
matter at whole-program link, where the import signature must agree with the
export.

### Where the spine wasm comes from

`0x800527d8` is **not staged**. The queue's unit for it is `auto-c0006-013`
(`research/decomp/generated/finish-game-port/wasm-units.json`, index 129, tier
`compile_only`); no `c0006` unit is staged at all. Even once it lands it cannot
serve as the boundary_green target, because it bundles `zz_0052838_` — one of
the spine's own 17 loop callees — so that call would be internal and invisible
to the harness.

The boundary_green target is instead a **single-function preflight build**,
`research/decomp/spine-boundary/` (`build.sh`, driver-identical emcc flags,
verbatim extraction, export `_zz_00527d8_` only). It is evidence, never a
promoted unit: no driver lock, no driver state, nothing written under
`port-units/` or `port-units-staging/`.

## Transcript capture — `transcript_green` at scale (2026-08-31)

`capture_transcript.py` (`sites` / `capture`) is the returning-function analogue of
the spine capture, replayed by `research/decomp/oracle-harness/run-transcript.mjs`.
Its own module docstring covers what it records and what it refuses. This section
records what running it across the whole staged corpus cost and taught.

<a id="recipe-1"></a>

### Transcript capture recipe

```sh
# 1. derive the plan from the ROM + the built module (model-free, ~0.5 s)
python research/tools/dolphin-trace/capture_transcript.py sites \
  --unit auto-c0011-006 --fn zz_0079d54_ \
  --wasm research/decomp/port-units-staging/auto-c0011-006/unit.wasm \
  --out research/tools/dolphin-trace/plans/auto-c0011-006.zz_0079d54_.transcript.json

# 2. boot, capture (the scenario's `setup` runs on attach)
python research/tools/dolphin-trace/capture_oracle.py launch \
  --scenario battle-roster-0x80079410 --wait 90
python research/tools/dolphin-trace/capture_transcript.py capture \
  --plan <plan> --n 24 --scenario battle-roster-0x80079410 --max-seconds 150 \
  --wasm-rel ../../port-units-staging/auto-c0011-006/unit.wasm \
  --arena-rel ../../oracle-harness/arena-trace-empty.json \
  --out research/decomp/oracle-harness/corpora/auto-c0011-006.zz_0079d54_.transcript.jsonl

# 3. replay
node research/decomp/oracle-harness/run-transcript.mjs --capture <out>
```

**`--wasm-rel` / `--arena-rel` are not optional in practice.** Their defaults still
contain the literal placeholder `UNIT`, so a corpus written without them records a
module path that does not exist and the replay dies with ENOENT. Corpora live in
`research/decomp/oracle-harness/corpora/`, so the module is
`../../port-units-staging/<unit>/unit.wasm`.

Use `transcript_sweep.py` rather than hand-driving the loop for more than a couple
of functions: it scouts which exports actually fire before spending boots, skips
targets whose measured rate cannot reach `--min-cases`, and relaunches when the
stub drops.

### Two capture defects found and fixed by the first full sweep

1. **SDK call sites bound to no import.** 115 of the 810 staged exports were
   refused as "binds to no wasm import" because the SDK helpers are imported under
   hand-authored `gnt4_*` shim names rather than by address, and the oracle
   registry has no entry for their addresses.
   `research/decomp/data/sdk-symbol-addresses.json` (derived, self-validating —
   see its own `derivation` field) closes it. Capturable staged exports 485 -> 598.

2. **ROM globals read as zero at replay.** The corpus header points `arena` at
   `arena-trace-empty.json`, which has no segments, while `run-transcript.mjs`
   documents the port as running on "the static DOL arena". Every `DAT_`/`FLOAT_`
   therefore read back as 0 in the port while the console read the real constant,
   and any function handing a ROM constant to a callee reds falsely. Two of the
   first six divergences were exactly this: `FUN_80079b08` passes
   `FLOAT_804378f0` (**-1.0** in the DOL) and the port passed 0.0; `zz_0079d54_`
   passes `FLOAT_804378f8` (**1.0**) and the port passed 0.0. `sites` now recovers
   those addresses from the ROM (a conservative GPR constant tracker for
   `lis`/`addi` absolutes, plus r2/r13 small-data displacements) and `capture`
   snapshots each from the LIVE CONSOLE per case, byte-swapped at the width the
   console's own load used. After the fix `zz_0079d54_` replays
   **24/24 cases, 48/48 calls, TRANSCRIPT_GREEN**. Seeded globals are bytes the
   port is GIVEN, never bytes it produced, and are itemised in the header as
   `seeded_globals`.

### Operational facts this sweep added

- **The stub connection dies mid-session, and it is not our doing.** After
  30-270 s Dolphin's stub closes the TCP connection (`WinError 10054`) while
  `Dolphin.exe` keeps running. Reproduced on the base scenario with no `setup`
  block and on roster scenarios; a pad-injection-only session ran 937 stops over
  300 s cleanly while a session with **no breakpoints at all** that only polled
  memory died at 268 s. Budget each boot and relaunch; do not try to hold one.
- **`capture_oracle.py stop` does not reap orphans.** It kills only what its pid
  file tracks, so a boot whose stub died stays alive holding port 55555 — after
  which the next `launch` silently fails to bind and the next attach lands on the
  previous, wrongly-staged instance. Two orphans were found alive mid-sweep, and
  a run that overlapped them recorded several zero-case corpora that looked like
  "the function never fired". `transcript_sweep.py stop` reaps them.
- **Most staged exports never fire, by a wide margin.** Base 2v2 savestate: 5 of
  33 scouted exports fired. Roster `0x80079410`: 10 of 64. Roster `0x801a10e8`:
  18 of 62. Scout before capturing.

---

## Dispatch capture — `dispatch_green` for the ROM function-pointer class (2026-09-02)

### The premise this removes

`capture_transcript.py sites` **refuses** any function containing a `bctrl`, and says why:
emcc lowers the decompiled `(*(code *)...)()` to a `call_indirect` on the module's own
table, which no import shim can observe, so the transcript would have a hole exactly where
the interesting behaviour is. Measured over the corpus that refusal covers **1,602
functions — 14.6 %**, the single largest class with no route to any claim
(`docs/verification-status.md` §3).

Every word of that is true of a module built the ordinary way. It is not true of a module
built by the **assembly gate**, because the table a composed module dispatches on is one
the gate generated: the design's uniform dispatch ABI (V4 H3) already emitted an
address-keyed table of adapter thunks, `__gf_dispatch`, and the declared
`__gf_dispatch_miss` import. A thunk is a function the gate wrote, and a function the gate
wrote can be watched.

What was missing was the **outbound** direction — the companion let something call *into* a
ROM function by address, but nothing rewrote the ROM's own call sites to go *out* through
it. `research/tools/OGhidra/src/port_indirect_lowering.py` is that rewrite:

```c
(*(code *)(&PTR_FUN_802d65b0)[*(char *)(param_1 + 0x580)])();
```

becomes a frame build plus `__gf_dispatch_at(site, target, frameptr, classptr)`, and in the
companion's **trace** mode that entry brackets the dispatch with two declared imports,
`__gf_dispatch_enter` / `__gf_dispatch_exit`.

### What is observable at the thunk boundary, exactly

Measured on the built module, not asserted:

| Observable | How |
| --- | --- |
| the **site** | the enclosing function's GC address + a per-function ordinal, packed into the `site` word |
| the **resolved GameCube target** | the `gc_addr` the ROM's own code computed, before any lookup |
| whether it resolved **in-table or bridged** | the `resolved` flag; a bridge miss is also visible as the `__gf_dispatch_miss` import |
| the **arguments** | `arg_count` + the 16 uniform-frame slots at `argptr`, **plus a per-slot value class** the lowering records with `_Generic` — so the observer never has to assume a signature |
| the **return** | the frame's `ret_class` + return slot, and the i32 view as `__gf_dispatch_exit`'s `result` |
| an **in-table callee's own out-of-unit calls** | ordinary import shims, because the real ROM function runs |

**Not** observable there, and each of these is written into every result artifact:

- **which C function the thunk actually calls.** The table is the only authority at the
  thunk, so a wrong address-to-thunk mapping produces a self-consistent, wrong stream. This
  is the blindness the capture side exists to close (below).
- **memory writes** beyond the declared watch windows.
- a `bctrl` in code the lowering **refused** (a call whose result is used — 68 functions).
- a **bridged** callee's behaviour: the harness replays the console's recorded return and
  memory deltas, so those are inputs, not results.

### Closing the wrong-thunk blindness — the capture-side change

A transcript taken at the thunk cannot tell you the thunk resolved to the right function.
So the capture records **the address the console's own branch actually jumped to**: at a
breakpoint placed *on* the `bctrl` (which stops before the branch executes) it reads
**CTR** — or **LR** for `blrl` — through `rsp_client.read_reg`, whose register map already
had `REG_CTR = 68` and had never been used. `capture_common.Regs` gained `ctr()`, `lr()`
and `branch_target(kind)`; the value lands in every event as `resolved_target`, and
`run-dispatch.mjs` asserts the port dispatched to that address. Agreement with a second
machine is something self-consistency cannot fake.

Two further checks sit beside it, both grounded outside the companion, and all three are
recorded per artifact under `claim.wrong_thunk_defence`:

- the emitted table is **audited against `oracle-registry.json`** — derived from the DOL,
  not from the window's sources — and a contradiction fails the run before any replay;
- the module's **in-table/bridged answer** must match what that audited table contains.

And the plan itself carries a fourth, independent of all of them: it **counts the ROM's
`bctrl` instructions per function and refuses if the lowered C has a different number of
sites**. That is the machine code checking the decompiler, and it means a site binding is
never a guess.

### What the capture also has to hand the port, and why that is not circular

The ROM's function-pointer **tables** are seeded from the live console (a 0x200-byte window
at each MEM1 base the site's target expression names, itemised in the header as
`seeded_dispatch_tables`). The arena holds the DOL image, and a table the game has written
since boot would otherwise read back stale. What the port is *not* given is the **index** —
selecting the entry is the behaviour under test, and it is derived from the actor state in
the seeded pointer-argument window.

<a id="recipe-2"></a>

### Dispatch capture recipe

```sh
# 0. rebuild the unit with the lowering + companion trace (offline, model-free)
python research/tools/OGhidra/tools/build_dispatch_unit.py \
  --repo-root D:/GotYaForce --unit auto-c0011-005 \
  --out research/decomp/port-units-dispatch/auto-c0011-005

# 1. decode the function, bind its bctrls to the lowered sites (offline, no emulator)
python research/tools/dolphin-trace/capture_transcript.py dispatch-sites \
  --unit auto-c0011-005 --fn FUN_80079ab8 \
  --wasm research/decomp/port-units-dispatch/auto-c0011-005/unit.wasm \
  --sites-manifest research/decomp/port-units-dispatch/auto-c0011-005/gf_indirect_sites.json \
  --out research/tools/dolphin-trace/plans/auto-c0011-005.FUN_80079ab8.dispatch.json

# 2. boot, capture (~70 s for 40 cases incl. the roster setup), stop
python research/tools/dolphin-trace/capture_oracle.py launch \
  --scenario battle-roster-0x80079410 --wait 150
python research/tools/dolphin-trace/capture_transcript.py dispatch-capture \
  --plan research/tools/dolphin-trace/plans/auto-c0011-005.FUN_80079ab8.dispatch.json \
  --n 40 --scenario battle-roster-0x80079410 \
  --wasm-rel ../../port-units-dispatch/auto-c0011-005/unit.wasm \
  --arena-rel ../arena-trace-empty.json \
  --out research/decomp/oracle-harness/corpora/auto-c0011-005.FUN_80079ab8.dispatch.jsonl
python research/tools/dolphin-trace/capture_oracle.py stop

# 3. replay
node research/decomp/oracle-harness/run-dispatch.mjs \
  --capture research/decomp/oracle-harness/corpora/auto-c0011-005.FUN_80079ab8.dispatch.jsonl
```

`dispatch-sites` / `dispatch-capture` are **subcommands of `capture_transcript.py`**, not a
fork of it: the ROM reader, the function decoder, the in-unit closure, the field-width map,
the seed windows, the scenario plumbing and the non-vacuity discipline are the same code,
so the two standards cannot drift apart in how they read an argument or bind a call site.

### First real runs (2026-09-02)

Four functions, two units, four `pass` verdicts — and the columns matter more than the
verdict. `auto-c0011-005/FUN_80079ab8` dispatched to **four different** GameCube addresses
over 40 cases with a direct call interleaved in every one; `auto-c0050-003/zz_01a31d8_`
compared **40 argument slots**; `FUN_80079a40` and `zz_01a31a0_` reached a single target
each, which is a much weaker statement and the artifacts say so. Two of the four would be
**vacuous under `transcript_green`** — no out-of-unit call and no return value — so their
entire observable behaviour is the dispatch. Full table, limits and the mutant suite:
`docs/verification-status.md` §5.1a.

### Operational facts this capture added

- **`REG_CTR = 68` worked first time.** The stub's `p44` packet returns CTR at a `bctrl`
  breakpoint with no extra plumbing; the constant had sat unused in `rsp_client.py` since
  the file was written.
- **A dispatch capture costs one boot per function, like every other capture**: ~15 s
  relaunch + ~45 s roster setup + ~70 s for 40 cases.
- **The state byte that indexes the table does not vary much per boot.** Two of the four
  captures saw exactly one target across 40 cases on `battle-roster-*` with
  `combat:b,x,a`. Target *diversity*, not case count, is what makes a dispatch result
  worth anything — check `distinct_targets` in the capture's own stdout before replaying.
