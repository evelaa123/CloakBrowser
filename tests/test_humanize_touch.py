"""Unit and live Android-persona browser tests for the touch humanize layer."""

from __future__ import annotations

import os
import pytest

from cloakbrowser.human.config import HumanConfig, resolve_config
from cloakbrowser.human.touch import make_touch_point, plan_swipe, swipe_duration, tap_jitter


class TestTouchUnit:
    def test_config_defaults_and_overrides(self):
        cfg = resolve_config("default")
        assert cfg.input_mode == "auto"
        assert cfg.touch_radius_x[0] > 0
        assert cfg.touch_force[0] > 0

        forced = resolve_config("default", {"input_mode": "touch", "touch_tap_jitter_px": 2.5})
        assert forced.input_mode == "touch"
        assert forced.touch_tap_jitter_px == 2.5

    def test_make_touch_point_realistic_contact(self):
        cfg = HumanConfig()
        pt = make_touch_point(123.45, 234.56, cfg)
        assert pt["id"] == 1
        assert pt["x"] == 123.5
        assert pt["y"] == 234.6
        assert cfg.touch_radius_x[0] <= pt["radiusX"] <= cfg.touch_radius_x[1]
        assert cfg.touch_radius_y[0] <= pt["radiusY"] <= cfg.touch_radius_y[1]
        assert cfg.touch_force[0] <= pt["force"] <= cfg.touch_force[1]

    def test_plan_swipe_trajectory(self):
        cfg = HumanConfig()
        pts = plan_swipe(190, 650, 190, 250, cfg)
        assert len(pts) >= 3
        lx, ly, _ = pts[-1]
        assert lx == 190.0
        assert ly == 250.0
        assert all(dt >= 0 for _, _, dt in pts)
        # Consecutive points differ
        for (x1, y1, _), (x2, y2, _) in zip(pts, pts[1:]):
            assert abs(x2 - x1) >= 0.5 or abs(y2 - y1) >= 0.5

    def test_plan_swipe_short_distance_empty(self):
        cfg = HumanConfig()
        assert plan_swipe(100, 100, 100.2, 100.2, cfg) == []

    def test_tap_jitter(self):
        cfg = HumanConfig(touch_tap_jitter_px=2.0)
        samples = [tap_jitter(100.0, 200.0, cfg) for _ in range(20)]
        assert any(x != 100.0 or y != 200.0 for x, y in samples)
        assert all(abs(x - 100.0) <= 2.1 and abs(y - 200.0) <= 2.1 for x, y in samples)

    def test_swipe_duration_grows_with_distance(self):
        cfg = HumanConfig()
        short = sum(swipe_duration(50, cfg) for _ in range(50)) / 50
        long_ = sum(swipe_duration(500, cfg) for _ in range(50)) / 50
        assert long_ > short


@pytest.mark.skipif(
    not os.environ.get("CLOAKBROWSER_ANDROID_TEST"),
    reason="Set CLOAKBROWSER_ANDROID_TEST=1 on Linux x64 with license key to run live Android persona tests",
)
@pytest.mark.real_browser
class TestAndroidPersonaTouch:
    def test_tap_scroll_and_fill_on_android_persona(self, tmp_path):
        from cloakbrowser import launch_persistent_context

        ctx = launch_persistent_context(
            str(tmp_path / "android-profile"),
            headless=True,
            humanize=True,
            browser_version="159.0.8154.58.100",
            args=["--fingerprint-platform=android", "--fingerprint=12493"],
        )
        try:
            page = ctx.pages[0] if ctx.pages else ctx.new_page()
            import urllib.parse
            html = """
                <!doctype html>
                <html>
                <head>
                  <meta name="viewport" content="width=device-width, initial-scale=1">
                  <style>
                    body { margin: 0; font-family: sans-serif; }
                    #top-btn { width: 200px; height: 80px; margin: 20px; }
                    #name-input { width: 260px; height: 44px; margin: 20px; font-size: 16px; }
                    .spacer { height: 1800px; }
                    #bottom-btn { width: 200px; height: 80px; margin: 20px; }
                  </style>
                </head>
                <body>
                  <button id="top-btn">Tap Me</button><br>
                  <input id="name-input" type="text" placeholder="Your name">
                  <div class="spacer"></div>
                  <button id="bottom-btn">Bottom Tap</button>
                  <script>
                    window.log = { mousePointerMove: 0, wheel: 0, touchstart: 0, touchmove: 0, touchend: 0, pointers: [], clicks: [] };
                    window.addEventListener('pointermove', e => { if (e.pointerType === 'mouse') window.log.mousePointerMove++; });
                    window.addEventListener('wheel', () => window.log.wheel++);
                    window.addEventListener('touchstart', () => window.log.touchstart++, { passive: true });
                    window.addEventListener('touchmove', () => window.log.touchmove++, { passive: true });
                    window.addEventListener('touchend', () => window.log.touchend++, { passive: true });
                    document.getElementById('top-btn').addEventListener('pointerdown', e => window.log.pointers.push(e.pointerType));
                    document.getElementById('top-btn').addEventListener('click', e => window.log.clicks.push({ id: 'top', type: e.pointerType, x: e.clientX, y: e.clientY }));
                    document.getElementById('bottom-btn').addEventListener('click', e => window.log.clicks.push({ id: 'bottom', type: e.pointerType }));
                  </script>
                </body>
                </html>
                """
            page.goto("data:text/html;charset=utf-8," + urllib.parse.quote(html))

            # 1. Tap top button
            page.locator("#top-btn").click()
            # 2. Fill input (tap + type)
            page.locator("#name-input").fill("hello")
            # 3. Scroll down via swipes and tap bottom button
            page.locator("#bottom-btn").click()

            log = page.evaluate("window.log")
            val = page.locator("#name-input").input_value()
            scroll_y = page.evaluate("window.scrollY")

            assert log["mousePointerMove"] == 0, f"Expected 0 mouse pointermove events on Android, got {log['mousePointerMove']}"
            assert log["wheel"] == 0, f"Expected 0 wheel events on Android, got {log['wheel']}"
            assert log["touchstart"] >= 3
            assert log["touchend"] >= 3
            assert log["touchmove"] >= 3, "Expected swipe touchmove events during scroll"
            assert "touch" in log["pointers"]
            assert any(c["id"] == "top" and c["type"] == "touch" for c in log["clicks"])
            assert any(c["id"] == "bottom" and c["type"] == "touch" for c in log["clicks"])
            assert val == "hello"
            assert scroll_y > 500
        finally:
            ctx.close()
