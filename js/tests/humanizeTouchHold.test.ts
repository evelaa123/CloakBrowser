/**
 * Live Android-persona series test: hold accuracy of a long press.
 * Ten presses with click({ delay: 900 }); the page measures touchstart -> touchend.
 * Enable with CLOAKBROWSER_ANDROID_TEST=1 on Linux x64 with a license key.
 */
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { describe, it, expect } from 'vitest';

const HTML = `<!doctype html><meta name="viewport" content="width=device-width, initial-scale=1">
<body style="margin:0">
<div id="lp" style="margin:20px;padding:30px;background:#ddd">Press and hold</div>
<script>
const W = window.__ev = { mouse: 0, wheel: 0, holds: [], clicks: [] };
let t0 = 0;
for (const n of ['pointerdown', 'pointermove', 'pointerup']) addEventListener(n, (e) => { if (e.pointerType === 'mouse') W.mouse++; }, true);
addEventListener('wheel', () => { W.wheel++; }, true);
addEventListener('touchstart', (e) => { if (e.target.closest('#lp')) t0 = performance.now(); }, { capture: true, passive: true });
addEventListener('touchend', () => { if (t0) { W.holds.push(Math.round(performance.now() - t0)); t0 = 0; } }, { capture: true, passive: true });
addEventListener('click', (e) => { W.clicks.push((e.target.id || e.target.tagName) + ':' + e.pointerType); }, true);
</script></body>`;

describe.skipIf(!process.env.CLOAKBROWSER_ANDROID_TEST)('humanize touch layer: long press hold accuracy (Android persona)', { timeout: 240_000 }, () => {
  it('holds a 900 ms long press close to the requested time', async () => {
    const { launchPersistentContext } = await import('../src/playwright.js');
    const userDataDir = fs.mkdtempSync(path.join(os.tmpdir(), 'cb-android-js-hold-'));
    const ctx = await launchPersistentContext({
      userDataDir,
      headless: true,
      humanize: true,
      browserVersion: '159.0.8154.58.100',
      args: ['--fingerprint-platform=android', '--fingerprint=12493'],
    });
    try {
      const page = ctx.pages()[0] ?? (await ctx.newPage());
      await page.goto('data:text/html;charset=utf-8,' + encodeURIComponent(HTML));
      for (let i = 0; i < 10; i++) await page.locator('#lp').click({ delay: 900 });
      const ev: any = await page.evaluate(() => JSON.parse(JSON.stringify((window as any).__ev)));
      const s: number[] = [...ev.holds].sort((a: number, b: number) => a - b);
      console.log('JS_HOLD_SERIES: ' + JSON.stringify({ holds: ev.holds, n: s.length, min: s[0], median: s[Math.floor(s.length / 2)], max: s[s.length - 1] }));
      expect(s.length).toBe(10);
      expect(s[0]).toBeGreaterThanOrEqual(850);
      expect(s[s.length - 1]).toBeLessThanOrEqual(1000);
      expect(ev.mouse).toBe(0);
      expect(ev.wheel).toBe(0);
      expect(ev.clicks.every((c: string) => c.endsWith(':touch'))).toBe(true);
    } finally {
      await ctx.close();
    }
  });
});
