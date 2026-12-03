# mascot.py - the bull and bear animation.
# When someone opens a company: if the price rose over the past month, a 3D-looking bull charges up a wavy green
# "stock chart" line from the bottom-left corner to the top-right. If it fell, a bear tumbles down a jagged red line
# from the top-left corner to the bottom-right. It plays once (about 2.5 seconds) and never blocks clicks.
# Screen readers announce the result in words, and people who turn off motion in their settings see no movement.
import html
import random
import time

TREND_THRESHOLD = 2.0   # % change over a month needed to count as a clear rise or fall
DURATION = 2.4          # seconds; the sound effects are the same length


def mood(month_change_pct):
    """'bull', 'bear' or None (no clear trend)."""
    if month_change_pct >= TREND_THRESHOLD:
        return "bull"
    if month_change_pct <= -TREND_THRESHOLD:
        return "bear"
    return None


def zigzag(kind, seed, steps=14):
    """Points (x, y) from 0 to 100 that wiggle like a real price chart.
    Bull: bottom-left to top-right with small dips. Bear: top-left to bottom-right with small bounces."""
    rand = random.Random(seed)            # the same company always gets the same shape
    points = []
    for i in range(steps + 1):
        x = i / steps * 100
        trend = 100 - x if kind == "bull" else x           # straight diagonal
        wiggle = 0 if i in (0, steps) else rand.uniform(-3, 3) + (5 if i % 2 else -5)   # up-down-up-down
        if kind == "bear" and i % 4 == 3:
            wiggle += 6                                    # sudden steep drops
        points.append((x, max(0, min(100, trend + wiggle))))
    return points


def animation_html(kind, company, month_change_pct, seed=0):
    """The full-screen animation for 'bull' or 'bear', as HTML and CSS (no JavaScript needed)."""
    bull = kind == "bull"
    color = "#0aac23" if bull else "#dc3c3d"
    glow = "rgba(10,172,35,0.22)" if bull else "rgba(220,60,61,0.22)"
    fill = "rgba(10,172,35,0.14)" if bull else "rgba(220,60,61,0.14)"
    animal = "🐂" if bull else "🐻"
    words = (f"Bull: {company} is up {month_change_pct:.1f}% this month" if bull
             else f"Bear: {company} is down {abs(month_change_pct):.1f}% this month")
    flip = "scaleX(-1)" if bull else "scaleX(1)"   # the bull emoji faces left, so flip it to run right
    depth = ", ".join(f"{n}px {n}px 0 rgba(0,0,0,{0.55 - n * 0.04:.2f})" for n in range(1, 9))
    uid = str(time.time_ns())   # fresh animation names, so the browser replays them when you switch companies

    points = zigzag(kind, seed)
    line = " ".join(f"{x:.1f},{y:.1f}" for x, y in points)
    area = f"0,100 {line} 100,100"   # shaded area under the line, like a price chart

    # The animal visits every point of the zigzag in turn, nodding up and down as it goes
    frames = []
    for i, (x, y) in enumerate(points):
        pct = i / (len(points) - 1) * 100
        nod = (-12 if i % 2 else 8) if bull else (14 if i % 2 else -6)
        scale = 0.6 + 0.7 * (i / (len(points) - 1)) if bull else 1.3 - 0.4 * (i / (len(points) - 1))
        frames.append(f"{pct:.1f}% {{left: calc({x:.1f}vw - 5rem); top: calc({y:.1f}vh - 5rem); "
                      f"transform: perspective(700px) rotateY({30 - i * 4}deg) rotateZ({nod}deg) scale({scale:.2f}) {flip};}}")
    move = "\n    ".join(frames)

    ghosts = "".join(f"<div class='mascot ghost' style='animation-delay:{d}s;opacity:{o}'>{animal}</div>"
                     for d, o in ((0.1, 0.35), (0.2, 0.2), (0.3, 0.1)))   # the blurry trail behind the animal
    return f"""
<style>
.mascot-stage {{position: fixed; inset: 0; z-index: 999999; pointer-events: none;
    background: radial-gradient(circle at 50% 50%, {glow}, transparent 65%);
    animation: mascot-stage-{uid} {DURATION + 0.6}s ease forwards;}}
@keyframes mascot-stage-{uid} {{0% {{opacity: 0}} 6% {{opacity: 1}} 80% {{opacity: 1}} 100% {{opacity: 0; visibility: hidden}}}}
.mascot-stage svg {{position: absolute; inset: 0; width: 100%; height: 100%;
    clip-path: inset(0 100% 0 0); animation: mascot-draw-{uid} {DURATION}s linear forwards;}}
@keyframes mascot-draw-{uid} {{to {{clip-path: inset(0 0 0 0)}}}}
.mascot-stage polyline {{fill: none; stroke: {color}; stroke-width: 5; stroke-linejoin: round; stroke-linecap: round;
    vector-effect: non-scaling-stroke; filter: drop-shadow(0 0 10px {color});}}
.mascot-stage polygon {{fill: {fill}; stroke: none;}}
.mascot {{position: absolute; font-size: 10rem; line-height: 1; text-shadow: {depth};
    filter: drop-shadow(0 30px 25px rgba(0,0,0,.65));
    animation: mascot-move-{uid} {DURATION}s linear forwards;}}
@keyframes mascot-move-{uid} {{
    {move}
}}
.mascot.ghost {{filter: blur(2px);}}
.mascot-label {{position: absolute; left: 50%; top: 50%; transform: translate(-50%, -50%);
    font-size: 2.2rem; font-weight: 800; color: #fff; background: rgba(0,0,0,.88); padding: .5rem 1.4rem;
    border-radius: 999px; border: 2px solid {color}; white-space: nowrap;
    animation: mascot-label-{uid} 2.6s ease forwards;}}
@keyframes mascot-label-{uid} {{0% {{opacity: 0; transform: translate(-50%, -50%) scale(.8)}}
    20% {{opacity: 1; transform: translate(-50%, -50%) scale(1)}} 100% {{opacity: 1}}}}
@media (prefers-reduced-motion: reduce) {{.mascot, .mascot-stage svg {{display: none}}}}
</style>
<div class="mascot-stage" role="status" aria-live="polite">
  <svg viewBox="0 0 100 100" preserveAspectRatio="none" aria-hidden="true">
    <polygon points="{area}"/><polyline points="{line}"/>
  </svg>
  {ghosts}
  <div class="mascot" aria-hidden="true">{animal}</div>
  <div class="mascot-label">{animal} {html.escape(words)}</div>
</div>
"""
