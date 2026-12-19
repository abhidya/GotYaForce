# Quality checks and documentation

Use the [contributor setup](../CONTRIBUTING.md) and install [uv](https://docs.astral.sh/uv/getting-started/installation/).
Run `pnpm check` from the repository root before submitting changes. It runs the
linters, TypeScript and Python type checks, documentation checks and automation
tests. It needs no GPU. The first run installs locked tools, including Actionlint.

## Where rules apply

| Check | Coverage |
| --- | --- |
| Biome | Entire changed or new JS/TS files in apps, packages, scripts and atlas tooling. Checks the JS tools in `automation/quality` even on a clean checkout. [Exclusions](../biome.json) cover fixtures, generated directories, public assets, dependencies and vendor code. |
| Ruff | Python in `automation/`, the compatibility scripts, the batch analysis CLI, and changed top-level Python scripts. |
| Pyright | The LangGraph project, including tests. See [Python configuration](../pyproject.toml). |
| TypeScript | Workspace references and the game app. |
| Markdownlint | The hand-written guides in the [entry point list](../automation/quality/doc_links.py). Long lines and the README's HTML header are permitted. |
| Actionlint | All GitHub Actions workflows. Existing policy tests also check action SHA pins. |
| EditorConfig | Editor defaults for encoding, line endings and indentation. |

The comparison defaults to HEAD, including staged, unstaged and untracked files.
For a branch that already contains commits, set `QUALITY_BASE` to the merge base
before running checks. CI compares the pull request merge result with its base,
or a push to main with the previous tip. New branch creation has no previous tip.

```sh
QUALITY_BASE="$(git merge-base HEAD origin/main)" pnpm check
```

Use `pnpm format` for Biome and Ruff formatting, or `pnpm lint:fix` for automated
fixes including Markdownlint. These commands write files. Inspect the diff.
Neither command regenerates the reference. Historical research exports stay
outside formatting scope.

## Local Git hook

Run `pnpm lint:staged` to inspect the index. To run it on every commit, first
check for an existing hooks path and custom hooks in your Git directory.
If you have none, enable the [hook](../.githooks/pre-commit) in this checkout.

```sh
git config --local core.hooksPath .githooks
```

The hook checks staged file contents without auto-fixing or restaging them.
CI runs the broader checks independently. Branch protection is managed in GitHub.

## Repository policy

[The policy script](../automation/quality/policy.py) rejects new top-level entries
outside the allowlist, known transcript and checkpoint paths, and machine-specific
absolute paths in maintained automation. Binary files of at least 5 MiB require
a reviewed exception for both the path and Git blob ID. Matching file contents
of at least 1 MiB produce a warning. Check consumers before deduplicating any
asset. This is a filename and content heuristic, not a secrets scanner.

## Keep guides current

1. Run `pnpm swarm review-docs` to see which guides a change may affect. Add
   `--base origin/main` to include committed changes since that revision.
2. Edit the relevant guide when setup, public behavior, or an API changes.
   Keep dated evidence in its original context. Link to the
   [generated reference](generated-reference.md) for current recorded totals.
3. Run `pnpm docs:generate` whenever workspace membership, root scripts, CLI
   arguments, literal environment keys, graph edges or recorded counts change.
   The [TUNED report](../research/tuned-burndown.md) also tracks marker lines in
   `packages/` and `apps/game/src/`. Regenerate it after moving those lines.
   Review and include the regenerated Markdown with its inputs.
4. Run `pnpm docs:check` to verify the rendering and links. For atlas changes,
   also run `pnpm verify:docs` and inspect generated files.

The link check follows local Markdown pages recursively, including directory
README and index pages. It checks relative links, HTML anchors and images,
and ordinary Markdown heading targets. It also checks simple root script
examples and swarm subcommands in the maintained entry points. External URLs and site-root paths are
outside its scope. Graph modules that construct `StateGraph` should expose a
`build_<module>` factory so the generator can inspect their compiled edges.

The generator reads the recorded family audit and checks its Markdown against
its JSON. It does not rerun the write-producing audit or establish gameplay parity.
The deterministic checks cannot validate arbitrary prose.

### Optional model review

Run `pnpm swarm review-docs --model` only after reviewing the diff for private
content and [checking the model server](../automation/README.md). The reviewer
sends up to five tracked code or configuration diff excerpts and the start of each
affected hand-written guide, at most 2,500 characters per excerpt. Untracked
source files contribute paths only. The JSON output names the reviewed files.
Suggestions are advisory. The reviewer never edits documents or runs in CI.
