import { test, expect } from '@playwright/test'
import { fileURLToPath } from 'node:url'

const screenshot = name => fileURLToPath(new URL(`../../docs/img/${name}`, import.meta.url))

test('offline plotting UI renders a real replay and exposes stored incidents', async ({ page }) => {
  await page.setViewportSize({ width: 1366, height: 768 })
  const external = []
  page.on('request', request => {
    const url = new URL(request.url())
    if (url.protocol.startsWith('http') && url.hostname !== '127.0.0.1') external.push(request.url())
  })
  await page.goto('/demo')
  await expect(page.getByRole('heading', { name: 'Replay plot' })).toBeVisible()
  await expect(page.getByText('Connected', { exact: true })).toBeVisible()
  await page.getByRole('button', { name: 'Start replay' }).click()
  await expect(page.getByText('Replay complete', { exact: true })).toBeVisible({ timeout: 30_000 })
  const high = page.getByRole('region', { name: 'Alert queue' }).getByRole('button', { name: /HIGH/ })
  await expect(high).toBeVisible()
  await high.click()
  await expect(high).toHaveAttribute('aria-pressed', 'true')
  await expect(page.getByRole('region', { name: 'Event timeline' }).locator('button').first()).toBeVisible()
  await page.screenshot({ path: screenshot('replay-1366.png'), animations: 'disabled' })

  await page.setViewportSize({ width: 1920, height: 1080 })
  await page.screenshot({ path: screenshot('replay-1920.png'), animations: 'disabled' })
  await page.setViewportSize({ width: 1024, height: 768 })
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(1024)
  await page.getByRole('button', { name: 'Incidents', exact: true }).click()
  await expect(page.getByRole('table')).toContainText('HIGH')
  const download = page.waitForEvent('download')
  await page.getByRole('link', { name: 'Export JSON' }).click()
  expect((await download).suggestedFilename()).toBe('incidents.json')
  expect(external).toEqual([])
  await page.goto('about:blank')
})
