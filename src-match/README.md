# Matched functions

See the [generated coverage report](../docs/generated-reference.md#recorded-coverage)
for current totals from [the registry](matched.json). Measure coverage by
instructions because many functions are short.

The [November 11, 2026 snapshot](../docs/port-completion.md#what-is-measured-now)
recorded **750 functions and 4,804 instructions** across 667 game functions and
83 SDK functions. That covers **0.6849%** of the 701,464-instruction census.
The Windows rig reported that all 750 registered functions and eight controls
passed with the user-supplied GG4E image and the pinned compiler fork.

## What a match establishes

The compiler produces an object for one candidate function. The comparator
checks it against the retail executable. The registry distinguishes two cases.

- With `exact_bytes: true`, the function bytes match directly.
- With `exact_bytes: false`, the comparator masks relocated operand fields
  and checks the relocations separately. For example, it checks a call against
  its expected target and a data reference against the encoded address.
  An unresolved `MATCH_UNVERIFIED` verdict does not qualify as a match.

Several C sources can produce the same instructions. A match cannot identify
the original C, authorship, compiler version or translation unit. The project
uses a fork of `mwcc-rs`. Results with that fork do not establish agreement
with the original Metrowerks compiler. Call aliases still need address bindings
at link time. See the [completion checklist](../docs/port-completion.md) for
the remaining work toward a linked and playable port.

## Layout

| Path | Contents |
| --- | --- |
| [matched.json](matched.json) | Registered functions, addresses, source paths, iteration counts, match types and a separate list of blocked attempts |
| [game/](game/) | Game functions, one source file per function |
| [sdk/](sdk/) | Dolphin SDK functions with provenance headers to review before reuse |
| [blocked/](blocked/) | Unmatched candidates retained to document blockers, excluded from verified coverage |
| [verify.py](verify.py) | Compiler and comparison runner for registered functions |
| `work/` | Untracked scratch space for controls and sweeps |

The registry maps each source file and its exported symbol `f` to a retail
entry point. See the file headers for disassembly and recovery notes.

## Verify the registry

Use the [toolchain guide](../research/tools/matching-decomp/TOOLCHAIN.md)
and a local GG4E image. Run from the repository root.

```bash
python src-match/verify.py --control
python src-match/verify.py --sweep
```

Both commands recompile registered functions. The first adds three negative
controls covering a wrong structure offset, a wrong callee and a differently
encoded comparison. Five more controls check data-relocation verdicts,
including the distinction between a wrong global and an unresolved symbol.
The second command compares results across compiler builds.

## Historical measurements

- **September 3, 2026.** The [initial spike](../docs/matching-decompilation-spike.md)
  recorded 13 hand-written matches covering 0.0061% of the instruction census.
  Eleven matched all 42 combinations of build and optimization level. Two
  signed-`char` accessors distinguished GC/1.3 from the other tested builds.
- **September 4, 2026.** The [matching loop](../docs/matching-loop.md)
  reached 405 functions. Its 392 mechanical additions used zero model calls
  and comprised 140 leaves, 134 wrappers and 118 single-`blr` functions.
- **Later that day.** The [data-relocation check](../research/tools/matching-decomp/datareloc.py)
  allowed 76 of 104 previously refused small-data accessors to match. Of
  the remaining 28, the seeder lacked support for 21 and compiler limitations
  blocked seven. The corpus reached 481 functions (444 game and 37 SDK)
  and 2,024 instructions. The recorded run passed 481 matches and eight
  controls, 489 checks in total.

That September snapshot covered 8.16% of 5,897 named functions but only
0.2885% of the instructions across 12,062 entry points. Single-`blr` matches
accounted for about 25% of those 481 functions and 5.8% of their instructions.
