import { defineConfig } from '@playwright/test'
import { mkdirSync, mkdtempSync } from 'node:fs'
import { resolve } from 'node:path'
import { fileURLToPath } from 'node:url'

const root = fileURLToPath(new URL('..', import.meta.url))
const runtime = resolve(root, '.run')
mkdirSync(runtime, { recursive: true })
const scratch = mkdtempSync(resolve(runtime, 'playwright-'))
const python = resolve(root, process.platform === 'win32' ? '.venv/Scripts/python.exe' : '.venv/bin/python')
const port = 18172

export default defineConfig({
  testDir: 'tests',
  outputDir: resolve(scratch, 'test-output'),
  timeout: 60_000,
  workers: 1,
  use: { baseURL: `http://127.0.0.1:${port}`, reducedMotion: 'reduce' },
  webServer: {
    command: `"${python}" -m uvicorn main:app --app-dir backend --host 127.0.0.1 --port ${port}`,
    cwd: root,
    url: `http://127.0.0.1:${port}/health`,
    timeout: 60_000,
    env: {
      PYTHONPATH: root,
      PYTHONUTF8: '1',
      REPLAY_VIDEO: resolve(root, 'samples/drone-field-demo.mp4'),
      REPLAY_TRACKER: 'bytetrack',
      REPLAY_DEVICE: 'cpu',
      DATABASE_URL: 'sqlite:///' + resolve(scratch, 'replay.db').replaceAll('\\', '/'),
      YOLO_CONFIG_DIR: resolve(runtime, 'ultralytics'),
    },
  },
})
