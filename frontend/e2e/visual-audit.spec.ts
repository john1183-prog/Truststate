import { test, expect } from '@playwright/test';
import { mkdir } from 'node:fs/promises';

test.describe('responsive visual smoke checks', () => {
  test('desktop homepage and legal directory render without horizontal overflow', async ({ page }) => {
    await mkdir('test-results/visuals', { recursive: true });
    await page.setViewportSize({ width: 1440, height: 1000 });
    await page.goto('/');
    await expect(page.getByRole('heading', { name: /Find a home you can actually trust/i })).toBeVisible();
    await expect(page.getByRole('button', { name: 'Search', exact: true })).toBeVisible();
    const desktopWidth = await page.evaluate(() => document.documentElement.scrollWidth);
    expect(desktopWidth).toBeLessThanOrEqual(1440);
    await page.screenshot({ path: 'test-results/visuals/home-desktop.png', fullPage: true });

    await page.goto('/legal');
    await expect(page.getByRole('heading', { name: /Protect your property transaction/i })).toBeVisible();
    const legalWidth = await page.evaluate(() => document.documentElement.scrollWidth);
    expect(legalWidth).toBeLessThanOrEqual(1440);
    await page.screenshot({ path: 'test-results/visuals/legal-desktop.png', fullPage: true });
  });

  test('mobile homepage navigation and content fit a narrow viewport', async ({ page }) => {
    await mkdir('test-results/visuals', { recursive: true });
    await page.setViewportSize({ width: 390, height: 844 });
    await page.goto('/');
    await expect(page.getByRole('heading', { name: /Find a home you can actually trust/i })).toBeVisible();
    const menuButton = page.getByRole('button', { name: 'Open navigation menu' });
    await expect(menuButton).toBeVisible();
    await menuButton.click();
    await expect(page.getByRole('navigation').getByRole('link', { name: 'Browse' })).toBeVisible();
    await expect(page.getByRole('navigation').getByRole('link', { name: 'Legal Services' })).toBeVisible();
    await page.screenshot({ path: 'test-results/visuals/home-mobile-menu.png', fullPage: true });
    await page.getByRole('navigation').getByRole('link', { name: 'Legal Services' }).click();
    await expect(page).toHaveURL(/\/legal$/);
    const mobileWidth = await page.evaluate(() => document.documentElement.scrollWidth);
    expect(mobileWidth).toBeLessThanOrEqual(390);
    await page.screenshot({ path: 'test-results/visuals/legal-mobile.png', fullPage: true });
  });
});
