# app.py - FinSight web app: live dashboard for companies in ~40 countries + the AI research agent
# Run with: .venv/bin/streamlit run app.py
import html

import pandas as pd
import plotly.graph_objects as go
import streamlit as st
import yfinance as yf

from companies import (ALL, COUNTRIES, company_name, country_of, flag, is_us_sec, market_status, money, price,
                       quote, search, watchlist, yearly_results)
from finsight_agent import MODEL, ai_available, run_agent
from news import ago, ai_brief, big_moves, highlights, short_name, timeline

st.set_page_config(page_title="FinSight", page_icon="📊", layout="wide")

# ---------- Colours (from a colour-blind-safe chart palette, dark mode) ----------
BLUE, ORANGE, RED = "#338ced", "#e76624", "#eb6263"
GRID, MUTED = "rgba(255,255,255,0.08)", "#9c9c9c"

# ---------- A little CSS for the eye-catching header and cards ----------
st.markdown(f"""
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&display=swap');
html, body, .stApp, .stMarkdown, p, h1, h2, h3, h4, label, button, input, textarea {{
       font-family: 'Inter', system-ui, sans-serif !important;}}
h3 {{font-weight: 700 !important; letter-spacing: -0.01em;}}
.news-head {{display: flex; align-items: baseline; gap: .6rem; margin: 1.6rem 0 .2rem;}}
.news-head .t {{margin: 0; font-size: 1.7rem; color: #efefef; font-weight: 800; letter-spacing: -0.02em;}}
.news-head span {{color: #9c9c9c; font-size: .9rem;}}
.label {{font-size: .74rem; font-weight: 700; letter-spacing: .08em; text-transform: uppercase; color: #9c9c9c;
       margin: 1.1rem 0 .5rem;}}
.moodbar {{display: flex; gap: 2px; height: 12px; border-radius: 999px; overflow: hidden; margin: .4rem 0 .5rem;}}
.moodbar div {{height: 100%;}}
.legend {{display: flex; gap: 1.2rem; font-size: .85rem; color: #c9d4e3; flex-wrap: wrap;}}
.legend b {{font-weight: 700; color: #efefef;}}
.dot {{display: inline-block; width: 9px; height: 9px; border-radius: 50%; margin-right: 6px;}}
.grid {{display: grid; grid-template-columns: repeat(auto-fit, minmax(300px, 1fr)); gap: 12px;}}
.card {{background: #1a1f26; border: 1px solid rgba(255,255,255,0.07); border-left: 4px solid var(--edge);
       border-radius: 12px; padding: 14px 16px; transition: transform .15s ease, border-color .15s ease;}}
.card:hover {{transform: translateY(-2px); border-color: rgba(255,255,255,0.18);}}
.card.row {{padding: 10px 14px; margin-bottom: 8px;}}
.card a {{color: #efefef !important; text-decoration: none !important; font-weight: 600; font-size: 1rem;
       line-height: 1.4;}}
.card.big a {{font-size: 1.06rem;}}
.card a:hover {{color: #9dc8f7 !important;}}
.meta {{color: #9c9c9c; font-size: .8rem; margin-top: 6px;}}
.chip {{display: inline-block; font-size: .68rem; font-weight: 700; padding: 2px 9px; border-radius: 999px;
       background: rgba(51,140,237,0.15); color: #9dc8f7; margin: 0 6px 6px 0; letter-spacing: .04em;
       text-transform: uppercase;}}
.hero {{padding: 1.4rem 1.6rem; border-radius: 16px; margin-bottom: 1rem;
       background: linear-gradient(120deg, #13315c 0%, #1b1f26 55%, #3a1f12 100%);
       border: 1px solid rgba(255,255,255,0.08);}}
.hero h1 {{margin: 0; font-size: 2.1rem;}}
.hero p {{margin: .3rem 0 0; color: #c9d4e3;}}
.flags {{margin-top: .6rem; font-size: 1.15rem; letter-spacing: 3px; opacity: .9;}}
div[data-testid="stMetric"] {{background: #1a1f26; border: 1px solid rgba(255,255,255,0.07);
       border-radius: 14px; padding: .9rem 1rem;}}
.live, .closed {{display: inline-block; width: 9px; height: 9px; border-radius: 50%; margin-right: 6px;}}
.live {{background: #0aac23; animation: pulse 1.6s infinite;}}
.closed {{background: #6b6b6b;}}
@keyframes pulse {{0% {{opacity: 1}} 50% {{opacity: .25}} 100% {{opacity: 1}}}}
.private {{background: #1a1f26; border: 1px solid rgba(255,255,255,0.07); border-radius: 14px; padding: 1.2rem;}}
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


def style(fig, height=340):
    """One consistent, quiet chart style: thin grid, no clutter, hover tooltips."""
    fig.update_layout(height=height, margin=dict(l=10, r=10, t=10, b=10), template="plotly_dark",
                      paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
                      font=dict(color="#efefef"), hovermode="x unified", barcornerradius=4,
                      legend=dict(orientation="h", y=1.08, x=0, bgcolor="rgba(0,0,0,0)"))
    fig.update_xaxes(showgrid=False, color=MUTED)
    fig.update_yaxes(gridcolor=GRID, color=MUTED, zeroline=True, zerolinecolor=GRID)
    return fig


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

dashboard_tab, agent_tab = st.tabs(["📈 Live dashboard", "🤖 Ask FinSight"])

# ---------- Tab 1: the dashboard ----------
with dashboard_tab:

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

    st.markdown("#### 🤖 Explain the news")
    if not ai_on():
        st.info("🤖 The AI news summary runs on a private AI model and is switched off in the online version "
                "for now. Everything else on this page is live.")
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
    st.info("🤖 **The AI analyst is coming soon to the online version.** It currently runs on a private AI model "
            "on the developer's computer. Meanwhile, the 📈 Live dashboard tab has live prices, growth charts and news "
            "for companies in 41 countries.")
  else:
    us_listed = is_us_sec(symbol)
    if not us_listed:
        st.info(f"{flag(home)} The AI analyst currently reads **US SEC filings** only. Reports from other countries "
                "are coming next. You can still ask about any US company here.")
    st.caption(f"Answers use official SEC filings and take about a minute (running {MODEL} on this Mac).")
    if "chat" not in st.session_state:
        st.session_state.chat = []

    examples = ([f"How fast did {symbol}'s revenue grow last year?", f"What are {symbol}'s main risks?"]
                if us_listed else ["How fast did Apple's revenue grow last year?", "What are Nvidia's main risks?"])
    clicked = None
    for col, example in zip(st.columns(len(examples)), examples):
        if col.button(example, width="stretch"):
            clicked = example

    for role, text in st.session_state.chat:
        with st.chat_message(role):
            st.markdown(text)

    question = st.chat_input("Ask about any US company…") or clicked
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
