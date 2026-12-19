// Generate from the working tree, including files that have not been staged yet.
import { execFileSync } from 'node:child_process'
import { existsSync, readFileSync, writeFileSync } from 'node:fs'
import { join, relative, resolve, sep } from 'node:path'
import { fileURLToPath } from 'node:url'
import { markdownSummary } from '../../scripts/audit-family-state-machines.mjs'

const root = fileURLToPath(new URL('../../', import.meta.url))
const reference = 'docs/generated-reference.md'
const read = (name) => readFileSync(join(root, name), 'utf8').replaceAll('\r\n', '\n')
const json = (name) => JSON.parse(read(name))
const code = (value) => `\`${value.replaceAll('|', '\\|')}\``

function packages() {
  const options = ['--silent', '-r', 'list', '--depth', '-1', '--json']
  const envPath = process.env.npm_execpath
  const output = envPath
    ? execFileSync(process.execPath, [envPath, ...options], { cwd: root, encoding: 'utf8' })
    : execFileSync('pnpm', options, { cwd: root, encoding: 'utf8' })
  return JSON.parse(output)
    .map(({ name, path }) => {
      const dir = relative(root, path).split(sep).join('/') || '.'
      return `| ${code(name)} | [${code(dir)}](../${dir}/package.json) |`
    })
    .sort()
}

export function metrics(functions, summary) {
  const ids = new Set(functions.map((entry) => entry.addr))
  if (!ids.size || ids.size !== functions.length || ids.has(undefined))
    throw new Error('Missing or duplicate registry addresses')
  let instructions = 0
  for (const entry of functions) {
    if (!Number.isSafeInteger(entry.insns) || entry.insns <= 0)
      throw new Error('Invalid instruction count')
    instructions += entry.insns
  }
  const counts = Object.entries(summary.counts).sort()
  if (
    counts.some(([, n]) => !Number.isSafeInteger(n) || n < 0) ||
    counts.reduce((total, [, n]) => total + n, 0) !== summary.actionSlots
  )
    throw new Error('Family audit totals disagree')
  return [
    `[Registry](../src-match/matched.json) records **${ids.size} functions** and **${instructions} instructions**.`,
    '',
    `[Family audit](../research/decomp/family-state-machine-coverage.md) classifies **${summary.actionSlots} action slots**.`,
    '',
    '| Classification | Slots |',
    '| --- | ---: |',
    ...counts.map(([key, n]) => `| ${key} | ${n} |`),
  ]
}

export function render({ registry, summary, workspace, scripts, workflows }) {
  const lines = [
    '# Generated repository reference',
    '',
    'Run `pnpm docs:generate` after changing the inputs. CI compares this file with a fresh rendering.',
    '',
    '## Recorded coverage',
    '',
    ...metrics(registry, summary),
    '',
    'These are recorded counts. See the [completion checklist](port-completion.md) for validation scope and limitations.',
    '',
    '## Workspace packages',
    '',
    '| Name | Manifest directory |',
    '| --- | --- |',
    ...workspace,
    '',
    '## Workflow commands',
    '',
    'See the [workflow guide](../automation/README.md) for setup and review steps.',
    '',
    '```text',
    ...workflows.cli.map((cmd) => `pnpm swarm ${cmd}`),
    '```',
    '',
    '## Environment variables',
    '',
    'Literal keys read by the automation and batch clients. Use the linked sources for defaults.',
    '',
    '| Client | Keys |',
    '| --- | --- |',
    ...Object.entries(workflows.config).map(
      ([file, keys]) => `| [${file}](../${file}) | ${keys.map(code).join(', ')} |`,
    ),
    '',
    '## Compiled workflow graphs',
  ]
  for (const [name, edges] of Object.entries(workflows.graphs)) {
    lines.push('', `### ${name}`, '', '```mermaid', 'flowchart LR')
    for (const [from, to, label] of edges) {
      const node = (value) => ({ __start__: 'Start', __end__: 'Finish' })[value] ?? value
      lines.push(`  ${node(from)} -->${label ? `|${label}|` : ''} ${node(to)}`)
    }
    lines.push('```')
  }
  lines.push(
    '',
    '## Root scripts',
    '',
    'Use `pnpm run NAME` from the repository root. Some scripts write generated files.',
    '',
    '| Name | Script |',
    '| --- | --- |',
    ...Object.keys(scripts)
      .sort()
      .map((name) => `| ${code(name)} | ${code(scripts[name])} |`),
    '',
  )
  return lines.join('\n')
}

export function check(path, expected) {
  if (!existsSync(path) || readFileSync(path, 'utf8').replaceAll('\r\n', '\n') !== expected)
    throw new Error(`${reference} is missing or stale. Run pnpm docs:generate and review the diff.`)
}

export function main(mode) {
  if (!['--check', '--write'].includes(mode)) throw new Error('Use --write or --check')
  const audit = json('research/decomp/data/family-state-machine-coverage.json')
  if (markdownSummary(audit) !== read('research/decomp/family-state-machine-coverage.md'))
    throw new Error(
      'Family audit Markdown differs from its JSON. Review pnpm audit:family-state-machines output.',
    )
  const workflows = JSON.parse(
    execFileSync(
      'uv',
      ['run', '--locked', 'python', '-m', 'automation.quality.workflow_reference'],
      { cwd: root, encoding: 'utf8' },
    ),
  )
  const expected = render({
    registry: json('src-match/matched.json').functions,
    summary: audit.summary,
    workspace: packages(),
    scripts: json('package.json').scripts,
    workflows,
  })
  execFileSync(process.execPath, ['scripts/report-tuned-constants.mjs', mode], {
    cwd: root,
    stdio: 'inherit',
  })
  const path = join(root, reference)
  if (mode === '--write') writeFileSync(path, expected)
  else check(path, expected)
  console.log(`${reference} ${mode === '--write' ? 'updated' : 'is current'}`)
}

if (process.argv[1] && resolve(process.argv[1]) === fileURLToPath(import.meta.url))
  main(process.argv[2])
