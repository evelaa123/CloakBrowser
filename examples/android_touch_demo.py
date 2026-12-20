"""Android persona + humanize: live touch demo with video.

Run on Linux x64 (WSL is fine) with a license key:

    CLOAKBROWSER_LICENSE_KEY=cb_... python examples/android_touch_demo.py [out_dir]

The test page draws every finger contact (circle + swipe trail), counts the
touch / pointer / wheel / mouse events and logs taps, double taps and long
presses, so the recorded video shows exactly what humanize sends.
"""
from __future__ import annotations

import json
import os
import sys
import time
import urllib.parse
from pathlib import Path

from cloakbrowser import launch_persistent_context

OUT = Path(sys.argv[1] if len(sys.argv) > 1 else "demo_output").resolve()
OUT.mkdir(parents=True, exist_ok=True)

HTML = """<!doctype html><html><head>
<meta name="viewport" content="width=device-width, initial-scale=1">
<style>
*{box-sizing:border-box;-webkit-tap-highlight-color:transparent}
body{margin:0;font-family:sans-serif;background:#f4f6fb;color:#1c2330}
#hud{position:fixed;left:0;right:0;top:0;z-index:50;background:#1c2330;color:#cfe3ff;
  font:11px/1.35 monospace;padding:6px 8px;height:92px;overflow:hidden}
#hud b{color:#ffd166}
#log{color:#9fe0a6;white-space:pre}
main{padding:104px 14px 40px}
h2{margin:6px 0 10px;font-size:16px}
button,.zone{display:block;width:100%;border:0;border-radius:12px;font-size:18px;margin:10px 0}
button{height:64px;background:#3b82f6;color:#fff}
.zone{height:96px;background:#fff;border:2px dashed #94a3b8;display:flex;
  align-items:center;justify-content:center;text-align:center;user-select:none;-webkit-user-select:none}
input{width:100%;height:52px;font-size:18px;padding:0 12px;border:2px solid #94a3b8;border-radius:10px}
.hit{background:#bbf7d0!important;border-color:#16a34a!important}
.spacer{height:1100px;background:linear-gradient(#f4f6fb,#c7d2fe);border-radius:12px;margin:12px 0;
  display:flex;align-items:center;justify-content:center;color:#475569}
#canvas{position:fixed;inset:0;z-index:99;pointer-events:none}
</style></head><body>
<div id="hud">
 touchstart:<b id="c_ts">0</b> touchmove:<b id="c_tm">0</b> touchend:<b id="c_te">0</b>
 pointer(touch):<b id="c_pt">0</b> pointer(mouse):<b id="c_pm">0</b> wheel:<b id="c_wh">0</b>
 scrollY:<b id="c_sy">0</b><br>
 <span id="log"></span>
</div>
<canvas id="canvas"></canvas>
<main>
 <h2>1. Tap</h2><button id="tap-btn">Tap me</button>
 <h2>2. Text input</h2><input id="name" type="text" placeholder="Your name" autocomplete="off">
 <h2>3. Double tap</h2><div class="zone" id="dbl">Double-tap here</div>
 <h2>4. Long press</h2><div class="zone" id="lp">Press and hold here</div>
 <div class="spacer">scroll with a finger swipe</div>
 <h2>5. Bottom</h2><button id="bottom-btn">Bottom tap</button>
</main>
<script>
const W = window.demo = {touchstart:0,touchmove:0,touchend:0,pointerTouch:0,pointerMouse:0,wheel:0,
  clicks:[],dblclicks:0,doubleTaps:0,longPress:0,longPressMs:[],log:[]};
const $ = id => document.getElementById(id);
const cv = $('canvas'), cx = cv.getContext('2d');
function fit(){cv.width=innerWidth;cv.height=innerHeight}fit();addEventListener('resize',fit);
let circles = [], trail = [];
function say(m){W.log.push(m);$('log').textContent=W.log.slice(-4).join('\\n')}
function hud(){
 $('c_ts').textContent=W.touchstart;$('c_tm').textContent=W.touchmove;$('c_te').textContent=W.touchend;
 $('c_pt').textContent=W.pointerTouch;$('c_pm').textContent=W.pointerMouse;$('c_wh').textContent=W.wheel;
 $('c_sy').textContent=Math.round(scrollY)}
function draw(){
 cx.clearRect(0,0,cv.width,cv.height);const now=performance.now();
 circles=circles.filter(c=>now-c.t<700);
 for(const c of circles){const a=1-(now-c.t)/700;cx.beginPath();cx.arc(c.x,c.y,18+(1-a)*18,0,7);
  cx.strokeStyle='rgba(239,68,68,'+a+')';cx.lineWidth=4;cx.stroke()}
 trail=trail.filter(p=>now-p.t<900);
 for(let i=1;i<trail.length;i++){const p=trail[i-1],q=trail[i],a=1-(now-q.t)/900;
  cx.beginPath();cx.moveTo(p.x,p.y);cx.lineTo(q.x,q.y);cx.strokeStyle='rgba(234,88,12,'+a+')';
  cx.lineWidth=6;cx.lineCap='round';cx.stroke()}
 if(active){cx.beginPath();cx.arc(active.x,active.y,22,0,7);cx.fillStyle='rgba(239,68,68,.45)';cx.fill()}
 hud();requestAnimationFrame(draw)}
let active=null,lpTimer=null,lpStart=0,lastDown=0,lastTarget=null;
const held = e => e.target.closest('#lp');
addEventListener('touchstart',e=>{W.touchstart++;const t=e.touches[0];active={x:t.clientX,y:t.clientY};
 circles.push({x:t.clientX,y:t.clientY,t:performance.now()});trail=[{x:t.clientX,y:t.clientY,t:performance.now()}];
 const now=performance.now(),tgt=e.target.closest('#dbl');
 if(tgt&&lastTarget===tgt&&now-lastDown<500){W.doubleTaps++;tgt.classList.add('hit');say('DOUBLE TAP');}
 lastDown=now;lastTarget=tgt;
 if(held(e)){lpStart=now;lpTimer=setTimeout(()=>{W.longPress++;$('lp').classList.add('hit');say('LONG PRESS fired');},500)}
},{passive:true});
addEventListener('touchmove',e=>{W.touchmove++;const t=e.touches[0];active={x:t.clientX,y:t.clientY};
 if(lpTimer&&Math.hypot(t.clientX-circles.at(-1).x,t.clientY-circles.at(-1).y)>12){clearTimeout(lpTimer);lpTimer=null;lpStart=0}
 trail.push({x:t.clientX,y:t.clientY,t:performance.now()});},{passive:true});
addEventListener('touchend',e=>{W.touchend++;active=null;
 if(lpTimer){clearTimeout(lpTimer);lpTimer=null;if(lpStart){W.longPressMs.push(Math.round(performance.now()-lpStart));lpStart=0}}},{passive:true});
addEventListener('pointerdown',e=>{if(e.pointerType==='touch')W.pointerTouch++;else if(e.pointerType==='mouse')W.pointerMouse++});
addEventListener('pointermove',e=>{if(e.pointerType==='mouse')W.pointerMouse++});
addEventListener('wheel',()=>W.wheel++,{passive:true});
addEventListener('click',e=>{const id=(e.target.id||e.target.tagName);
 W.clicks.push({id,type:e.pointerType,x:Math.round(e.clientX),y:Math.round(e.clientY),tm:W.touchmove,sy:Math.round(scrollY)});say('click '+id+' ('+e.pointerType+')');
 if(e.target.id==='tap-btn')e.target.classList.add('hit')});
addEventListener('dblclick',()=>{W.dblclicks++;say('dblclick event')});
addEventListener('contextmenu',e=>{if(held(e))e.preventDefault()});
$('name').addEventListener('input',e=>say('input: '+e.target.value));
requestAnimationFrame(draw);
</script></body></html>"""


def pause(sec: float) -> None:
    time.sleep(sec)


def main() -> int:
    video_dir = OUT / "video"
    ctx = launch_persistent_context(
        str(OUT / "android-profile"),
        headless=True,
        humanize=True,
        browser_version="159.0.8154.58.100",
        args=["--fingerprint-platform=android", "--fingerprint=12493", "--window-size=384,832"],
        record_video_dir=str(video_dir),
        record_video_size={"width": 386, "height": 746},  # match the real window (386x747 on build .100 of 2026-12-20) so the video has no letterbox
    )
    page = ctx.pages[0] if ctx.pages else ctx.new_page()
    try:
        page.goto("data:text/html;charset=utf-8," + urllib.parse.quote(HTML))
        persona = page.evaluate(
            "({tp:navigator.maxTouchPoints,coarse:matchMedia('(pointer: coarse)').matches,"
            "hover:matchMedia('(hover: none)').matches,w:innerWidth,h:innerHeight,dpr:devicePixelRatio,"
            "ua:navigator.userAgent})"
        )
        pause(1.5)

        page.locator("#tap-btn").click()                      # 1. tap
        pause(1.0)
        page.locator("#name").fill("Alexander")               # 2. tap + type
        pause(1.2)
        page.locator("#dbl").dblclick()                       # 3. double tap
        pause(1.2)
        page.locator("#lp").click(delay=900)                  # 4. long press (hold 900 ms)
        pause(1.5)
        page.locator("#bottom-btn").click()                   # 5. swipe-scroll + tap
        pause(1.5)
        page.locator("#tap-btn").scroll_into_view_if_needed()  # scroll back up (finger swipe)
        pause(1.0)
        page.locator("#tap-btn").click()                      # tap again
        pause(1.5)

        demo = page.evaluate("window.demo")
        value = page.locator("#name").input_value()
        scroll_y = page.evaluate("scrollY")
    finally:
        ctx.close()

    videos = sorted(video_dir.glob("*.webm"))
    result = {"persona": persona, "demo": {k: v for k, v in demo.items() if k != "log"},
              "input_value": value, "scroll_y": scroll_y, "videos": [str(v) for v in videos]}
    (OUT / "result.json").write_text(json.dumps(result, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(result, indent=2, ensure_ascii=False))

    checks = {
        "no mouse pointer events": demo["pointerMouse"] == 0,
        "no wheel events": demo["wheel"] == 0,
        "touch events present": demo["touchstart"] >= 6 and demo["touchend"] >= 6 and demo["touchmove"] >= 3,
        "touch pointer events": demo["pointerTouch"] >= 6,
        "tap click is touch": any(c["id"] == "tap-btn" and c["type"] == "touch" for c in demo["clicks"]),
        "bottom click is touch": any(c["id"] == "bottom-btn" and c["type"] == "touch" for c in demo["clicks"]),
        "double tap seen": demo["doubleTaps"] >= 1,
        "exactly one long press": demo["longPress"] == 1,
        "no stray clicks on unnamed elements": all(c["id"] not in ("DIV", "BODY", "HTML", "MAIN") for c in demo["clicks"]),
        "scrolled back to top by swipe": scroll_y < 50 and demo["wheel"] == 0,
        "typed value": value == "Alexander",
        "video recorded": bool(videos),
    }
    for name, ok in checks.items():
        print(("PASS " if ok else "FAIL ") + name)
    return 0 if all(checks.values()) else 1


if __name__ == "__main__":
    sys.exit(main())
