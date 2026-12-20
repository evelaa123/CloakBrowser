using System.Text.Json;
using Microsoft.Playwright;

namespace CloakBrowser.Human;

/// <summary>One planned touch move: position and milliseconds since the previous one.</summary>
public readonly record struct SwipePoint(double X, double Y, double Dt);

/// <summary>CDP <c>Input.TouchPoint</c>.</summary>
public readonly record struct TouchPoint(double X, double Y, int Id, double RadiusX, double RadiusY, double Force)
{
    internal Dictionary<string, object> ToCdp() => new()
    {
        ["x"] = X,
        ["y"] = Y,
        ["id"] = Id,
        ["radiusX"] = RadiusX,
        ["radiusY"] = RadiusY,
        ["force"] = Force,
    };
}

/// <summary>
/// Human-like touch input (tap, double-tap, long-press, swipe) sent through CDP
/// <c>Input.dispatchTouchEvent</c>, so Android / mobile personas produce genuine
/// <c>pointerType: "touch"</c> events without Playwright's <c>hasTouch</c> emulation
/// (which alters the persona's <c>any-pointer</c> and <c>maxTouchPoints</c>).
/// Port of cloakbrowser/human/touch.py and js/src/human/touch.ts.
/// </summary>
public static class HumanTouch
{
    private const double SwipePeakLo = 0.25;
    private const double SwipePeakHi = 0.42;

    private static double Round1(double v) => Math.Round(v, 1, MidpointRounding.AwayFromZero);
    private static double Round2(double v) => Math.Round(v, 2, MidpointRounding.AwayFromZero);

    /// <summary>Build a single CDP TouchPoint with realistic finger contact.</summary>
    public static TouchPoint MakeTouchPoint(double x, double y, HumanConfig cfg, int touchId = 1,
        double? radiusX = null, double? radiusY = null, double? force = null)
        => new(Round1(x), Round1(y), touchId,
            radiusX ?? Round1(HumanRandom.RandRange(cfg.TouchRadiusX)),
            radiusY ?? Round1(HumanRandom.RandRange(cfg.TouchRadiusY)),
            force ?? Round2(HumanRandom.RandRange(cfg.TouchForce)));

    /// <summary>Milliseconds for a finger swipe of <paramref name="dist"/> CSS pixels.</summary>
    public static double SwipeDuration(double dist, HumanConfig cfg)
    {
        var median = cfg.TouchSwipeDurationBase + cfg.TouchSwipeDurationPerBit * Math.Log2(1 + dist / 12);
        return Math.Max(HumanMouse.FrameMs * 3, HumanRandom.RandLognormal(median, cfg.TouchSwipeSpread));
    }

    /// <summary>
    /// Plan a finger swipe from (sx, sy) to (ex, ey): a slightly curved Bezier arc with an
    /// accelerate-then-decelerate velocity profile at ~60 Hz. The last point is exactly
    /// (ex, ey). Consecutive points differ by half a pixel or more.
    /// </summary>
    public static List<SwipePoint> PlanSwipe(double sx, double sy, double ex, double ey, HumanConfig cfg,
        double? duration = null)
    {
        var outList = new List<SwipePoint>();
        var dist = Math.Sqrt((ex - sx) * (ex - sx) + (ey - sy) * (ey - sy));
        if (dist < 1.0) return outList;
        var total = duration ?? SwipeDuration(dist, cfg);
        var n = (int)Math.Max(3, Math.Min(120, Math.Round(total / HumanMouse.FrameMs, MidpointRounding.AwayFromZero)));
        var start = new Point(sx, sy);
        var end = new Point(ex, ey);
        var (cp1, cp2) = HumanMouse.RandomControlPoints(start, end, 0.08);
        var curve = HumanMouse.ProgressCurve(HumanRandom.Rand(SwipePeakLo, SwipePeakHi));
        var ux = (ex - sx) / dist;
        var uy = (ey - sy) / dist;
        var amp = Math.Min(cfg.TouchSwipeWobbleMax, dist * 0.015) * HumanRandom.Rand(-1, 1);
        var waves = HumanRandom.Rand(0.5, 1.2);
        var phase = HumanRandom.Rand(0, Math.PI);
        double lx = sx, ly = sy, tPrev = 0;
        for (var i = 1; i <= n; i++)
        {
            var t = Math.Min(1.0, (i + (i < n ? HumanRandom.Rand(-0.18, 0.18) : 0)) / n);
            double x, y;
            if (i == n)
            {
                x = Round1(ex);
                y = Round1(ey);
                if (Math.Abs(x - lx) < 0.5 && Math.Abs(y - ly) < 0.5)
                {
                    if (outList.Count == 0) break;
                    var prev = outList[^1];
                    outList.RemoveAt(outList.Count - 1);
                    outList.Add(new SwipePoint(x, y, prev.Dt + (t - tPrev) * total));
                    break;
                }
            }
            else
            {
                var p = HumanMouse.Bezier(start, cp1, cp2, end, curve(t));
                var w = amp * Math.Sin(Math.PI * t) * Math.Sin(phase + 2 * Math.PI * waves * t);
                x = Round1(p.X - uy * w);
                y = Round1(p.Y + ux * w);
                if (Math.Abs(x - lx) < 0.5 && Math.Abs(y - ly) < 0.5) continue;
            }
            var dt = (t - tPrev) * total;
            tPrev = t;
            outList.Add(new SwipePoint(x, y, dt));
            lx = x;
            ly = y;
        }
        return outList;
    }

    /// <summary>Small finger micro-shift while holding a tap or between double-taps.</summary>
    public static (double X, double Y) TapJitter(double x, double y, HumanConfig cfg)
    {
        var j = cfg.TouchTapJitterPx;
        if (j <= 0) return (x, y);
        return (Round1(x + HumanRandom.Rand(-j, j)), Round1(y + HumanRandom.Rand(-j, j)));
    }

    /// <summary>Send one <c>Input.dispatchTouchEvent</c> over CDP. <paramref name="kind"/> is touchStart, touchMove, touchEnd or touchCancel.</summary>
    public static async Task DispatchTouchAsync(ICDPSession session, string kind, IEnumerable<TouchPoint> points,
        int modifiers = 0)
    {
        var args = new Dictionary<string, object>
        {
            ["type"] = kind,
            ["touchPoints"] = points.Select(p => p.ToCdp()).ToList(),
        };
        if (modifiers != 0) args["modifiers"] = modifiers;
        await session.SendAsync("Input.dispatchTouchEvent", args).ConfigureAwait(false);
    }
}
