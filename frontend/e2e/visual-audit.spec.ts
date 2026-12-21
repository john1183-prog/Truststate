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
    await page.getByRole('link', { name: 'CI Public Listing' }).first().click();
    await expect(page.getByRole('heading', { name: 'CI Public Listing' })).toBeVisible();
    await page.screenshot({ path: 'test-results/visuals/property-detail-desktop.png', fullPage: true });

    await page.goto('/legal');
    await expect(page.getByRole('heading', { name: /Protect your property transaction/i })).toBeVisible();
    const legalWidth = await page.evaluate(() => document.documentElement.scrollWidth);
    expect(legalWidth).toBeLessThanOrEqual(1440);
    await page.screenshot({ path: 'test-results/visuals/legal-desktop.png', fullPage: true });

    const suffix = Date.now();
    await page.goto('/register');
    await page.locator('#name').fill('Visual Audit Agent');
    await page.locator('#phone').fill('08012345678');
    await page.locator('#email').fill(`visual-agent-${suffix}@example.com`);
    await page.locator('#password').fill(process.env.E2E_ACCOUNT_PASSWORD!);
    await page.getByRole('button', { name: 'Create Account' }).click();
    await expect(page.getByText('Application received')).toBeVisible();
    await page.getByRole('button', { name: 'Continue to Sign In' }).click();
    await page.locator('#login-email').fill(`visual-agent-${suffix}@example.com`);
    await page.locator('#login-password').fill(process.env.E2E_ACCOUNT_PASSWORD!);
    await page.getByRole('button', { name: 'Sign In' }).click();
    await expect(page).toHaveURL(/\/agent$/);
    await expect(page.getByRole('heading', { name: 'Agent Portal' })).toBeVisible();
    await page.screenshot({ path: 'test-results/visuals/agent-dashboard-desktop.png', fullPage: true });
    await page.setViewportSize({ width: 390, height: 844 });
    expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(390);
    await page.screenshot({ path: 'test-results/visuals/agent-dashboard-mobile.png', fullPage: true });
    await page.getByRole('button', { name: 'Open navigation menu' }).click();
    await page.getByRole('button', { name: 'Sign Out' }).click();
    await page.goto('/login');
    await page.setViewportSize({ width: 1440, height: 1000 });
    await page.locator('#login-email').fill(process.env.E2E_ADMIN_EMAIL!);
    await page.locator('#login-password').fill(process.env.E2E_ADMIN_PASSWORD!);
    await page.getByRole('button', { name: 'Sign In' }).click();
    await expect(page).toHaveURL(/\/admin$/);
    await expect(page.getByText('Admin Console')).toBeVisible();
    await page.screenshot({ path: 'test-results/visuals/admin-dashboard-desktop.png', fullPage: true });
    await page.setViewportSize({ width: 390, height: 844 });
    expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(390);
    await page.screenshot({ path: 'test-results/visuals/admin-dashboard-mobile.png', fullPage: true });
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
