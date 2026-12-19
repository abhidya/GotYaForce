import assert from 'node:assert/strict'
import { execFileSync, spawnSync } from 'node:child_process'
import { copyFileSync, mkdirSync, mkdtempSync, readFileSync, rmSync, writeFileSync } from 'node:fs'
import { tmpdir } from 'node:os'
import { dirname, join } from 'node:path'
import test from 'node:test'
import { fileURLToPath } from 'node:url'

const cli = fileURLToPath(new URL('./biome.mjs', import.meta.url))

function fixture(t) {
  const cwd = mkdtempSync(join(tmpdir(), 'quality-biome-'))
  t.after(() => rmSync(cwd, { recursive: true, force: true }))
  const env = Object.fromEntries(
    Object.entries(process.env).filter(([k]) => !k.startsWith('GIT_') && k !== 'QUALITY_BASE'),
  )
  const options = { cwd, env, encoding: 'utf8' }
  const git = (...args) => execFileSync('git', args, options).trim()
  const write = (name, text) => {
    mkdirSync(join(cwd, dirname(name)), { recursive: true })
    writeFileSync(join(cwd, name), text)
  }
  const commit = () => {
    git('add', '.')
    git(
      '-c',
      'user.name=Test',
      '-c',
      'user.email=test@example.invalid',
      '-c',
      'commit.gpgsign=false',
      'commit',
      '-qm',
      'fixture',
    )
    return git('rev-parse', 'HEAD')
  }
  function check(expected, ...args) {
    const { status, stdout, stderr } = spawnSync(process.execPath, [cli, ...args], options)
    assert.equal(status, expected, stdout + stderr)
    return stdout + stderr
  }
  git('init', '-q')
  copyFileSync(new URL('../../biome.json', import.meta.url), join(cwd, 'biome.json'))
  write('apps/game/src/legacy.ts', 'broken syntax')
  const base = commit()
  return { git, write, commit, check, base, read: (name) => readFileSync(join(cwd, name), 'utf8') }
}

test('leaves legacy files alone and checks changed, untracked and committed code', (t) => {
  const { write, check, base, commit, read } = fixture(t)
  for (const excluded of [
    'research/run.ts',
    'apps/game/public/a.js',
    'packages/p/src/generated/a.ts',
    'apps/game/src/a.generated.ts',
    'scripts/fixtures/a.js',
    'scripts/vendor/lib.js',
  ])
    write(excluded, 'broken syntax')
  check(0)
  const file = 'scripts/with spaces.mjs'
  write(file, 'export const n=1;')
  assert.match(check(1), /with spaces/)
  check(0, '--format')
  assert.equal(read(file), 'export const n = 1\n')
  write('apps/game/src/legacy.ts', 'debugger\n')
  commit()
  check(0)
  assert.match(check(1, '--base', base), /noDebugger/)
})

test('staged checks use the index and never rewrite the working copy', (t) => {
  const { git, write, check, read } = fixture(t)
  const path = 'packages/a/src/index.ts'
  write(path, 'debugger\n')
  git('add', path)
  write(path, 'export const value = 1\n')
  assert.match(check(1, '--staged'), /noDebugger/)
  check(0)
  assert.equal(read(path), 'export const value = 1\n')
})

test('quality tooling is checked even after commit', (t) => {
  const { write, check, commit } = fixture(t)
  write('scripts/quality/new.mjs', 'debugger\n')
  commit()
  assert.match(check(1), /noDebugger/)
})

test('automation tooling is checked in staged and committed snapshots', (t) => {
  const { git, write, check, commit } = fixture(t)
  const path = 'automation/quality/new.mjs'
  write(path, 'debugger\n')
  git('add', path)
  assert.match(check(1, '--staged'), /noDebugger/)
  commit()
  assert.match(check(1), /noDebugger/)
})

test('staged mode skips unrelated changes before the first config commit', (t) => {
  const { git, check, write } = fixture(t)
  git('rm', '--cached', 'biome.json')
  check(0, '--staged')
  write('scripts/new.mjs', 'debugger\n')
  git('add', 'scripts/new.mjs')
  assert.match(check(1, '--staged'), /Stage biome.json/)
})
