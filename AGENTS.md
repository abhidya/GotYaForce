# GotYaForce agent guide

Use the [repository map](README.md#repository-map) to locate the browser game,
shared packages, research atlas and supporting tools. Start with the
[contributor guide](CONTRIBUTING.md) for setup and verification.

## Choose the work

- Follow the [completion checklist](docs/port-completion.md) for product and
  research priorities. Report progress from the linked registries and audits.
- Use the [cleanup plan](docs/repository-cleanup-plan.md) for consolidation.
  Run `pnpm swarm audit` for a read-only inventory and fast checks.
- Follow the [LangGraph guide](automation/README.md) for model setup, review
  and recovery. Edit the implementation under `automation/`. Keep the legacy
  script entry points working. Run `pnpm test:swarm` and `pnpm test:quality`
  after changing shared automation.

## Coordinate and verify

- Follow the [lint and documentation rules](docs/quality.md). Run `pnpm check`
  and include any required updates from `pnpm docs:generate`.
- Assign one writer per path. Include the base revision, input evidence,
  intended change, verification command and unresolved questions in each brief.
- Review the diff before applying proposals. Preserve other contributors' work.
  Leave archived prompts, generated records and fixtures intact unless explicitly scoped.
- Report the checks run, results and remaining gaps. Keep [compiled, verified,
  integrated and playable](CONTRIBUTING.md#evidence-and-promotion-terms) separate.
- Follow the [repository boundaries](CONTRIBUTING.md#legal-and-repository-boundaries).
  Keep local transcripts, secrets and machine telemetry out of Git.

## Retired infrastructure

Do not restart `finish-port --drive`. The [Windows rig archive](docs/ops/retired-windows-rig.md)
preserves the historical stop procedure, Git remote rules and verification record.
Never force-kill managed processes, hand-edit verdicts, push to OGhidra's upstream
`origin`, or bypass the supervisor with ad hoc scripts.
