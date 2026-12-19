// Run whole-file checks only on maintained JS/TS touched by this change.
// Always include the quality tooling itself, even on a clean checkout.
import { execFileSync, spawnSync } from 'node:child_process'
import { mkdtempSync, rmSync } from 'node:fs'
import { tmpdir } from 'node:os'
import { join, sep } from 'node:path'
import { fileURLToPath } from 'node:url'
import { parseArgs } from 'node:util'

const { values } = parseArgs({
  options: {
    staged: { type: 'boolean' },
    fix: { type: 'boolean' },
    format: { type: 'boolean' },
    base: { type: 'string', default: process.env.QUALITY_BASE || 'HEAD' },
  },
})
if ((values.staged && (values.fix || values.format)) || (values.format && values.fix)) {
  throw new Error('Choose only one of --staged, --fix or --format')
}
const biome = fileURLToPath(import.meta.resolve('@biomejs/biome/bin/biome'))

function paths(...args) {
  return execFileSync('git', args, { encoding: 'utf8', maxBuffer: 32 * 1024 * 1024 })
    .split('\0')
    .filter(Boolean)
}

const [base] = paths('rev-parse', '--verify', '--end-of-options', `${values.base}^{commit}`)
const tracked = values.staged
  ? []
  : paths('ls-files', '-z', '--cached', '--', 'scripts/quality', 'automation/quality')
const changed = paths(
  'diff',
  '-z',
  '--name-only',
  '--no-renames',
  '--diff-filter=AMT',
  ...(values.staged ? ['--cached'] : []),
  base.trim(),
  '--',
)
const newFiles = values.staged ? [] : paths('ls-files', '-z', '--others', '--exclude-standard')
const deleted = new Set(values.staged ? [] : paths('ls-files', '-z', '--deleted'))
const files = [...new Set([...tracked, ...changed, ...newFiles])].filter(
  (file) =>
    /^(?:apps|packages|scripts|automation|docs-site)\/.*\.(?:[cm]?[jt]s|[jt]sx)$/.test(file) &&
    !deleted.has(file),
)

if (files.length === 0) process.exit(0)
if (values.staged && paths('ls-files', '-z', '--cached', '--', 'biome.json').length === 0) {
  console.error('Stage biome.json with the first JS/TS lint configuration change.')
  process.exit(1)
}

const stage = values.staged ? mkdtempSync(join(tmpdir(), 'biome-index-')) : undefined
try {
  // The worktree may contain unstaged fixes. Test only bytes being committed.
  if (stage) {
    execFileSync('git', ['checkout-index', '--stdin', '-z', `--prefix=${stage}${sep}`], {
      input: `${[...files, 'biome.json'].join('\0')}\0`,
    })
  }
  for (let start = 0; start < files.length; start += 100) {
    const result = spawnSync(
      process.execPath,
      [
        biome,
        values.format ? 'format' : 'check',
        ...(values.fix || values.format ? ['--write'] : []),
        '--no-errors-on-unmatched',
        ...files.slice(start, start + 100),
      ],
      { cwd: stage, stdio: 'inherit' },
    )
    if (result.error) throw result.error
    if (result.status !== 0) process.exitCode = 1
  }
} finally {
  if (stage) rmSync(stage, { recursive: true, force: true })
}
