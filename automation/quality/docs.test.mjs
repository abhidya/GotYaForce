import assert from 'node:assert/strict'
import { execFileSync } from 'node:child_process'
import { copyFileSync, mkdirSync, mkdtempSync, readFileSync, rmSync, writeFileSync } from 'node:fs'
import { tmpdir } from 'node:os'
import { join } from 'node:path'
import test from 'node:test'
import { check, metrics, render } from './docs.mjs'

test('TUNED scans both roots and detects drift without rewriting the report', (t) => {
  const dir = mkdtempSync(join(tmpdir(), 'tuned-'))
  t.after(() => rmSync(dir, { recursive: true, force: true }))
  for (const path of ['scripts', 'research', 'packages', 'apps/game/src'])
    mkdirSync(join(dir, path), { recursive: true })
  const script = join(dir, 'scripts/report-tuned-constants.mjs')
  const report = join(dir, 'research/tuned-burndown.md')
  copyFileSync(new URL('../../scripts/report-tuned-constants.mjs', import.meta.url), script)
  writeFileSync(join(dir, 'packages/a.ts'), '// DERIVED')
  const game = join(dir, 'apps/game/src/game.ts')
  writeFileSync(game, '// TUNED and DERIVED')
  execFileSync(process.execPath, [script])
  const before = readFileSync(report, 'utf8')
  assert.match(before, /DERIVED markers: 1/)
  assert.match(before, /TUNED markers remaining: 1/)
  writeFileSync(game, '// DERIVED')
  assert.throws(
    () => execFileSync(process.execPath, [script, '--check'], { stdio: 'pipe' }),
    /Stale TUNED/,
  )
  assert.equal(readFileSync(report, 'utf8'), before)
})

const sample = {
  registry: [
    { addr: '0x01', insns: 3 },
    { addr: '0x02', insns: 6 },
  ],
  summary: { actionSlots: 3, counts: { ported: 2, partial: 1 } },
  workspace: ['| game | apps/game |'],
  scripts: { test: 'node --test', build: 'echo 1 | cat' },
  workflows: {
    cli: ['audit'],
    config: { 'client.py': ['LLM_MODEL'] },
    graphs: {
      review: [
        ['__start__', 'read', ''],
        ['read', '__end__', 'pass'],
      ],
    },
  },
}

test('rendering is deterministic and includes all maintained input types', () => {
  const output = render(sample)
  assert.equal(
    render({ ...sample, scripts: { build: sample.scripts.build, test: sample.scripts.test } }),
    output,
  )
  for (const fragment of [
    '**2 functions**',
    '**9 instructions**',
    '| partial | 1 |',
    'apps/game',
    'pnpm swarm audit',
    'LLM_MODEL',
    'read -->|pass| Finish',
    'echo 1 \\| cat',
  ]) {
    assert.ok(output.includes(fragment), fragment)
  }
})

test('reject missing addresses, duplicate entries, invalid instruction counts and inconsistent totals', () => {
  for (const bad of [
    [],
    [{ insns: 4 }],
    [sample.registry[0], sample.registry[0]],
    [{ addr: '0x01', insns: -4 }],
  ]) {
    assert.throws(() => metrics(bad, sample.summary))
  }
  assert.throws(() => metrics(sample.registry, { ...sample.summary, actionSlots: 4 }), /totals/)
})

test('check rejects a missing or stale reference without rewriting anything', (t) => {
  const dir = mkdtempSync(join(tmpdir(), 'reference-'))
  t.after(() => rmSync(dir, { recursive: true, force: true }))
  const path = join(dir, 'reference.md')
  const expected = render(sample)
  assert.throws(() => check(path, expected), /docs:generate/)
  writeFileSync(path, expected)
  check(path, expected)
  for (const change of [
    { scripts: { test: 'different' } },
    { registry: [sample.registry[0]] },
    { summary: { actionSlots: 3, counts: { ported: 3 } } },
    { workspace: [] },
    { workflows: { ...sample.workflows, graphs: {}, cli: ['new-command'] } },
  ])
    assert.throws(() => check(path, render({ ...sample, ...change })), /stale/)
  assert.equal(readFileSync(path, 'utf8'), expected)
})
