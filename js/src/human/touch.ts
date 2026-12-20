/**
 * cloakbrowser-human — Human-like touch input (tap, double-tap, long-press, swipe).
 *
 * Sends touch events directly through CDP `Input.dispatchTouchEvent` so
 * Android / mobile personas produce genuine `pointerType: "touch"` events
 * without enabling Playwright's `hasTouch` emulation (which alters the
 * persona's `any-pointer` and `maxTouchPoints`).
 *
 * Port of cloakbrowser/human/touch.py.
 */

import type { CDPSession } from 'playwright-core';
import { type HumanConfig, rand, randLognormal, randRange } from './config.js';
import { FRAME_MS, bezier, progressCurve, randomControlPoints, type Point } from './mouse.js';

const SWIPE_PEAK: [number, number] = [0.25, 0.42];

/** One planned touch move: position and ms since the previous one. */
export type SwipePoint = [x: number, y: number, dt: number];

/** CDP `Input.TouchPoint`. */
export interface TouchPoint {
  x: number;
  y: number;
  id: number;
  radiusX: number;
  radiusY: number;
  force: number;
}

const round1 = (v: number): number => Math.round(v * 10) / 10;
const round2 = (v: number): number => Math.round(v * 100) / 100;

/** Build a single CDP TouchPoint with realistic finger contact. */
export function makeTouchPoint(
  x: number,
  y: number,
  cfg: HumanConfig,
  touchId = 1,
  opts: { radiusX?: number; radiusY?: number; force?: number } = {},
): TouchPoint {
  return {
    x: round1(x),
    y: round1(y),
    id: touchId,
    radiusX: opts.radiusX ?? round1(randRange(cfg.touch_radius_x)),
    radiusY: opts.radiusY ?? round1(randRange(cfg.touch_radius_y)),
    force: opts.force ?? round2(randRange(cfg.touch_force)),
  };
}

/** Milliseconds for a finger swipe of `dist` CSS pixels. */
export function swipeDuration(dist: number, cfg: HumanConfig): number {
  const median = cfg.touch_swipe_duration_base + cfg.touch_swipe_duration_per_bit * Math.log2(1 + dist / 12);
  return Math.max(FRAME_MS * 3, randLognormal(median, cfg.touch_swipe_spread));
}

/**
 * Plan a finger swipe from (sx, sy) to (ex, ey): a slightly curved Bezier arc
 * with an accelerate-then-decelerate velocity profile at ~60 Hz. The last
 * point is exactly (ex, ey). Consecutive points differ by half a pixel or more.
 */
export function planSwipe(
  sx: number, sy: number, ex: number, ey: number, cfg: HumanConfig, duration?: number,
): SwipePoint[] {
  const dist = Math.hypot(ex - sx, ey - sy);
  if (dist < 1.0) return [];
  const total = duration ?? swipeDuration(dist, cfg);
  const n = Math.trunc(Math.max(3, Math.min(120, Math.round(total / FRAME_MS))));
  const start: Point = { x: sx, y: sy };
  const end: Point = { x: ex, y: ey };
  const [cp1, cp2] = randomControlPoints(start, end, 0.15);
  const curve = progressCurve(rand(SWIPE_PEAK[0], SWIPE_PEAK[1]));
  const ux = (ex - sx) / dist;
  const uy = (ey - sy) / dist;
  const amp = Math.min(cfg.touch_swipe_wobble_max, dist * 0.015) * rand(-1, 1);
  const waves = rand(0.5, 1.2);
  const phase = rand(0, Math.PI);
  const out: SwipePoint[] = [];
  let lx = sx;
  let ly = sy;
  let tPrev = 0;
  for (let i = 1; i <= n; i++) {
    const t = Math.min(1.0, (i + (i < n ? rand(-0.18, 0.18) : 0)) / n);
    let x: number;
    let y: number;
    if (i === n) {
      x = round1(ex);
      y = round1(ey);
      if (Math.abs(x - lx) < 0.5 && Math.abs(y - ly) < 0.5) {
        if (out.length === 0) break;
        const prev = out.pop()!;
        out.push([x, y, prev[2] + (t - tPrev) * total]);
        break;
      }
    } else {
      const p = bezier(start, cp1, cp2, end, curve(t));
      const w = amp * Math.sin(Math.PI * t) * Math.sin(phase + 2 * Math.PI * waves * t);
      x = round1(p.x - uy * w);
      y = round1(p.y + ux * w);
      if (Math.abs(x - lx) < 0.5 && Math.abs(y - ly) < 0.5) continue;
    }
    const dt = (t - tPrev) * total;
    tPrev = t;
    out.push([x, y, dt]);
    lx = x;
    ly = y;
  }
  return out;
}

/** Small finger micro-shift while holding a tap or between double-taps. */
export function tapJitter(x: number, y: number, cfg: HumanConfig): [number, number] {
  const j = cfg.touch_tap_jitter_px;
  if (j <= 0) return [x, y];
  return [round1(x + rand(-j, j)), round1(y + rand(-j, j))];
}

/** Send one `Input.dispatchTouchEvent` over CDP. */
export async function dispatchTouch(
  session: CDPSession,
  kind: 'touchStart' | 'touchMove' | 'touchEnd' | 'touchCancel',
  points: TouchPoint[],
  modifiers = 0,
): Promise<void> {
  const params: Record<string, unknown> = { type: kind, touchPoints: points };
  if (modifiers) params.modifiers = modifiers;
  await session.send('Input.dispatchTouchEvent', params as any);
}
