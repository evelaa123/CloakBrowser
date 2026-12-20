"""cloakbrowser-human — Human-like touch input (tap, double-tap, long-press, swipe).

Sends touch events directly through CDP ``Input.dispatchTouchEvent`` so
Android / mobile personas produce genuine ``pointerType: "touch"`` events
without enabling Playwright's ``has_touch`` emulation (which alters the
persona's ``any-pointer`` and ``maxTouchPoints``).
"""

from __future__ import annotations

import math
import random
from typing import Any, Dict, List, Optional, Tuple

from .config import HumanConfig, rand, rand_lognormal, rand_range
from .mouse import FRAME_MS, Point, _bezier, _progress_curve, _random_control_points

_SWIPE_PEAK = (0.25, 0.42)


def make_touch_point(
    x: float,
    y: float,
    cfg: HumanConfig,
    touch_id: int = 1,
    *, 
    radius_x: Optional[float] = None,
    radius_y: Optional[float] = None,
    force: Optional[float] = None,
) -> Dict[str, Any]:
    """Build a single CDP ``TouchPoint`` dict with realistic finger contact."""
    rx = radius_x if radius_x is not None else round(rand_range(cfg.touch_radius_x), 1)
    ry = radius_y if radius_y is not None else round(rand_range(cfg.touch_radius_y), 1)
    f = force if force is not None else round(rand_range(cfg.touch_force), 2)
    return {
        "x": round(x, 1),
        "y": round(y, 1),
        "id": touch_id,
        "radiusX": rx,
        "radiusY": ry,
        "force": f,
    }


def swipe_duration(dist: float, cfg: HumanConfig) -> float:
    """Milliseconds for a finger swipe of ``dist`` CSS pixels."""
    median = cfg.touch_swipe_duration_base + cfg.touch_swipe_duration_per_bit * math.log2(1 + dist / 12)
    return max(FRAME_MS * 3, rand_lognormal(median, cfg.touch_swipe_spread))


def plan_swipe(
    sx: float,
    sy: float,
    ex: float,
    ey: float,
    cfg: HumanConfig,
    duration: Optional[float] = None,
) -> List[Tuple[float, float, float]]:
    """Plan a finger swipe from ``(sx, sy)`` to ``(ex, ey)``.

    Returns a list of ``(x, y, dt_ms)`` points following a slightly curved Bezier
    arc with an accelerate-then-decelerate velocity profile at ~60 Hz.
    """
    dist = math.hypot(ex - sx, ey - sy)
    if dist < 1.0:
        return []
    total = duration if duration is not None else swipe_duration(dist, cfg)
    n = int(max(3, min(120, round(total / FRAME_MS))))
    start, end = Point(sx, sy), Point(ex, ey)
    cp1, cp2 = _random_control_points(start, end, 0.15)
    curve = _progress_curve(rand(*_SWIPE_PEAK))
    ux, uy = (ex - sx) / dist, (ey - sy) / dist
    amp = min(cfg.touch_swipe_wobble_max, dist * 0.015) * rand(-1, 1)
    waves = rand(0.5, 1.2)
    phase = rand(0, math.pi)
    out: List[Tuple[float, float, float]] = []
    lx, ly = sx, sy
    t_prev = 0.0
    for i in range(1, n + 1):
        t = min(1.0, (i + (rand(-0.18, 0.18) if i < n else 0)) / n)
        if i == n:
            x, y = round(ex, 1), round(ey, 1)
            if abs(x - lx) < 0.5 and abs(y - ly) < 0.5:
                if not out:
                    break
                _, _, pdt = out.pop()
                out.append((x, y, pdt + (t - t_prev) * total))
                break
        else:
            p = _bezier(start, cp1, cp2, end, curve(t))
            w = amp * math.sin(math.pi * t) * math.sin(phase + 2 * math.pi * waves * t)
            x, y = round(p.x - uy * w, 1), round(p.y + ux * w, 1)
            if abs(x - lx) < 0.5 and abs(y - ly) < 0.5:
                continue
        dt = (t - t_prev) * total
        t_prev = t
        out.append((x, y, dt))
        lx, ly = x, y
    return out


def tap_jitter(x: float, y: float, cfg: HumanConfig) -> Tuple[float, float]:
    """Small finger micro-shift while holding a tap or between double-taps."""
    j = cfg.touch_tap_jitter_px
    if j <= 0:
        return x, y
    return round(x + rand(-j, j), 1), round(y + rand(-j, j), 1)


async def dispatch_touch(
    session: Any,
    kind: str,
    points: List[Dict[str, Any]],
    modifiers: int = 0,
) -> None:
    """Send one ``Input.dispatchTouchEvent`` over CDP."""
    params: Dict[str, Any] = {
        "type": kind,
        "touchPoints": points,
    }
    if modifiers:
        params["modifiers"] = modifiers
    await session.send("Input.dispatchTouchEvent", params)
