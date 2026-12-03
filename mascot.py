# mascot.py - the bull and bear animation.
# When someone opens a company: a 3D-looking bull charges up the screen if the price rose over the past month,
# a bear slides down the screen if it fell. It plays once (about 2.5 seconds) and never blocks clicks.
# Screen readers announce the result in words, and people who turn off motion in their settings see no animation.
import html
import time

TREND_THRESHOLD = 2.0   # % change over a month needed to count as a clear rise or fall


def mood(month_change_pct):
    """'bull', 'bear' or None (no clear trend)."""
    if month_change_pct >= TREND_THRESHOLD:
        return "bull"
    if month_change_pct <= -TREND_THRESHOLD:
        return "bear"
    return None


def animation_html(kind, company, month_change_pct):
    """The full-screen animation for 'bull' or 'bear', as HTML and CSS (no JavaScript needed)."""
    bull = kind == "bull"
    color = "#0aac23" if bull else "#dc3c3d"
    glow = "rgba(10,172,35,0.22)" if bull else "rgba(220,60,61,0.22)"
    animal = "🐂" if bull else "🐻"
    words = (f"Bull: {company} is up {month_change_pct:.1f}% this month" if bull
             else f"Bear: {company} is down {abs(month_change_pct):.1f}% this month")
    # Bull: bottom-left to top-right. Bear: top-left to bottom-right.
    start, end = (("-12vw", "82vh"), ("88vw", "-8vh")) if bull else (("-12vw", "-12vh"), ("88vw", "80vh"))
    tilt = "-18deg" if bull else "18deg"
    path = "M0,100 L100,0" if bull else "M0,0 L100,100"
    flip = "scaleX(-1)" if bull else "scaleX(1)"   # the bull emoji faces left, so flip it to run right
    # A stack of shadows gives the emoji thickness, like a 3D block, plus a soft shadow on the "floor"
    depth = ", ".join(f"{n}px {n}px 0 rgba(0,0,0,{0.55 - n * 0.04:.2f})" for n in range(1, 9))

    # A fresh name for every animation: the browser reuses the same box when you switch companies,
    # and only replays an animation whose name has changed.
    uid = str(time.time_ns())
    ghosts = "".join(f"<div class='mascot ghost' style='animation-delay:{d}s;opacity:{o}'>{animal}</div>"
                     for d, o in ((0.12, 0.35), (0.24, 0.2), (0.36, 0.1)))   # the trail behind the animal
    return f"""
<style>
.mascot-stage {{position: fixed; inset: 0; z-index: 999999; pointer-events: none;
    background: radial-gradient(circle at 50% 50%, {glow}, transparent 65%);
    animation: mascot-stage-{uid} 3s ease forwards;}}
@keyframes mascot-stage-{uid} {{0% {{opacity: 0}} 8% {{opacity: 1}} 80% {{opacity: 1}} 100% {{opacity: 0; visibility: hidden}}}}
.mascot-stage svg {{position: absolute; inset: 0; width: 100%; height: 100%;}}
.mascot-stage path {{fill: none; stroke: {color}; stroke-width: 6; stroke-linecap: round;
    vector-effect: non-scaling-stroke;
    filter: drop-shadow(0 0 12px {color});}}
.mascot-stage svg {{clip-path: inset(0 100% 0 0); animation: mascot-draw-{uid} 2.3s cubic-bezier(.3,.6,.4,1) forwards;}}
@keyframes mascot-draw-{uid} {{to {{clip-path: inset(0 0 0 0)}}}}
.mascot {{position: absolute; font-size: 10rem; line-height: 1; text-shadow: {depth};
    filter: drop-shadow(0 30px 25px rgba(0,0,0,.65));
    animation: mascot-move-{uid} 2.3s cubic-bezier(.3,.6,.4,1) forwards;}}
@keyframes mascot-move-{uid} {{
    0%   {{left: {start[0]}; top: {start[1]};
           transform: perspective(700px) rotateY(40deg) rotateZ({tilt}) scale(.55) {flip};}}
    50%  {{transform: perspective(700px) rotateY(-10deg) rotateZ({tilt}) scale(1.25) {flip};}}
    100% {{left: {end[0]}; top: {end[1]};
           transform: perspective(700px) rotateY(-35deg) rotateZ({tilt}) scale(.9) {flip};}}}}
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
  <svg viewBox="0 0 100 100" preserveAspectRatio="none" aria-hidden="true"><path d="{path}"/></svg>
  {ghosts}
  <div class="mascot" aria-hidden="true">{animal}</div>
  <div class="mascot-label">{animal} {html.escape(words)}</div>
</div>
"""
