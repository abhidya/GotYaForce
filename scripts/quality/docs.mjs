import { resolve } from 'node:path'
import { fileURLToPath } from 'node:url'
import { main } from '../../automation/quality/docs.mjs'

export * from '../../automation/quality/docs.mjs'

if (process.argv[1] && resolve(process.argv[1]) === fileURLToPath(import.meta.url))
  main(process.argv[2])
