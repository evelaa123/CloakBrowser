/**
 * Live Android-persona series test: duration of short taps (no delay option).
 * 40 taps on a button and 40 on an input; the page measures touchstart -> touchend.
 * Enable with CLOAKBROWSER_ANDROID_TEST=1 on Linux x64 with a license key.
 */
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { describe, it, expect } from 'vitest';

const HTML = `<!doctype html><meta name="viewport" content="width=device-width, initial-scale=1">
<body style="margin:0;height:3000px">
<button id="btn" style="margin:40px;padding:30px">tap</button><br>
<input id="name" style="margin:40px;padding:20px">
<script>
const W = window.__ev = { mouse: 0, wheel: 0, btn: [], name: [], clicks: [] };
let t0 = 0;
for (const n of ['pointerdown', 'pointermove', 'pointerup']) addEventListener(n, (e) => { if (e.pointerType === 'mouse') W.mouse++; }, true);
addEventListener('wheel', () => { W.wheel++; }, true);
addEventListener('touchstart', () => { t0 = performance.now(); }, { capture: true, passive: true });
addEventListener('touchend', (e) => { const id = e.target.id; if (t0 && W[id]) W[id].push(Math.round(performance.now() - t0)); t0 = 0; }, { capture: true, passive: true });
addEventListener('click', (e) => { W.clicks.push((e.target.id || e.target.tagName) + ':' + e.pointerType); }, true);
</script></body>`;

function pct(v: number[], q: number): number {
  const s = [...v].sort((a, b) => a - b);
  const k = ((s.length - 1) * q) / 100;
  const f = Math.floor(k);
  const c = Math.min(f + 1, s.length - 1);
  return s[f] + (s[c] - s[f]) * (k - f);
}

describe.skipIf(!process.env.CLOAKBROWSER_ANDROID_TEST)('humanize touch layer: short tap duration (Android persona)', { timeout: 240_000 }, () => {
  it('keeps short tap holds inside the configured ranges', async () => {
    const { launchPersistentContext } = await import('../src/playwright.js');
    const userDataDir = fs.mkdtempSync(path.join(os.tmpdir(), 'cb-android-js-taps-'));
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
      for (let i = 0; i < 40; i++) {
        await page.locator('#btn').click();
        await page.locator('#name').click();
      }
      const ev: any = await page.evaluate(() => JSON.parse(JSON.stringify((window as any).__ev)));
      const stat = (v: number[]) => ({ n: v.length, min: Math.min(...v), p25: pct(v, 25), p50: pct(v, 50), p75: pct(v, 75), max: Math.max(...v) });
      console.log('JS_TAP_SERIES: ' + JSON.stringify({ btn: stat(ev.btn), input: stat(ev.name), mouse: ev.mouse, wheel: ev.wheel }));
      expect(ev.btn.length).toBe(40);
      expect(ev.name.length).toBe(40);
      expect(Math.min(...ev.btn)).toBeGreaterThanOrEqual(50);
      expect(Math.max(...ev.btn)).toBeLessThanOrEqual(150);
      expect(Math.min(...ev.name)).toBeGreaterThanOrEqual(40);
      expect(Math.max(...ev.name)).toBeLessThanOrEqual(130);
      expect(ev.mouse).toBe(0);
      expect(ev.wheel).toBe(0);
      expect(ev.clicks.every((c: string) => c.endsWith(':touch'))).toBe(true);
    } finally {
      await ctx.close();
    }
  });
});
