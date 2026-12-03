# news.py - what's been happening at a company: news by time window, labels, big stock moves, AI brief
import re
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime

import ollama
import requests

WINDOWS = [("1h", "⏱️ Last hour", 1), ("1d", "🕐 1–24 hours ago", 24), ("7d", "📅 1–7 days ago", 24 * 7),
           ("30d", "🗓️ 1–4 weeks ago", 24 * 30), ("1y", "📆 1–12 months ago", 24 * 365)]

# What kind of event a headline is about. Simple word matching: fast, free and easy to explain.
TOPICS = [
    ("📊 Results", r"earnings|results|quarter|q[1-4]\b|revenue|profit|guidance|outlook|estimates|forecast"),
    ("🤝 Deal", r"acquir|merger|takeover|deal|partnership|stake|invest(s|ment) in|ipo|listing"),
    ("⚠️ Legal", r"lawsuit|sue[sd]?\b|probe|investigation|fine[sd]?\b|penalt|fraud|regulator|antitrust|ban\b|recall"),
    ("👤 Leadership", r"\bceo\b|\bcfo\b|chairman|resign|steps down|appoint|founder"),
    ("🎯 Analysts", r"upgrade|downgrade|price target|rating|analyst|overweight|underweight|buy rating|sell rating"),
    ("💰 Shareholders", r"dividend|buyback|repurchase|bonus share|stock split"),
    ("✂️ Job cuts", r"layoff|lay off|job cuts|cutting .*jobs|cuts .*jobs"),
    ("🔍 Comparison", r"\bvs\.?\b|versus|better buy|better investment|which .* stock"),
    ("🚀 Product", r"launch|unveil|new model|\bproducts?\b|\breleases?\b"),
]
GOOD = r"surge|soar|jump|up \d|higher|outperform|rall(y|ies)|record high|beat|tops|upgrade|raises|boost|gain|rise[sn]?\b|wins|approv|strong|growth|profit (rise|jump|up)"
BAD = r"plunge|slump|tumble|fall[s]?\b|drop|record low|miss|downgrade|cut[s]?\b|loss|lawsuit|probe|fine[sd]?\b|recall|warn|layoff|sells? .*stake|weak|decline|crash|slide|sink|slip|slow|inspection|seiz|raid|scrutiny|default|delay|down\b|down \d|lower|pressure|sell-?off|lag"

GENERIC = {"taiwan", "india", "indian", "china", "chinese", "japan", "saudi", "united", "american", "national",
           "state", "bank", "first", "general", "new", "global", "international", "the", "royal", "hong", "south"}
LEGAL_SUFFIXES = r"\b(inc|incorporated|corp|corporation|co|company|ltd|limited|plc|ag|sa|s\.a|se|nv|n\.v|spa|ab|asa|oyj|holdings?|group)\b\.?"


def short_name(company):
    """'Toyota Motor Corporation' -> 'Toyota Motor', 'Apple Inc.' -> 'Apple' (better news search)."""
    name = re.sub(r"\(.*?\)|,", " ", company)
    name = re.sub(LEGAL_SUFFIXES, " ", name, flags=re.IGNORECASE)
    return " ".join(name.split()[:3]) or company


def topic_and_mood(title):
    text = title.lower()
    topics = [label for label, pattern in TOPICS if re.search(pattern, text)]
    # \b = start of a word, so "rise" doesn't match inside "surprise"
    good, bad = re.search(rf"\b(?:{GOOD})", text), re.search(rf"\b(?:{BAD})", text)
    if re.search(r"\bvs\.?\b|versus|better buy|better investment", text):
        return topics[:2], "➖"   # comparing companies: the good or bad words may be about the other one
    if good and bad:   # both kinds of words: the first one is usually the main news ("Rise 6% after fall")
        mood = "📈" if good.start() < bad.start() else "📉"
    else:
        mood = "📈" if good else "📉" if bad else "➖"
    return topics[:2], mood


def fetch_news(company, window):
    """Google News headlines about the company's business and stock, for one time window."""
    query = f'"{short_name(company)}" (stock OR shares OR earnings OR results OR CEO OR deal) when:{window}'
    response = requests.get("https://news.google.com/rss/search", timeout=20,
                            params={"q": query, "hl": "en-US", "gl": "US", "ceid": "US:en"},
                            headers={"User-Agent": "Mozilla/5.0 (FinSight portfolio app)"})
    words = short_name(company).lower().split()
    # Skip stories that only mention it in passing. "Taiwan" or "Bank" alone could be anything, so use two words then
    must_mention = " ".join(words[:2]) if words[0] in GENERIC and len(words) > 1 else words[0]
    items = []
    for item in ET.fromstring(response.content).findall("./channel/item"):
        title = item.findtext("title", "")
        source = item.findtext("source", "")
        if source and title.endswith(" - " + source):
            title = title[: -len(source) - 3]   # remove the " - Reuters" at the end
        if must_mention not in title.lower():
            continue
        items.append({"title": title, "source": source, "url": item.findtext("link"),
                      "time": parsedate_to_datetime(item.findtext("pubDate"))})
    return items


def timeline(company):
    """All news grouped into time windows, newest first, each story only once."""
    now = datetime.now(timezone.utc)
    seen, stories = [], []
    for window, _, _ in WINDOWS:
        try:
            for story in fetch_news(company, window):
                words = set(re.findall(r"[a-z0-9]+", story["title"].lower()))
                # Same event reported by several sites? Skip headlines that share most of their words with one we have
                if not any(len(words & other) / max(1, len(words | other)) >= 0.45 for other in seen):
                    seen.append(words)
                    story["hours_ago"] = (now - story["time"]).total_seconds() / 3600
                    story["topics"], story["mood"] = topic_and_mood(story["title"])
                    stories.append(story)
        except Exception:
            continue   # one failed window shouldn't hide the others
    groups, lower = [], 0
    for _, label, upper in WINDOWS:
        group = sorted((s for s in stories if lower <= s["hours_ago"] < upper), key=lambda s: s["hours_ago"])
        groups.append((label, group))
        lower = upper
    return groups


WEIGHTS = {"📊 Results": 3, "⚠️ Legal": 3, "✂️ Job cuts": 3, "🤝 Deal": 2, "👤 Leadership": 2, "🎯 Analysts": 2,
           "💰 Shareholders": 1, "🚀 Product": 1, "🔍 Comparison": -2}


def highlights(groups, top=4):
    """The most important stories of the last 30 days: real events (results, legal, deals...), recent, not opinion."""
    def score(s):
        points = sum(WEIGHTS.get(t, 0) for t in s["topics"]) + (s["mood"] != "➖")
        points += 2 if s["hours_ago"] < 24 else 1 if s["hours_ago"] < 24 * 7 else 0
        return points - (1 if s["title"].strip().endswith("?") else 0)   # questions are usually opinion pieces
    month = [s for _, group in groups[:4] for s in group]
    return sorted((s for s in month if score(s) >= 3), key=score, reverse=True)[:top]


def big_moves(prices, top=8):
    """The days this year when the share price jumped or fell unusually much."""
    daily = prices.pct_change().dropna() * 100
    if daily.empty:
        return []
    threshold = max(4.0, daily.std() * 2.5)   # at least 4%, or 2.5x a normal day for this stock
    unusual = daily[daily.abs() >= threshold]
    return sorted(((day, change) for day, change in unusual.items()), key=lambda x: -abs(x[1]))[:top]


def ago(hours):
    if hours < 1:
        return f"{max(1, int(hours * 60))} min ago"
    if hours < 24:
        return f"{int(hours)} h ago"
    if hours < 24 * 60:
        days = int(hours / 24)
        return f"{days} day{'s' if days != 1 else ''} ago"
    months = int(hours / 24 / 30)
    return f"{months} month{'s' if months != 1 else ''} ago"


def ai_brief(company, groups, model):
    """Ask the local AI to explain the recent news in plain words, without investment advice."""
    recent = [f"- ({ago(s['hours_ago'])}) {s['title']} [{s['source']}]"
              for _, group in groups[:4] for s in group][:40]
    if not recent:
        return "There isn't enough recent news to summarise."
    prompt = (f"Here are recent news headlines about {company}:\n" + "\n".join(recent) +
              "\n\nSummarise WHAT HAPPENED in 3 to 5 short bullet points, most important first.\n"
              "Strict rules:\n"
              "- Report only what the headlines SAY. Never guess why something happened or what it means.\n"
              "- Keep the headline's certainty: 'faces scrutiny' is NOT 'was found guilty'; keep words like 'reportedly'.\n"
              "- Merge headlines about the same event into one bullet.\n"
              "- No opinions, no advice, no 'good' or 'bad' judgements.")
    response = ollama.chat(model=model, messages=[{"role": "user", "content": prompt}], keep_alive="1h")
    return response.message.content


if __name__ == "__main__":
    for name in ["Swiggy Limited", "Toyota Motor Corporation"]:
        print("\n=====", name, "->", short_name(name))
        for label, group in timeline(name):
            print(f"{label}: {len(group)} stories")
            for s in group[:3]:
                print(f"   {s['mood']} {' '.join(s['topics'])} {s['title'][:80]} · {s['source']} · {ago(s['hours_ago'])}")
