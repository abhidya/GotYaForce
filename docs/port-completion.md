# 1:1 port completion checklist

Use [remaining work](#remaining-work-in-dependency-order) to choose a project task
and [repeatable checks](#repeatable-checks) to plan its verification. For setup, see
[CONTRIBUTING](../CONTRIBUTING.md). Repository maintenance has a separate
[consolidation plan](repository-cleanup-plan.md).

The active port route is **matching decompilation**. Keep the retired
`finish-port --drive` driver off. Earlier session prompts describe past work.
Check current evidence before carrying any of their tasks forward.

## What is measured now

The following measurements come from the November 11, 2026 snapshot. For updated
counts, see the [generated reference](generated-reference.md), the [registry](../src-match/matched.json) and the
[family audit](../research/decomp/family-state-machine-coverage.md).

- `src-match/matched.json` records **750 unique functions / 4,804 instructions**
  (667 in `game/`, 83 in `sdk/`): **0.6849%** of the recorded 701,464-instruction census.
  The Windows rig verified **750/750 functions + 8/8 controls**.
- The 405-function and 583-function snapshots in the matching research notes
  describe earlier stages.
- Family audit: **232 ported / 93 partial / 0 missing** across 325 action
  slots, 119 constructor families, 208 Borgs, and zero structural errors. These
  are implementation classifications, not a full-game parity measurement.
- The TypeScript recreation's subsystem tracker is
  [PORT-1TO1-STATUS](../research/decomp/PORT-1TO1-STATUS.md). Its historical DONE
  labels must not be summed with matching-decompilation counts.
- No full-game 1:1 result is established by the changes below.

## Sequential matching lanes

1. **Baseline verification: complete.** The original 608 entries and eight controls
   passed using the user-supplied GG4E image and existing pinned compiler.
2. **Absolute-global recovery: complete for this bounded pass.** Correct standard
   ELF IDs and halfword offsets, prove symbol+addend and actual linked bits, and
   re-enable the seeder. Added **66 functions / 642 instructions** without model
   calls. All 674 entries and eight controls pass. A repeat over the remaining
   4,537 functions of at most 128 instructions found zero extra matches:
   4,221 seeder refusals and 316 compiler/C mismatches remain.
3. **Non-rotating masks: complete for this bounded pass.** Model all 1,024
   PowerPC mask ranges, including wrapped ranges. Added **8 functions / 102
   instructions**. All 682 entries and eight controls pass. Remaining bounded
   queue: 4,198 seeder refusals and 331 compiler/C mismatches.
4. **Signed high-bit mask ordering: corrected for direct mask operands.** Restore
   signed register interpretation on the target without casting floating-point,
   unsigned, or equality comparisons. A bounded dry run recovered **zero** new
   functions; coverage is unchanged. The pinned compiler emitted identical code
   before/after the cast for the tested sign predicate, so this is a source
   interpretation correction, not a demonstrated codegen recovery.
5. **Counted-call loop: one strict shape supported.** Added `zz_0041288_`,
   **one function / 15 instructions**, after proving the current compiler supports
   this loop. All 683 functions and eight controls pass. General loop structuring
   stays refused, now correctly attributed to the seeder rather than asserting
   every loop was tested against the compiler. Remaining bounded queue:
   4,198 refusals and 330 compiler/C mismatches.
6. **Exact-entry call aliases: complete for this bounded pass.** Valid C names
   stay unchanged; invalid map names receive collision-checked `FUN_<address>`
   aliases. The retail target still independently determines the expected entry;
   comparator type/addend/name rules are unchanged. Added **62 functions / 721
   instructions**, with all 745 entries and eight controls passing. This pass left
   3,991 seeder refusals and 475 compiler/C mismatches within the 128-instruction
   bound. These aliases require explicit address bindings in a future linker;
   they do not establish a linked or playable port.
7. **Bounded mechanical permutations: complete.** A 100-function pilot found
   zero matches. The full remaining 4,466-function queue (at most 128 instructions
   each) took 10,040 compiles and 100.5 seconds, recovering **five functions / 65
   instructions**, with no model calls or harness changes. Full verification:
   750 functions plus eight controls pass. Remaining bounded queue:
   3,991 seeder refusals and 470 compiler/C mismatches.
8. **Explicit pointer flow in the five permutation matches.** Replace raw integer
   pointer parameters and the retained-register no-argument call with explicit
   pointer arguments. Retail callee paths dereference those argument values.
   All five refined sources still match; hashes retain original mechanical
   provenance plus the subsequent refinement. This adds **zero instructions**
   of coverage and does not reconstruct every callee return type or ABI.
9. **Browser priority: Acceleration Ninja action-2 displacement.** Restore the
   primary lower-only physics calls during approach and recovery, which previously
   left the ROM-owned dash stationary. Focused family and bridge regression tests
   prove displacement; [scope and browser checklist](acceleration-ninja-dash-motion.md).
   The Pages workflow now watches shared packages and build inputs so a combat-only
   merge triggers deployment. Live browser behavior still needs validation.
10. **Next: shared animation owner resolution**, using existing local reverse-
    engineering evidence. Continue visible browser slices rather than treating
    matching instruction coverage as playable completion.

The coverage denominator stays 701,464 instructions. Neither a completed lane nor
750/750 registry checks means unregistered code or gameplay is 100% complete.

## This increment

1. **Matching oracle:** verify branch relocation type and addend, and never let
   another relocation borrow a checked offset. Interior symbol targets remain
   unverified. [Negative controls and limits](matching-loop.md).
2. **Acceleration Ninja:** preserve signed action-0 yaw and action-3 turn decay,
   including float32 rounding before integer truncation. Evidence:
   `research/decomp/ghidra-export/chunk_0042.c:675-680,961-967`.
   The family selfcheck has 61 passing assertions, including 14 new cases;
   restoring the old expressions fails eight cases. Physics remains incomplete.
3. **Camera organization:** finish the existing `@gf/camera-math` separation.
   Combat imports the pure package, rendering keeps a compatibility re-export,
   and both consume one implementation rather than duplicated camera code.
   The render manifest now agrees with the committed lockfile.
4. **Clean-build repairs:** provide the stage disposal export already used by the
   game, and replace the Challenge recording-test sink's nonexistent pool JSON
   with committed generated pool data. Preserve weighted duplicate entries.
   Camera, Challenge VM, disposal, and ROM selfchecks now run in the contributor gate.

## Remaining work, in dependency order

| Work | Evidence needed | Acceptance gate |
| --- | --- | --- |
| Preserve registered matching C | All 750 entries verified on user-supplied GG4E and pinned fork | `python src-match/verify.py --control`; inspect every changed verdict, never delete failures to preserve a total |
| Recover compiler-blocked functions | Reproduce compiler diagnostics on current fork; historical queues are in [matching-loop](matching-loop.md) | Compiler regression tests, then byte-exact retail comparisons with relocation checks |
| Close Ninja physics gap | Compare `FUN_80067310` and host call timing with committed source and controlled traces | Dedicated helper/host tests; do not blindly use `integratePhysics`, which applies extra upper speed clamps |
| Close remaining action state machines | Re-run `pnpm audit:family-state-machines`, select one partial action, trace its phase/dispatch/constants | Boundary tests plus ROM selfcheck; leave unknown host behavior explicitly partial |
| Fusion activation | Existing pair data is not activation behavior; follow the trace-gated fusion design | Controlled activation/partner/control/exit traces before wiring gameplay |
| Product-level 1:1 acceptance | Original-game captures for each covered behavior and a deterministic browser run | Inputs, state effects, non-ongoing battle result, Results/next action, no unexpected fallback or missing assets |

Compiler or trace blockers are dependencies, not permission to substitute plausible
behavior. Keep `TUNED`, `PARTIAL`, and `MATCH_UNVERIFIED` distinctions intact.

## Repeatable checks

```bash
pnpm install --frozen-lockfile
python3 -m unittest discover -s research/tools/matching-decomp -p 'test_*.py'
python3 research/tools/matching-decomp/loop.py selftest
pnpm verify:contributor
pnpm test:oracle
pnpm verify:docs
pnpm selfcheck:rom
```

Synthetic oracle tests do not need a disc or compiler. The loop selftest explicitly
skips its end-to-end group without those inputs. Full browser/atlas gates also need
the complete checkout, including their tracked serving assets; a source-only sparse
checkout cannot establish asset delivery or visual parity.

## Validation for this increment

- Passed: frozen install, repo policy, TypeScript build, matching negative controls
  (52 tests), matching-loop selftest (71 checks), ROM suite, camera suite,
  Challenge VM (60 checks), disposal (3 tests), lifecycle, menu/session/title
  selfchecks, importer (9 tests), production game build, and atlas build with
  `GF_ATLAS_SKIP_MODELS=1`.
- Historical oracle fixture suite: 81 passed, 1 explicitly skipped because its
  private MEM1 captures are absent. This does not verify new matched C.
- The source-only local contributor gate stopped at absent HUD assets; subsequent
  checks ran separately. The full-checkout GitHub contributor workflow passed on
  commit `96b3707c712fbedefef038929d6636e5f54d972d` after the absolute-global lane.
  Browser smoke and visual parity remain unmeasured.
- Windows retail verification: **758 ok, 0 failed** (750 functions + eight controls).
  Independent extractor/comparator selftest passed; pinned compiler fork integrity
  passed all eight checks. No compiler modification was needed.
- Compiler SHA-256:
  `6bb0af011a5897e790e280a2caa8e439a3055cb3df55153809f1d3f2df2a5486`.
  Existing user-supplied disc read in place. No ROM, proprietary SDK, model, or
  game asset was downloaded or added by this work.

Mask expression tests prove bit selection, not every surrounding C expression.
Direct signed high-bit mask ordering now uses a target `int` cast; its meaning
relies on the target's two's-complement conversion behavior. Compound expressions
still need compiler/retail proof. The correction adds no claimed matching coverage.

Generated matched C is compiler-specific evidence, not portable-source certification.
Some declarations still reflect raw 32-bit ABI values or retained argument registers.
Those signatures need explicit reconstruction before a portable gameplay build.
