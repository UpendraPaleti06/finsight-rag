# investors.py - who has been trading a company's shares: trading volume (last 10/20/30 days),
# company insiders (executives and directors) and the biggest institutional owners.
# Note: no free source shows which individual people bought shares. We say so honestly.
from datetime import datetime, timedelta, timezone

import pandas as pd
import yfinance as yf


def volume_windows(symbol):
    """For the last 10, 20 and 30 trading days: price change, trading volume compared with before,
    and whether more shares changed hands on rising days or falling days (buying vs selling pressure)."""
    hist = yf.Ticker(symbol).history(period="3mo")[["Close", "Volume"]].dropna()
    hist = hist[hist["Volume"] > 0]
    if len(hist) < 35:
        return []
    up_day = hist["Close"].diff() > 0
    rows = []
    for days in (10, 20, 30):
        now, before = hist.tail(days), hist.iloc[-2 * days:-days]
        up_volume = now["Volume"][up_day.loc[now.index]].sum()
        busiest = now["Volume"].idxmax()
        rows.append({
            "days": days,
            "price_change_pct": (now["Close"].iloc[-1] / hist["Close"].iloc[-days - 1] - 1) * 100,
            "volume_vs_before_pct": (now["Volume"].mean() / before["Volume"].mean() - 1) * 100 if len(before) else None,
            "buying_share_pct": up_volume / now["Volume"].sum() * 100,
            "busiest_day": busiest.strftime("%d %b"),
            "busiest_move_pct": (hist["Close"].loc[busiest] / hist["Close"].shift(1).loc[busiest] - 1) * 100,
        })
    return rows


def insiders(symbol, days=90):
    """Insider buys and sells (company executives, directors, promoters) in the last `days` days."""
    try:
        table = yf.Ticker(symbol).insider_transactions
    except Exception:
        return None
    if table is None or table.empty or "Start Date" not in table:
        return None
    table = table.copy()
    table["Start Date"] = pd.to_datetime(table["Start Date"], errors="coerce")
    cutoff = datetime.now(timezone.utc).replace(tzinfo=None) - timedelta(days=days)
    recent = table[table["Start Date"] >= cutoff]
    text = recent["Text"].fillna("").str.lower()
    buys, sells = recent[text.str.contains("purchase|buy|acquisition")], recent[text.str.contains("sale|sell")]
    return {"days": days, "buys": len(buys), "sells": len(sells),
            "buy_value": float(buys["Value"].fillna(0).sum()), "sell_value": float(sells["Value"].fillna(0).sum()),
            "largest": [(r["Insider"], r["Position"], int(r["Shares"] or 0), r["Start Date"].strftime("%d %b"),
                         "sold" if "sale" in str(r["Text"]).lower() else "bought" if any(
                             w in str(r["Text"]).lower() for w in ("purchase", "acquisition", "buy")) else "received")
                        for _, r in recent.sort_values("Shares", ascending=False).head(3).iterrows()]}


def institutions(symbol, top=5):
    """The biggest institutional owners from their latest quarterly filings, and whether they added or cut."""
    try:
        table = yf.Ticker(symbol).institutional_holders
    except Exception:
        return None
    if table is None or table.empty:
        return None
    return [(r["Holder"], float(r.get("pctHeld", 0) or 0) * 100, float(r.get("pctChange", 0) or 0) * 100,
             pd.to_datetime(r["Date Reported"]).strftime("%b %Y"))
            for _, r in table.head(top).iterrows()]


def describe(symbol, currency=""):
    """Plain-language summary for INUS and the AI analyst."""
    lines = [f"Who has been trading {symbol}:"]
    for w in volume_windows(symbol):
        flow = "more on rising days (buyers in control)" if w["buying_share_pct"] > 55 else \
               "more on falling days (sellers in control)" if w["buying_share_pct"] < 45 else "evenly split"
        busier = "" if w["volume_vs_before_pct"] is None else \
            f", trading {abs(w['volume_vs_before_pct']):.0f}% {'busier' if w['volume_vs_before_pct'] > 0 else 'quieter'} than before"
        lines.append(f"- Last {w['days']} trading days: price {w['price_change_pct']:+.1f}%{busier}. "
                     f"{w['buying_share_pct']:.0f}% of shares traded on rising days, so trading was {flow}. "
                     f"Busiest day: {w['busiest_day']} ({w['busiest_move_pct']:+.1f}% that day).")
    ins = insiders(symbol)
    if ins:
        if ins["buys"] or ins["sells"]:
            lines.append(f"- Company insiders, last {ins['days']} days: {ins['buys']} buys, {ins['sells']} sales.")
            for name, role, shares, day, action in ins["largest"]:
                lines.append(f"  - {str(name).title()} ({role}) {action} {shares:,} shares on {day}.")
        else:
            lines.append(f"- Company insiders: no buys or sales reported in the last {ins['days']} days.")
    inst = institutions(symbol)
    if inst:
        lines.append(f"- Biggest institutional owners (latest quarterly filings, {inst[0][3]}):")
        for holder, held, change, _ in inst:
            verb = "added" if change > 0.5 else "cut" if change < -0.5 else "held steady"
            lines.append(f"  - {holder}: owns {held:.1f}% of the company, {verb} ({change:+.1f}% shares).")
    lines.append("Note: stock exchanges don't publish which individual people bought shares, "
                 "so no free source can show that.")
    return "\n".join(lines)


if __name__ == "__main__":
    print(describe("NVDA"))
    print()
    print(describe("RELIANCE.NS"))
