# inus.py - INUS, FinSight's live agent: a gold coin character with arms and legs who talks about the live trend.
import json

NAME = "INUS"

# The coin character, drawn as an SVG picture and animated with CSS: it bounces, waves, walks and talks.
AVATAR = """
<style>
.inus-wrap {display: flex; flex-direction: column; align-items: center; gap: .3rem;}
.inus {width: 150px; height: 190px; overflow: visible; animation: inus-bounce 1.6s ease-in-out infinite;}
@keyframes inus-bounce {0%, 100% {transform: translateY(0)} 50% {transform: translateY(-8px)}}
.inus .arm-r {transform-origin: 118px 92px; animation: inus-wave 1.2s ease-in-out infinite;}
@keyframes inus-wave {0%, 100% {transform: rotate(-10deg)} 50% {transform: rotate(-55deg)}}
.inus .arm-l {transform-origin: 32px 92px; animation: inus-swing 1.6s ease-in-out infinite;}
@keyframes inus-swing {0%, 100% {transform: rotate(8deg)} 50% {transform: rotate(-8deg)}}
.inus .leg-l {transform-origin: 60px 138px; animation: inus-step 0.8s ease-in-out infinite;}
.inus .leg-r {transform-origin: 90px 138px; animation: inus-step 0.8s ease-in-out infinite reverse;}
@keyframes inus-step {0%, 100% {transform: rotate(12deg)} 50% {transform: rotate(-12deg)}}
.inus .mouth {transform-origin: 75px 96px; animation: inus-talk .35s ease-in-out infinite;}
@keyframes inus-talk {0%, 100% {transform: scaleY(.4)} 50% {transform: scaleY(1.1)}}
.inus .eye {animation: inus-blink 4s infinite;}
@keyframes inus-blink {0%, 94%, 100% {transform: scaleY(1)} 96% {transform: scaleY(.1)}}
.inus .eye {transform-box: fill-box; transform-origin: center;}
.inus-name {font-weight: 800; letter-spacing: .15em; color: #f5c542;}
.inus-tag {font-size: .75rem; color: #d9d9d9;}
@media (prefers-reduced-motion: reduce) {.inus, .inus * {animation: none !important;}}
</style>
<div class="inus-wrap" aria-hidden="true">
<svg class="inus" viewBox="0 0 150 190">
  <defs>
    <radialGradient id="inus-gold" cx="40%" cy="35%" r="70%">
      <stop offset="0%" stop-color="#fff2a8"/><stop offset="45%" stop-color="#f5c542"/><stop offset="100%" stop-color="#a86b00"/>
    </radialGradient>
  </defs>
  <g class="leg-l"><line x1="60" y1="138" x2="54" y2="172" stroke="#c99300" stroke-width="7" stroke-linecap="round"/>
     <ellipse cx="50" cy="176" rx="11" ry="6" fill="#222"/></g>
  <g class="leg-r"><line x1="90" y1="138" x2="96" y2="172" stroke="#c99300" stroke-width="7" stroke-linecap="round"/>
     <ellipse cx="100" cy="176" rx="11" ry="6" fill="#222"/></g>
  <g class="arm-l"><line x1="32" y1="92" x2="10" y2="118" stroke="#c99300" stroke-width="7" stroke-linecap="round"/>
     <circle cx="8" cy="121" r="7" fill="#fff"/></g>
  <g class="arm-r"><line x1="118" y1="92" x2="140" y2="66" stroke="#c99300" stroke-width="7" stroke-linecap="round"/>
     <circle cx="142" cy="62" r="7" fill="#fff"/></g>
  <circle cx="75" cy="88" r="52" fill="#8a5a00"/>
  <circle cx="75" cy="85" r="50" fill="url(#inus-gold)"/>
  <circle cx="75" cy="85" r="41" fill="none" stroke="#c99300" stroke-width="3" stroke-dasharray="4 4"/>
  <ellipse class="eye" cx="60" cy="74" rx="6" ry="8" fill="#2b1d00"/>
  <ellipse class="eye" cx="90" cy="74" rx="6" ry="8" fill="#2b1d00"/>
  <circle cx="62" cy="71" r="2" fill="#fff"/><circle cx="92" cy="71" r="2" fill="#fff"/>
  <ellipse class="mouth" cx="75" cy="96" rx="12" ry="7" fill="#5a2a00"/>
  <text x="75" y="122" text-anchor="middle" font-size="11" font-weight="800" fill="#7a4a00" letter-spacing="2">INUS</text>
</svg>
<div class="inus-name">INUS</div>
<div class="inus-tag">your live market agent</div>
</div>
"""


def speak_html(text, uid, delay_ms=0):
    """A tiny script that reads the text out loud with the browser's built-in voice (after delay_ms)."""
    clean = text.replace("**", "").replace("#", "").replace("•", "")
    return f"""<script>/* {uid} */
setTimeout(() => {{
  if (!("speechSynthesis" in window)) return;
  speechSynthesis.cancel();
  const say = new SpeechSynthesisUtterance({json.dumps(clean)});
  say.rate = 1.0; say.pitch = 1.05;
  speechSynthesis.speak(say);
}}, {int(delay_ms)});
</script>"""


def greeting(company, symbol, month_change, today_change, outlook):
    """INUS's first message about a company: the live trend, how it's measured, the next minute, and a question."""
    trend = ("a bull trend 🐂: up" if month_change >= 2 else "a bear trend 🐻: down" if month_change <= -2
             else "a sideways trend: almost flat,")
    minute = outlook.get("minute") if outlook else None
    hour = outlook.get("hour") if outlook else None
    next_min = (f"For the **next minute** my statistics say **{minute['call']}**: a {minute['chance_up'] * 100:.0f}% "
                f"chance of a rise, likely between {minute['low']:,.2f} and {minute['high']:,.2f}."
                if minute else "I don't have minute-by-minute prices for this company right now.")
    next_hour = (f" For the **next hour**: **{hour['call']}** ({hour['chance_up'] * 100:.0f}% chance of a rise)."
                 if hour else "")
    return (f"Hi, I'm **INUS**, your live market agent. 🪙\n\n"
            f"**{company}** ({symbol}) is in {trend} {abs(month_change):.1f}% over the past month, "
            f"and {today_change:+.2f}% today.\n\n"
            f"{next_min}{next_hour}\n\n"
            f"How I measure the trend: I compare today's price with a month ago (more than 2% up is a bull trend, "
            f"more than 2% down is a bear trend), and for the next minute I count what happened next every time "
            f"this company's price moved like this before. These are statistics, not promises.\n\n"
            f"**What would you like to know?** Tap a button below: the trend in detail, the next minute, "
            f"who has been buying and selling in the last 10, 20 and 30 days, or whether it's a good time to buy.")
