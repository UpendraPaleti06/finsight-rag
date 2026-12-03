# predictor.py - an honest short-term outlook: next minute, next hour and next trading day.
#
# How it works (in plain words):
#   1. Get the price history at three speeds: every minute (last 7 days), every hour (last 2 years)
#      and every day (since the company was listed).
#   2. Look at the recent direction ("momentum"): did the price mostly rise or fall over the last few steps?
#   3. Count, in the company's own history, what happened NEXT every time momentum looked like this.
#      That count is the chance of a rise.
#   4. Test the method on the most recent part of the history it hasn't seen, and report how often it was right.
# Short-term prices are mostly random, so the chances are usually close to 50%. We say so honestly.
import numpy as np
import yfinance as yf

HORIZONS = {
    # name: (Yahoo period, Yahoo interval, steps of momentum to look at, label of the data used)
    "minute": ("7d", "1m", 5, "every minute of the last 7 days"),
    "hour": ("730d", "1h", 3, "every hour of the last 2 years"),
    "day": ("max", "1d", 5, "every trading day since the company was listed"),
}
STEADY_BAND = 0.03   # chances between 47% and 53% are too close to call: we say "Steady / no clear direction"


def _chance_of_rise(returns, steps):
    """For each moment, momentum = sum of the last `steps` returns. Returns P(rise | momentum up), P(rise | down),
    the momentum now, and the accuracy of the method on the most recent 20% of history (never used for counting)."""
    momentum = returns.rolling(steps).sum().shift(1)        # what we knew BEFORE each step
    data = np.column_stack([momentum.values, returns.values])
    data = data[~np.isnan(data).any(axis=1)]
    if len(data) < 50:
        return None
    split = int(len(data) * 0.8)
    train, test = data[:split], data[split:]

    def rise_rate(rows, up):
        picked = rows[(rows[:, 0] > 0) == up]
        return (picked[:, 1] > 0).mean() if len(picked) else 0.5

    p_up_train, p_down_train = rise_rate(train, True), rise_rate(train, False)
    guess = np.where(test[:, 0] > 0, p_up_train > 0.5, p_down_train > 0.5)
    accuracy = (guess == (test[:, 1] > 0)).mean()
    now = returns.tail(steps).sum()
    # final chances use ALL history
    return rise_rate(data, True), rise_rate(data, False), now, accuracy, len(data)


def outlook(symbol, divide=1.0):
    """The short-term outlook for one company: a dict per horizon, or None where there's not enough data."""
    result = {}
    for name, (period, interval, steps, used) in HORIZONS.items():
        try:
            close = yf.Ticker(symbol).history(period=period, interval=interval)["Close"].dropna() / divide
        except Exception:
            result[name] = None
            continue
        returns = close.pct_change().dropna()
        returns = returns[returns != 0] if name == "minute" else returns   # skip frozen minutes (no trades)
        found = _chance_of_rise(returns, steps)
        if close.empty or found is None:
            result[name] = None
            continue
        p_if_up, p_if_down, momentum, accuracy, samples = found
        chance = p_if_up if momentum > 0 else p_if_down
        if chance >= 0.5 + STEADY_BAND:
            call = "Rise"
        elif chance <= 0.5 - STEADY_BAND:
            call = "Drop"
        else:
            call = "Steady"
        typical = float(returns.abs().median())             # a typical move size for one step
        last = float(close.iloc[-1])
        years = (close.index[-1] - close.index[0]).days / 365.25
        result[name] = {
            "call": call, "chance_up": float(chance), "accuracy": float(accuracy),
            "momentum": "rising" if momentum > 0 else "falling", "steps": steps,
            "price": last, "low": last * (1 - 2 * typical), "high": last * (1 + 2 * typical),
            "typical_move_pct": typical * 100, "samples": samples, "data_used": used,
            "since": close.index[0].strftime("%Y"), "years": years, "as_of": close.index[-1],
        }
    return result


def describe(symbol, divide=1.0):
    """A plain-text summary, used by the AI assistant as a tool."""
    o = outlook(symbol, divide)
    lines = [f"Short-term outlook for {symbol} (statistics from its own price history, not a promise):"]
    for name, r in o.items():
        if not r:
            lines.append(f"- Next {name}: not enough data.")
            continue
        lines.append(f"- Next {name}: {r['call']} ({r['chance_up'] * 100:.0f}% chance of a rise). Likely range "
                     f"{r['low']:,.2f} to {r['high']:,.2f}. Recent momentum {r['momentum']}. When tested on past data "
                     f"this method was right {r['accuracy'] * 100:.0f}% of the time (based on {r['data_used']}).")
    lines.append("Seconds can't be predicted: free data stops at one-minute steps, and second-by-second moves are noise.")
    return "\n".join(lines)


if __name__ == "__main__":
    for s in ["NVDA", "2330.TW"]:
        print(describe(s))
        print()
