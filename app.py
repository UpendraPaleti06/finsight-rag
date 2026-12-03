# app.py - FinSight web app: live dashboard for companies in ~40 countries + the AI research agent
# Run with: .venv/bin/streamlit run app.py
import base64
import html
import time

import pandas as pd
import plotly.graph_objects as go
import streamlit as st
import yfinance as yf

import ai_backend
import mascot
import inus
import investors
import mascot3d
import sounds
from companies import (ALL, COUNTRIES, company_name, country_of, flag, is_us_sec, market_status, money, price,
                       quote, search, usd_rate, watchlist, world_overview, yearly_results)
from finsight_agent import MODEL, ai_available, run_agent
from news import ago, ai_brief, big_moves, highlights, short_name, timeline
from predictor import outlook as short_outlook

st.set_page_config(page_title="FinSight", page_icon="📊", layout="wide")

# ---------- Colours (from a colour-blind-safe chart palette, dark mode) ----------
BLUE, ORANGE, RED = "#338ced", "#e76624", "#eb6263"
GRID, MUTED = "rgba(255,255,255,0.12)", "#D9D9D9"

# ---------- A little CSS for the eye-catching header and cards ----------
st.markdown(f"""
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&display=swap');
html, body, .stApp, .stMarkdown, p, h1, h2, h3, h4, label, button, input, textarea {{
       font-family: 'Inter', system-ui, sans-serif !important;}}
h3 {{font-weight: 700 !important; letter-spacing: -0.01em;}}
.news-head {{display: flex; align-items: baseline; gap: .6rem; margin: 1.6rem 0 .2rem;}}
.news-head .t {{margin: 0; font-size: 1.7rem; color: #FFFFFF; font-weight: 800; letter-spacing: -0.02em;}}
.news-head span {{color: #D9D9D9; font-size: .9rem;}}
.label {{font-size: .74rem; font-weight: 700; letter-spacing: .08em; text-transform: uppercase; color: #D9D9D9;
       margin: 1.1rem 0 .5rem;}}
.moodbar {{display: flex; gap: 2px; height: 12px; border-radius: 999px; overflow: hidden; margin: .4rem 0 .5rem;}}
.moodbar div {{height: 100%;}}
.legend {{display: flex; gap: 1.2rem; font-size: .85rem; color: #F2F2F2; flex-wrap: wrap;}}
.legend b {{font-weight: 700; color: #FFFFFF;}}
.dot {{display: inline-block; width: 9px; height: 9px; border-radius: 50%; margin-right: 6px;}}
.grid {{display: grid; grid-template-columns: repeat(auto-fit, minmax(300px, 1fr)); gap: 12px;}}
.card {{background: #141414; border: 1px solid rgba(255,255,255,0.07); border-left: 4px solid var(--edge);
       border-radius: 12px; padding: 14px 16px; transition: transform .15s ease, border-color .15s ease;}}
.card:hover {{transform: translateY(-2px); border-color: rgba(255,255,255,0.18);}}
.card.row {{padding: 10px 14px; margin-bottom: 8px;}}
.card a {{color: #FFFFFF !important; text-decoration: none !important; font-weight: 600; font-size: 1rem;
       line-height: 1.4;}}
.card.big a {{font-size: 1.06rem;}}
.card a:hover {{color: #9dc8f7 !important;}}
.meta {{color: #D9D9D9; font-size: .8rem; margin-top: 6px;}}
.chip {{display: inline-block; font-size: .68rem; font-weight: 700; padding: 2px 9px; border-radius: 999px;
       background: rgba(51,140,237,0.15); color: #9dc8f7; margin: 0 6px 6px 0; letter-spacing: .04em;
       text-transform: uppercase;}}
.hero {{padding: 1.4rem 1.6rem; border-radius: 16px; margin-bottom: 1rem;
       background: linear-gradient(120deg, #0B2A55 0%, #000000 55%, #2A1408 100%);
       border: 1px solid rgba(255,255,255,0.08);}}
.hero h1 {{margin: 0; font-size: 2.1rem;}}
.hero p {{margin: .3rem 0 0; color: #F2F2F2;}}
.flags {{margin-top: .6rem; font-size: 1.15rem; letter-spacing: 3px; opacity: .9;}}
div[data-testid="stMetric"] {{background: #141414; border: 1px solid rgba(255,255,255,0.07);
       border-radius: 14px; padding: .9rem 1rem;}}
.live, .closed {{display: inline-block; width: 9px; height: 9px; border-radius: 50%; margin-right: 6px;}}
.live {{background: #0aac23; animation: pulse 1.6s infinite;}}
.closed {{background: #6b6b6b;}}
@keyframes pulse {{0% {{opacity: 1}} 50% {{opacity: .25}} 100% {{opacity: 1}}}}
.private {{background: #141414; border: 1px solid rgba(255,255,255,0.07); border-radius: 14px; padding: 1.2rem;}}
</style>
<div class="hero">
  <h1>📊 FinSight</h1>
  <p>Live stock prices and company growth across {len(COUNTRIES)} countries, profiles of upcoming startups,
     and an AI analyst that cites its sources.</p>
  <div class="flags">{''.join(v[0] for v in COUNTRIES.values())}</div>
</div>
""", unsafe_allow_html=True)


# ---------- Data (cached, so we don't re-download on every click) ----------
@st.cache_data(ttl=300)          # stock prices: refresh at most every 5 minutes
def stock_prices(symbol, period, interval, divide):
    return yf.Ticker(symbol).history(period=period, interval=interval)["Close"] / divide


@st.cache_data(ttl=300)
def stock_summary(symbol):
    return quote(symbol)


@st.cache_data(ttl=6 * 3600)     # company results only change a few times a year
def growth_table(symbol):
    rows, currency, source = yearly_results(symbol)
    table = pd.DataFrame(rows[-10:], columns=["Year end", "Revenue", "Net income"])
    table["Revenue growth (%)"] = table["Revenue"].pct_change() * 100
    table["Fiscal year"] = table["Year end"].str[:4]
    return table, currency, source


@st.cache_data(ttl=24 * 3600)
def name_of(symbol):
    return company_name(symbol)


@st.cache_data(ttl=600)
def ai_on():
    return ai_available()


@st.cache_data(ttl=300)          # news: refresh at most every 5 minutes
def news_timeline(company):
    return timeline(company)


@st.cache_data(ttl=3600)
def find(query, country):
    return search(query, country)


@st.cache_data(ttl=900)          # world markets and currencies: refresh at most every 15 minutes
def world():
    return world_overview()


@st.cache_data(ttl=900)
def dollar(currency):
    return usd_rate(currency)


@st.cache_data(ttl=600)          # who has been trading: refresh at most every 10 minutes
def who_is_trading(symbol):
    return investors.describe(symbol)


@st.cache_data(ttl=60)           # short-term outlook: recalculated at most once a minute
def short_term(symbol, divide):
    return short_outlook(symbol, divide)


@st.cache_data(ttl=3600, show_spinner=False)
def outlook(symbol, _facts):
    """Remembered per company for an hour (the underscore tells Streamlit not to compare the long facts text)."""
    return ai_backend.ask(OUTLOOK_PROMPT + _facts)


OUTLOOK_PROMPT = (
    "Using ONLY the facts below, write a short outlook in exactly this format:\n"
    "Positive signs:\n- (3 points, each with the fact behind it)\n"
    "Risks:\n- (3 points, each with the fact behind it)\n"
    "What to watch next:\n- (2 points, for example upcoming results, currency moves or government decisions)\n"
    "Overall mood: one word (Positive, Mixed or Cautious), then one sentence why.\n"
    "Never promise what the share price will do and never say buy or sell. No markdown headings or bold.\n\nFacts:\n"
)


def split_outlook(text):
    """Split the AI's outlook into parts, so each gets its own coloured box."""
    parts, section = {"positive": [], "risks": [], "watch": [], "mood": ""}, None
    for line in text.splitlines():
        clean = line.strip().strip("*").strip()
        low = clean.lower()
        if low.startswith("positive signs"):
            section = "positive"
        elif low.startswith("risks"):
            section = "risks"
        elif low.startswith("what to watch"):
            section = "watch"
        elif low.startswith("overall mood"):
            parts["mood"], section = clean.split(":", 1)[-1].strip(), "mood"
        elif clean and section in ("positive", "risks", "watch"):
            parts[section].append(clean.lstrip("-•* ").strip())
        elif clean and section == "mood":
            parts["mood"] += " " + clean
    return parts


def strength(change):
    return "stronger" if change > 0 else "weaker"


def style(fig, height=340):
    """One consistent, quiet chart style: thin grid, no clutter, hover tooltips."""
    fig.update_layout(height=height, margin=dict(l=10, r=10, t=10, b=10), template="plotly_dark",
                      paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
                      font=dict(color="#FFFFFF"), hovermode="x unified", barcornerradius=4,
                      legend=dict(orientation="h", y=1.08, x=0, bgcolor="rgba(0,0,0,0)"))
    fig.update_xaxes(showgrid=False, color=MUTED)
    fig.update_yaxes(gridcolor=GRID, color=MUTED, zeroline=True, zerolinecolor=GRID)
    return fig


# ---------- Today's world markets and the US dollar (from Market Insights) ----------
with st.expander("🌍 Today's world markets and the US dollar", expanded=True):
    markets, currencies = world()
    if markets:
        for col, (label, level, change) in zip(st.columns(len(markets)), markets):
            col.metric(label, f"{level:,.0f}", f"{change:+.1f}% today")
    if currencies:
        st.caption("How much 1 US dollar buys, and how the dollar moved over the past year "
                   "(arrow up: the dollar got stronger).")
        for col, (label, code, rate, change) in zip(st.columns(len(currencies)), currencies):
            col.metric(f"{label.split()[0]} {code}", f"{rate:,.2f}", f"{change:+.1f}% in 1 year", delta_color="off",
                       help=f"{label.split(' ', 1)[1]}: 1 US dollar buys {rate:,.2f} {code}. "
                            f"Over the past year the dollar got {strength(change)}.")

# ---------- Pick a country, then a company (or search by name) ----------
country_col, search_col = st.columns([2, 3])
with country_col:
    options = [ALL] + sorted(COUNTRIES)   # A to Z, no country first
    country = st.selectbox("🌍 Country (type to search)", options,
                           format_func=lambda c: c if c == ALL else f"{flag(c)}  {c}")
with search_col:
    where = "any country" if country == ALL else country
    query = st.text_input(f"🔎 Search companies in {where}", placeholder="Type a company name, e.g. Toyota, Swiggy, CRED")

top, rising = watchlist(country)
picked = st.pills("🏆 World leaders" if country == ALL else f"{flag(country)} Top companies & 🚀 rising stars",
                  top + rising, default=top[0], key=f"pills-{country}",
                  format_func=lambda s: f"{'🚀 ' if s in rising else ''}{flag(country_of(s)) + ' ' if country == ALL else ''}"
                                        f"{s.split('.')[0]}")

symbol, private, name = picked or top[0], None, None
if query.strip():
    listed, private = find(query.strip(), country)
    if listed:
        choice = st.selectbox(f"Results for “{query}”", listed,
                              format_func=lambda c: f"{c['flag']}  {c['name']} · {c['symbol']}")
        symbol, name = choice["symbol"], choice["name"]
    elif not private:
        st.warning(f"No company found for “{query}” in {where}. Check the spelling, try its full name, "
                   f"or choose 🌍 All countries.")
        st.stop()

# ---------- Private / upcoming company: profile instead of stock charts ----------
if private:
    st.markdown(f"### 🚀 {private['name']}")
    img_col, text_col = st.columns([1, 4])
    if private["image"]:
        img_col.image(private["image"], width=150)
    text_col.markdown(f"<div class='private'><b>{private['short'].capitalize()}</b><br><br>{private['about']}</div>",
                      unsafe_allow_html=True)
    st.info("🔒 **Not listed on a stock exchange (yet).** This is a private company, so it has no share price and "
            "you can't buy its shares on the stock market. Private companies don't have to publish their "
            "results the way listed ones do. When it lists (an IPO), FinSight will show its live price here.")
    st.markdown(f"Source: [Wikipedia]({private['url']}) · *Did you mean a different company? Try its full name.*")
    st.stop()

name = name or name_of(symbol)
home = country_of(symbol)

# ---------- Bull or bear: a short animation with sound when a company is opened (once per company) ----------
@st.cache_resource
def mascot_sound(kind):
    """The sound as text the browser can play directly (a 'data URL'), made once and reused."""
    data = sounds.bull() if kind == "bull" else sounds.bear()
    return "data:audio/wav;base64," + base64.b64encode(data).decode()


sound_on = st.toggle("🔊 Bull and bear sounds", value=True, key="sound_on",
                     help="A bull sound plays when a company's price rose this month, a bear sound when it fell.")
if st.session_state.get("mascot_shown") != symbol:
    st.session_state["mascot_shown"] = symbol
    try:
        month = stock_prices(symbol, "1mo", "1d", stock_summary(symbol)["divide"]).dropna()
        month_change = (month.iloc[-1] / month.iloc[0] - 1) * 100
        kind = mascot.mood(month_change)
        if kind:
            # The 3D animation (and its sound) runs as a small script in the visitor's browser.
            # The time number makes each script new, so it plays again for the next company.
            st.html(mascot3d.animation_html(kind, short_name(name), month_change, seed=symbol,
                                            sound_url=mascot_sound(kind) if sound_on else "",
                                            uid=str(time.time_ns())), unsafe_allow_javascript=True)
    except Exception:
        pass   # the animation is a nice extra; never let it break the page

dashboard_tab, agent_tab = st.tabs(["📈 Live dashboard", "🤖 Ask FinSight"])

# ---------- Tab 1: the dashboard ----------
with dashboard_tab:

    # ---------- INUS: the live agent (a talking gold coin) ----------
    INUS_PERSONA = ("You are INUS, FinSight's friendly live market agent, a talking gold coin. Talk like a helpful "
                    "person, short and clear, in plain English. Use ONLY the live facts below and well-known general "
                    "knowledge; never invent numbers. Never promise what a price will do and never tell anyone to buy "
                    "or sell: explain trends, risks and what to watch instead. End with one short follow-up question.")

    def month_change_of(sym):
        """Price change over the past month, the same way everywhere (greeting, buttons, animation)."""
        q = stock_summary(sym)
        month = stock_prices(sym, "1mo", "1d", q["divide"]).dropna()
        return (month.iloc[-1] / month.iloc[0] - 1) * 100

    INUS_CHOICES = {"trend": "📈 The trend in detail", "minute": "⏱️ The next minute",
                    "buyers": "🏦 Who's buying (10/20/30 days)", "buy": "💰 Is it a good time to buy?"}

    def inus_quick_answer(choice):
        """Answers for the four buttons, built straight from live data (fast, and no made-up numbers)."""
        q = stock_summary(symbol)
        o = short_term(symbol, q["divide"])
        prices = stock_prices(symbol, "1y", "1d", q["divide"]).dropna()
        change = lambda days: (prices.iloc[-1] / prices.iloc[-days - 1] - 1) * 100 if len(prices) > days else None
        month = month_change_of(symbol)
        today = (q["price"] / q["previous"] - 1) * 100
        if choice == "trend":
            parts = [f"Here's the trend for **{short_name(name)}**, from short to long:"]
            for label, days in (("Today", None), ("Past week", 5), ("Past month", "month"), ("Past 3 months", 63), ("Past year", 250)):
                value = today if days is None else month if days == "month" else change(days)
                if value is not None:
                    arrow = "🟢 up" if value > 0.5 else "🔴 down" if value < -0.5 else "⚪ flat"
                    parts.append(f"- **{label}:** {arrow} {value:+.1f}%")
            day = o.get("day")
            if day:
                parts.append(f"\nFor the **next trading day** my statistics say **{day['call']}** "
                             f"({day['chance_up'] * 100:.0f}% chance of a rise), based on {day['data_used']}.")
            parts.append("\nWhen the short and long trends point the same way, the trend is stronger. "
                         "When they disagree, the trend may be turning.")
            return "\n".join(parts)
        if choice == "minute":
            market_open, now, _ = market_status(symbol)
            parts = [("🟢 The market is **open**, so prices are moving right now." if market_open else
                      "⚪ The market is **closed** right now, so this applies when trading starts again.")]
            for key, label in (("minute", "Next minute"), ("hour", "Next hour"), ("day", "Next trading day")):
                r = o.get(key)
                if r:
                    word = {"Rise": "▲ Rise", "Drop": "▼ Drop", "Steady": "● Steady"}[r["call"]]
                    parts.append(f"- **{label}: {word}** · {r['chance_up'] * 100:.0f}% chance of a rise · likely "
                                 f"{r['low']:,.2f} to {r['high']:,.2f} · tested right {r['accuracy'] * 100:.0f}% of the time")
            parts.append("\nSteady means it's too close to call. Nobody can truly predict the next minute; "
                         "50% is a coin toss, so treat this as a weather forecast, not a promise.")
            return "\n".join(parts)
        if choice == "buyers":
            return who_is_trading(symbol).replace("Who has been trading", "Here's who has been trading")
        lows = prices.min()
        drop = (prices / prices.cummax() - 1).min() * 100
        trend_word = "rising" if month > 2 else "falling" if month < -2 else "flat"
        return (f"I can't tell you to buy or sell, and nobody can promise where a share price goes. "
                f"But here's what to think about for **{short_name(name)}**:\n"
                f"- **Trend:** the price has been {trend_word} over the past month ({month:+.1f}%).\n"
                f"- **Risk:** in the past year its biggest fall from a high was {drop:.1f}%. Could you handle that?\n"
                f"- **Who's trading:** tap 🏦 to see if buyers or sellers have been in control.\n"
                f"- **Your plan:** only invest money you won't need soon, and don't put everything into one company.\n\n"
                f"**Are you thinking short-term (days or weeks) or long-term (years)?** Tell me, and I'll explain "
                f"what matters for that.")

    @st.fragment
    def inus_panel():
        chats = st.session_state.setdefault("inus_chats", {})
        if symbol not in chats:
            try:
                q = stock_summary(symbol)
                month_change, today = month_change_of(symbol), (q["price"] / q["previous"] - 1) * 100
                outlook_now = short_term(symbol, q["divide"])
            except Exception:
                month_change, today, outlook_now = 0.0, 0.0, None
            first = inus.greeting(short_name(name), symbol, month_change, today, outlook_now)
            chats[symbol] = [("assistant", first)]
            # speak after the bull/bear animation has finished
            st.session_state["inus_say"] = (first, 9000 if mascot.mood(month_change) else 800)
        messages = chats[symbol]

        with st.container(border=True, key="inus_box"):
            left, right = st.columns([1, 4])
            with left:
                st.markdown(inus.AVATAR, unsafe_allow_html=True)
                st.toggle("🗣️ Speak out loud", value=True, key="inus_voice")
            with right:
                st.markdown(f"### 🪙 INUS · live agent for {html.escape(short_name(name))}")
                history = st.container(height=430)
                for role, text in messages:
                    with history.chat_message(role, avatar="🪙" if role == "assistant" else "🙂"):
                        st.markdown(text)
                clicked = None
                for col, (key, label) in zip(st.columns(len(INUS_CHOICES)), INUS_CHOICES.items()):
                    if col.button(label, key=f"inus-{key}", width="stretch"):
                        clicked = key
                with st.form("inus_form", clear_on_submit=True, border=False):
                    c1, c2 = st.columns([6, 1])
                    typed = c1.text_input("Ask INUS anything", label_visibility="collapsed",
                                          placeholder=f"Ask INUS anything about {short_name(name)}…")
                    sent = c2.form_submit_button("Send", width="stretch")

        question = INUS_CHOICES[clicked] if clicked else (typed.strip() if sent and typed.strip() else None)
        if question:
            messages.append(("user", question))
            with st.spinner("INUS is checking the live data…"):
                try:
                    if clicked:
                        answer = inus_quick_answer(clicked)
                    elif ai_on():
                        facts = "\n\n".join(inus_quick_answer(k) for k in ("trend", "minute", "buyers"))
                        talk = [{"role": "system", "content": INUS_PERSONA + f"\n\nLive facts about {name} ({symbol}):\n" + facts}]
                        talk += [{"role": r, "content": t} for r, t in messages[-8:]]
                        answer = ai_backend.chat(talk)[1] or "Sorry, I couldn't think of an answer. Please ask again."
                    else:
                        answer = "My AI brain is resting right now, but the four buttons above still work."
                except Exception:
                    answer = "Sorry, I couldn't get the live data just now. Please try again in a minute."
            messages.append(("assistant", answer))
            st.session_state["inus_say"] = (answer, 0)
            st.rerun(scope="fragment")

        said = st.session_state.pop("inus_say", None)
        if said and st.session_state.get("inus_voice", True):
            st.html(inus.speak_html(said[0], uid=str(time.time_ns()), delay_ms=said[1]), unsafe_allow_javascript=True)

    inus_panel()

    @st.fragment(run_every="5m")  # this part of the page refreshes itself every 5 minutes
    def live_stock():
        market_open, now, _ = market_status(symbol)
        try:
            s = stock_summary(symbol)
        except Exception:
            st.error("Couldn't load the stock price right now. Please try again in a minute.")
            return
        cur = s["currency"]
        change = (s["price"] - s["previous"]) / s["previous"] * 100

        dot = "live" if market_open else "closed"   # green blinking dot only while prices are moving
        st.markdown(f"### {name} · {symbol.split('.')[0]} {flag(home)} &nbsp;"
                    f"<span class='{dot}'></span><span style='color:{MUTED};font-size:.85rem;font-weight:500'>"
                    f"{'LIVE' if market_open else 'Market closed'} · {home} time {now:%I:%M %p} · "
                    f"refreshes every 5 min</span>", unsafe_allow_html=True)
        c1, c2, c3, c4 = st.columns(4)
        c1.metric(f"Share price ({cur})", price(s["price"], cur), f"{change:+.2f}% today")
        c2.metric("Market value", money(s["market_cap"], cur) if s["market_cap"] else "—")
        c3.metric("Today's high", price(s["high"], cur))
        c4.metric("Today's low", price(s["low"], cur))

        # The US dollar check: trade is priced in dollars, so show the dollar price and the dollar's direction
        fx = dollar(cur)
        if fx:
            year_change = (fx["now"] / fx["year_ago"] - 1) * 100
            month_change = (fx["now"] / fx["month_ago"] - 1) * 100
            d1, d2, d3 = st.columns(3)
            d1.metric("💵 Share price in US dollars", price(s["price"] / fx["now"], "USD"))
            d2.metric("1 US dollar buys", f"{fx['now']:,.2f} {cur}")
            d3.metric(f"US dollar vs {cur} over 1 year", f"{year_change:+.1f}%",
                      f"{month_change:+.1f}% in the past month", delta_color="off")
            st.caption(f"Over the past year the US dollar got {strength(year_change)} against the {cur}. "
                       f"A stronger dollar makes this share cheaper for dollar investors, and often helps companies "
                       f"that sell abroad in dollars.")

        ranges = {"1 day": ("1d", "5m"), "1 month": ("1mo", "1h"), "1 year": ("1y", "1d"), "5 years": ("5y", "1wk")}
        chosen = st.segmented_control("Time range", list(ranges), default="1 year", key="range") or "1 year"
        prices = stock_prices(symbol, *ranges[chosen], s["divide"]).dropna()
        if prices.empty:
            st.info("No price history for this range yet (newly listed companies have less history).")
            return
        sign = price(0, cur)[:-4]
        fig = go.Figure(go.Scatter(x=prices.index, y=prices, mode="lines", name="Price",
                                   line=dict(color=BLUE, width=2), fill="tozeroy", fillcolor="rgba(51,140,237,0.12)",
                                   hovertemplate=sign + "%{y:,.2f}<extra></extra>"))
        fig.update_yaxes(range=[prices.min() * 0.97, prices.max() * 1.02], tickprefix=sign)
        st.plotly_chart(style(fig), width="stretch")

    live_stock()

    # ---------- Live short-term outlook: next minute, next hour, next trading day ----------
    st.markdown("### ⏱️ Live outlook · next minute, next hour, next trading day")

    @st.fragment(run_every="1m")   # recalculated every minute
    def live_outlook():
        market_open, now, _ = market_status(symbol)
        try:
            divide = stock_summary(symbol)["divide"]
            o = short_term(symbol, divide)
        except Exception:
            st.info("The live outlook isn't available for this company right now.")
            return
        look = {"Rise": ("#0aac23", "▲ Rise"), "Drop": ("#dc3c3d", "▼ Drop"), "Steady": ("#9c9c9c", "● Steady")}
        names = {"minute": "Next minute", "hour": "Next hour", "day": "Next trading day"}
        cards = []
        for key, title in names.items():
            r = o.get(key)
            if not r:
                cards.append(f"<div class='card' style='--edge:#4a4f57'><b>{title}</b><div class='meta'>"
                             f"Not enough price history yet.</div></div>")
                continue
            color, word = look[r["call"]]
            cards.append(
                f"<div class='card' style='--edge:{color}'><div class='label' style='margin:0'>{title}</div>"
                f"<div style='font-size:1.9rem;font-weight:800;color:{color}'>{word}</div>"
                f"<div style='font-size:1.05rem'><b>{r['chance_up'] * 100:.0f}%</b> chance of a rise · "
                f"<b>{100 - r['chance_up'] * 100:.0f}%</b> chance of a fall</div>"
                f"<div class='meta'>Likely range {r['low']:,.2f} to {r['high']:,.2f} · recent momentum {r['momentum']}</div>"
                f"<div class='meta'>Tested on past data: right <b>{r['accuracy'] * 100:.0f}%</b> of the time · "
                f"based on {r['data_used']}{' (since ' + r['since'] + ')' if key == 'day' else ''}</div></div>")
        st.markdown(f"<div class='grid'>{''.join(cards)}</div>", unsafe_allow_html=True)
        status = ("🟢 Market open: the next-minute outlook updates every minute." if market_open else
                  "⚪ Market closed: the next-minute and next-hour outlooks apply when trading starts again.")
        st.caption(f"{status} Last updated {now:%I:%M %p} {home} time.")
        with st.expander("How this works, and why nobody can promise the next minute"):
            st.markdown(
                "- **How:** for each time frame, we look at the recent direction (momentum) and count what happened "
                "*next* every time the company's price looked like this in its own history.\n"
                "- **Steady** means the chance is between 47% and 53%: too close to call.\n"
                "- **Tested on past data:** we hide the most recent fifth of the history, predict it, and count how "
                "often the prediction was right. 50% is a coin toss.\n"
                "- **Very short time frames** can test well because prices bounce between buyers' and sellers' "
                "prices. That pattern rarely makes money after trading costs.\n"
                "- **Seconds:** free price data stops at one-minute steps, and second-by-second moves are noise, "
                "so we don't pretend to predict them.\n"
                "- These are statistics, not promises. Not investment advice.")

    live_outlook()

    # Company growth from annual reports
    table, cur, source = growth_table(symbol)
    st.markdown(f"### Company growth · from {source}")
    if table.empty:
        st.info("No yearly results available for this company yet.")
    else:
        unit, div = ("₹ crore", 1e7) if cur == "INR" else (f"{cur} billions", 1e9)
        latest = table.iloc[-1]
        before = table.iloc[-2] if len(table) > 1 else latest
        has_income = not pd.isna(latest["Net income"])
        income_change = (None if not has_income or pd.isna(before["Net income"]) or not before["Net income"]
                         else (latest["Net income"] - before["Net income"]) / abs(before["Net income"]) * 100)
        g1, g2, g3 = st.columns(3)
        g1.metric(f"Revenue (FY {latest['Fiscal year']})", money(latest["Revenue"], cur),
                  None if pd.isna(latest["Revenue growth (%)"]) else f"{latest['Revenue growth (%)']:+.1f}% vs last year")
        g2.metric(f"Net income (FY {latest['Fiscal year']})", money(latest["Net income"] if has_income else None, cur),
                  None if income_change is None else f"{income_change:+.1f}% vs last year")
        if has_income:
            margin = latest["Net income"] / latest["Revenue"] * 100
            g3.metric("Profit margin", f"{margin:.1f}%", "Loss-making" if margin < 0 else None, delta_color="off",
                      help="Net income ÷ revenue: how much profit from each unit of sales. Negative means the "
                           "company is still losing money, common for fast-growing startups.")

        left, right = st.columns([3, 2])
        with left:
            st.caption(f"Revenue and net income per fiscal year ({unit})")
            bars = go.Figure([
                go.Bar(x=table["Fiscal year"], y=table["Revenue"] / div, name="Revenue", marker_color=BLUE,
                       hovertemplate="%{y:,.1f}"),
                go.Bar(x=table["Fiscal year"], y=table["Net income"] / div, name="Net income", marker_color=ORANGE,
                       hovertemplate="%{y:,.1f}"),
            ])
            bars.update_layout(bargap=0.25, bargroupgap=0.08)
            st.plotly_chart(style(bars), width="stretch")
        with right:
            st.caption("Revenue growth vs previous year (%)")
            growth = table.dropna(subset=["Revenue growth (%)"])
            colors = [BLUE if g >= 0 else RED for g in growth["Revenue growth (%)"]]
            g = go.Figure(go.Bar(x=growth["Fiscal year"], y=growth["Revenue growth (%)"], marker_color=colors,
                                 text=[f"{v:+.0f}%" for v in growth["Revenue growth (%)"]], textposition="outside",
                                 textfont=dict(color="#efefef", size=11), hovertemplate="%{y:+.1f}%<extra></extra>"))
            g.update_yaxes(ticksuffix="%")
            st.plotly_chart(style(g), width="stretch")

        with st.expander("See the numbers as a table"):
            shown = table[["Fiscal year"]].copy()
            shown[f"Revenue ({unit})"] = (table["Revenue"] / div).round(1)
            shown[f"Net income ({unit})"] = (table["Net income"] / div).round(1)
            shown["Revenue growth (%)"] = table["Revenue growth (%)"].round(1)
            st.dataframe(shown, hide_index=True, width="stretch")

    # ---------- What's happening: news timeline + big stock moves ----------
    MOOD = {"📈": ("#0aac23", "▲ Positive"), "📉": ("#dc3c3d", "▼ Worrying"), "➖": ("#4a4f57", "● Neutral")}

    def card(story, kind="row"):
        """One news story as a clean card. Headlines come from the internet, so we escape them (no code injection)."""
        edge, mood_text = MOOD[story["mood"]]
        url = story["url"] if str(story["url"]).startswith("https://") else "#"
        chips = "".join(f"<span class='chip'>{html.escape(t)}</span>" for t in story["topics"])
        return (f"<div class='card {kind}' style='--edge:{edge}'>{chips}<br>" if chips else
                f"<div class='card {kind}' style='--edge:{edge}'>") + (
                f"<a href='{html.escape(url)}' target='_blank'>{html.escape(story['title'])}</a>"
                f"<div class='meta'><span style='color:{edge}'>{mood_text}</span> · "
                f"{html.escape(story['source'])} · {ago(story['hours_ago'])}</div></div>")

    st.markdown(f"<div class='news-head'><div class='t'>📰 What's happening</div><span>{html.escape(short_name(name))} · "
                f"live from Google News · updates every 5 min</span></div>", unsafe_allow_html=True)

    @st.fragment(run_every="5m")   # new stories appear without reloading the page
    def whats_happening():
        groups = news_timeline(name)
        month = [s for _, group in groups[:4] for s in group]
        good, bad = sum(s["mood"] == "📈" for s in month), sum(s["mood"] == "📉" for s in month)
        neutral = len(month) - good - bad
        if month:
            bar = "".join(f"<div style='width:{n / len(month) * 100:.1f}%;background:{c}'></div>"
                          for n, c in ((good, "#0aac23"), (neutral, "#4a4f57"), (bad, "#dc3c3d")) if n)
            st.markdown(f"<div class='label'>News mood · last 30 days · {len(month)} stories</div>"
                        f"<div class='moodbar'>{bar}</div><div class='legend'>"
                        f"<span><span class='dot' style='background:#0aac23'></span><b>{good}</b> positive</span>"
                        f"<span><span class='dot' style='background:#4a4f57'></span><b>{neutral}</b> neutral</span>"
                        f"<span><span class='dot' style='background:#dc3c3d'></span><b>{bad}</b> worrying</span>"
                        f"</div>", unsafe_allow_html=True)

        top = highlights(groups)
        if top:
            st.markdown("<div class='label'>⭐ Key highlights · the most important recent events</div>"
                        f"<div class='grid'>{''.join(card(s, 'big') for s in top)}</div>", unsafe_allow_html=True)

        st.markdown("<div class='label'>🕒 Timeline</div>", unsafe_allow_html=True)
        filled = [(label, group) for label, group in groups if group]   # skip empty periods
        if not filled:
            st.caption("No news found for this company in the last year.")
        for tab, (label, group) in zip(st.tabs([f"{label} ({len(group)})" for label, group in filled]) if filled else [], filled):
            with tab:
                st.markdown("".join(card(s) for s in group[:15]), unsafe_allow_html=True)
        st.caption("Labels and moods come from the headline's words, so open the story before deciding anything.")

    whats_happening()

    try:
        divide = stock_summary(symbol)["divide"]
        moves = big_moves(stock_prices(symbol, "1y", "1d", divide))
    except Exception:
        moves = []
    if moves:
        with st.expander(f"⚡ Biggest stock moves in the last 12 months · {len(moves)} days", expanded=False):
            st.caption("Days the share price moved far more than usual. Compare the dates with the news above.")
            for day, change in sorted(moves, key=lambda m: m[0], reverse=True):
                st.markdown(f"{'📈' if change > 0 else '📉'} **{day:%d %b %Y}** — share price "
                            f"{'jumped' if change > 0 else 'fell'} **{change:+.1f}%** in one day")

    # ---------- AI outlook: positive signs, risks and what to watch (from Market Insights) ----------
    st.markdown("#### 🔮 AI outlook · positive signs, risks and what to watch")
    if not ai_on():
        st.info("🤖 The AI outlook is switched off because no AI is connected right now.")
    else:
        groups = news_timeline(name)
        headlines = [f"- ({ago(s['hours_ago'])}) {s['title']} [{s['source']}]"
                     for _, group in groups[:4] for s in group][:30]
        try:
            q = stock_summary(symbol)
            price_fact = f"Share price {q['price']:,.2f} {q['currency']} ({(q['price'] / q['previous'] - 1) * 100:+.2f}% today)"
            fx = dollar(q["currency"])
            if fx:
                price_fact += (f"; 1 US dollar = {fx['now']:,.2f} {q['currency']}, dollar "
                               f"{(fx['now'] / fx['year_ago'] - 1) * 100:+.1f}% over 1 year")
        except Exception:
            price_fact = "Share price not available"
        growth_rows = "; ".join(f"FY{r['Fiscal year']}: revenue {money(r['Revenue'], cur)}, net income "
                                f"{money(r['Net income'], cur) if not pd.isna(r['Net income']) else 'n/a'}"
                                for _, r in table.tail(4).iterrows()) if not table.empty else "no yearly results"
        facts = (f"Company: {name} ({symbol}), country: {home}\n{price_fact}\nYearly results: {growth_rows}\n"
                 "Recent headlines:\n" + "\n".join(headlines))
        with st.spinner("The AI is reading the numbers and the news…"):
            try:
                parts = split_outlook(outlook(symbol, facts))
            except Exception as error:
                parts = None
                st.warning(str(error))
        if parts:
            if parts["mood"]:
                word = parts["mood"].split()[0].strip(".,–-:").lower()
                color = {"positive": "#0aac23", "cautious": "#dc3c3d"}.get(word, "#e76624")
                reason = parts["mood"].split(" ", 1)[1].lstrip("–-—: ") if " " in parts["mood"] else ""
                st.markdown(f"Overall mood: <span style='background:{color};color:white;padding:2px 12px;"
                            f"border-radius:999px;font-weight:700'>{html.escape(word.capitalize())}</span> "
                            f"&nbsp;{html.escape(reason[:1].upper() + reason[1:])}", unsafe_allow_html=True)
            o1, o2, o3 = st.columns(3)
            if parts["positive"]:
                o1.success("**📈 Positive signs**\n\n" + "\n".join(f"- {p}" for p in parts["positive"]))
            if parts["risks"]:
                o2.error("**⚠️ Risks**\n\n" + "\n".join(f"- {p}" for p in parts["risks"]))
            if parts["watch"]:
                o3.info("**👀 What to watch next**\n\n" + "\n".join(f"- {p}" for p in parts["watch"]))
            st.caption("Written by AI from the numbers and headlines above. Signals, not predictions. "
                       "This is not investment advice.")

    st.markdown("#### 🤖 Explain the news")
    if not ai_on():
        st.info("🤖 The AI news summary is switched off because no AI is connected right now.")
    elif st.button(f"Summarise what's going on at {name} (about 1 minute)", key="brief"):
        groups = news_timeline(name)
        with st.spinner("Reading the headlines…"):
            summary = ai_brief(name, groups, MODEL)
        st.markdown("**What happened** (written by AI from the headlines)")
        st.markdown(summary)
        month = [s for _, group in groups[:4] for s in group]
        good_col, bad_col = st.columns(2)
        with good_col:
            st.markdown("**📈 Good signs** · headlines with positive words")
            for story in [s for s in month if s["mood"] == "📈"][:5] or [None]:
                st.markdown(f"- [{story['title']}]({story['url']})" if story else "- none in the last 30 days")
        with bad_col:
            st.markdown("**📉 Things to watch** · headlines with worrying words")
            for story in [s for s in month if s["mood"] == "📉"][:5] or [None]:
                st.markdown(f"- [{story['title']}]({story['url']})" if story else "- none in the last 30 days")
        st.caption("The summary is written by AI and can be wrong. Good signs and things to watch are picked by "
                   "fixed word rules. Read the stories yourself. This is not investment advice.")

# ---------- Tab 2: the AI agent ----------
with agent_tab:
  if not ai_on():
    st.info("🤖 **The AI analyst is resting right now** (no AI is connected). Meanwhile, the 📈 Live dashboard tab "
            "has live prices, growth charts and news for companies in 41 countries.")
  else:
    us_listed = is_us_sec(symbol)
    if not us_listed:
        st.info(f"{flag(home)} Live outlook questions work for every company. Annual report questions use "
                "**US SEC filings**, so they work for US companies only for now.")
    st.caption(f"Answers use live price history and official SEC filings (running {ai_backend.model_label()}).")
    if "chat" not in st.session_state:
        st.session_state.chat = []

    examples = ([f"What will {symbol} do in the next minute and the next hour?",
                 f"How fast did {symbol}'s revenue grow last year?", f"What are {symbol}'s main risks?"]
                if us_listed else [f"What will {symbol} do in the next minute and the next hour?",
                                   "How fast did Apple's revenue grow last year?", "What are Nvidia's main risks?"])
    clicked = None
    for col, example in zip(st.columns(len(examples)), examples):
        if col.button(example, width="stretch"):
            clicked = example

    for role, text in st.session_state.chat:
        with st.chat_message(role):
            st.markdown(text)

    question = st.chat_input("Ask about any company, e.g. what will Nvidia do in the next minute?") or clicked
    if question:
        st.session_state.chat.append(("user", question))
        with st.chat_message("user"):
            st.markdown(question)
        with st.chat_message("assistant"):
            with st.status("Researching…", expanded=True) as status:
                def show(step):
                    if step.startswith("🤔"):
                        st.write(step)
                    elif step.startswith("🧮"):
                        with st.expander("See what the tool returned"):
                            st.text(step[:3000])
                answer = run_agent(question, show=show)
                status.update(label="Done: see the steps the agent took", state="complete", expanded=False)
            st.markdown(answer)
        st.session_state.chat.append(("assistant", answer))

st.caption("⚠️ For learning and research only, not investment advice. Prices from Yahoo Finance may be "
           "delayed up to 15 minutes. Market hours ignore public holidays. Company results from SEC filings "
           "and company annual reports.")
