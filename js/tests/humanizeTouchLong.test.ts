/**
 * Live Android-persona test for the remaining JS touch paths:
 * long press (click with delay), drag (dragTo) and swipe back to top
 * (scrollIntoViewIfNeeded). Enable with CLOAKBROWSER_ANDROID_TEST=1 on
 * Linux x64 with a license key (CLOAKBROWSER_LICENSE_KEY).
 */
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { describe, it, expect } from 'vitest';

const HTML = `<!doctype html><meta name="viewport" content="width=device-width, initial-scale=1">
<body style="margin:0">
<div id="lp" style="margin:20px;padding:30px;background:#ddd">Press and hold</div>
<div id="src" style="margin:20px;padding:20px;background:#fcc;width:120px">Drag me</div>
<div id="dst" style="margin:20px;padding:30px;background:#cfc;width:160px">Drop here</div>
<div style="height:2200px"></div>
<button id="bottom" style="margin:20px;padding:20px">Bottom</button>
<script>
const W = window.__ev = { mousePointer: 0, wheel: 0, longPress: 0, longPressMs: [], ends: [], clicks: [] };
function who(x, y) { const el = document.elementFromPoint(x, y); return el ? (el.id || el.tagName) : '?'; }
let lpTimer = null, lpStart = 0;
for (const t of ['pointerdown', 'pointermove', 'pointerup']) {
  addEventListener(t, (e) => { if (e.pointerType === 'mouse') W.mousePointer++; }, true);
}
addEventListener('wheel', () => { W.wheel++; }, true);
addEventListener('touchstart', (e) => {
  if (e.target.closest('#lp')) { lpStart = performance.now(); lpTimer = setTimeout(() => { W.longPress++; }, 500); }
}, { capture: true, passive: true });
addEventListener('touchend', (e) => {
  if (lpTimer) { clearTimeout(lpTimer); lpTimer = null; if (lpStart) { W.longPressMs.push(Math.round(performance.now() - lpStart)); lpStart = 0; } }
  const t = e.changedTouches[0]; W.ends.push(who(t.clientX, t.clientY));
}, { capture: true, passive: true });
addEventListener('click', (e) => { W.clicks.push((e.target.id || e.target.tagName) + ':' + e.pointerType); }, true);
</script></body>`;

describe.skipIf(!process.env.CLOAKBROWSER_ANDROID_TEST)('humanize touch layer: long press, drag, swipe back (Android persona)', { timeout: 180_000 }, () => {
  it('long-presses, drags and swipes back to the top with touch events only', async () => {
    const { launchPersistentContext } = await import('../src/playwright.js');
    const userDataDir = fs.mkdtempSync(path.join(os.tmpdir(), 'cb-android-js-long-'));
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

      const t0 = Date.now();
      await page.locator('#lp').click({ delay: 900 });
      const tLong = Date.now() - t0;
      const afterLong = await page.evaluate(() => JSON.parse(JSON.stringify((window as any).__ev)));

      await page.locator('#src').dragTo(page.locator('#dst'));
      const afterDrag = await page.evaluate(() => JSON.parse(JSON.stringify((window as any).__ev)));

      await page.locator('#bottom').click();
      const yBottom: number = await page.evaluate(() => window.scrollY);

      await page.locator('#lp').scrollIntoViewIfNeeded();
      const yBack: number = await page.evaluate(() => window.scrollY);

      const ev: any = await page.evaluate(() => JSON.parse(JSON.stringify((window as any).__ev)));
      console.log('JS_LONG_EVENTS: ' + JSON.stringify({ tLong, afterLong, endsAfterDrag: afterDrag.ends, yBottom, yBack, final: ev }));

      expect(afterLong.longPress).toBe(1);
      expect(afterLong.longPressMs.length).toBe(1);
      expect(afterLong.longPressMs[0]).toBeGreaterThanOrEqual(800);
      expect(afterLong.longPressMs[0]).toBeLessThanOrEqual(1100);
      expect(afterDrag.ends).toContain('dst');
      expect(yBottom).toBeGreaterThan(500);
      expect(yBack).toBeLessThan(50);
      expect(ev.mousePointer).toBe(0);
      expect(ev.wheel).toBe(0);
      expect(ev.clicks.length).toBeGreaterThan(0);
      expect(ev.clicks.every((c: string) => c.endsWith(':touch'))).toBe(true);
    } finally {
      await ctx.close();
    }
  });
});
