/**
 * Live Android-persona test for the JS touch humanize layer.
 * Enable with CLOAKBROWSER_ANDROID_TEST=1 on Linux x64 with a license key
 * (CLOAKBROWSER_LICENSE_KEY). Mirrors tests/test_humanize_touch.py.
 */
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { describe, it, expect } from 'vitest';

const HTML = `<!doctype html><meta name="viewport" content="width=device-width, initial-scale=1">
<body style="margin:0">
<button id="btn" style="margin:20px;padding:20px">Tap</button>
<input id="name" style="display:block;margin:20px;padding:10px;font-size:16px">
<div id="dbl" style="margin:20px;padding:30px;border:1px dashed">Double</div>
<div style="height:2200px"></div>
<button id="bottom" style="margin:20px;padding:20px">Bottom</button>
<script>
const W = window.__ev = { mousePointer: 0, wheel: 0, touchstart: 0, touchmove: 0, touchend: 0,
  pointerTypes: [], clicks: [], dblclick: 0 };
for (const t of ['pointerdown', 'pointermove', 'pointerup']) {
  addEventListener(t, (e) => { if (e.pointerType === 'mouse') W.mousePointer++; W.pointerTypes.push(e.pointerType); }, true);
}
addEventListener('wheel', () => { W.wheel++; }, true);
for (const t of ['touchstart', 'touchmove', 'touchend']) addEventListener(t, () => { W[t]++; }, { capture: true, passive: true });
addEventListener('click', (e) => { W.clicks.push({ id: e.target.id || e.target.tagName, type: e.pointerType }); }, true);
addEventListener('dblclick', () => { W.dblclick++; }, true);
</script></body>`;

describe.skipIf(!process.env.CLOAKBROWSER_ANDROID_TEST)('humanize touch layer (Android persona, real browser)', { timeout: 180_000 }, () => {
  it('taps, double-taps, types and swipe-scrolls with touch events only', async () => {
    const { launchPersistentContext } = await import('../src/playwright.js');
    const userDataDir = fs.mkdtempSync(path.join(os.tmpdir(), 'cb-android-js-'));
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

      const persona: any = await page.evaluate(
        "({tp: navigator.maxTouchPoints, coarse: matchMedia('(pointer: coarse)').matches})"
      );
      expect(persona.tp).toBeGreaterThan(0);
      expect(persona.coarse).toBe(true);

      await page.click('#btn');
      await page.fill('#name', 'hello');
      await page.dblclick('#dbl');
      await page.click('#bottom'); // far below the fold: must be reached by swipes

      const ev: any = await page.evaluate('window.__ev');
      const state: any = await page.evaluate(
        '({y: window.scrollY, v: document.getElementById("name").value})'
      );

      console.log('JS_TOUCH_EVENTS', JSON.stringify({ ev, state }));

      expect(ev.mousePointer).toBe(0);
      expect(ev.wheel).toBe(0);
      expect(ev.touchstart).toBeGreaterThanOrEqual(4);
      expect(ev.touchend).toBeGreaterThanOrEqual(4);
      expect(ev.touchmove).toBeGreaterThanOrEqual(3);
      expect(ev.pointerTypes).toContain('touch');
      expect(ev.clicks.length).toBeGreaterThanOrEqual(4);
      expect(ev.clicks.every((c: any) => c.type === 'touch')).toBe(true);
      expect(ev.dblclick).toBeGreaterThanOrEqual(1);
      expect(state.v).toBe('hello');
      expect(state.y).toBeGreaterThan(500);
    } finally {
      await ctx.close();
    }
  });
});
