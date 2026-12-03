# sec_data.py - Step 3: get real company numbers from the SEC's free API
import os
from datetime import date
from pathlib import Path

import requests

# The SEC asks every visitor to say who they are. On the website this comes from Streamlit's secret settings
# (an environment variable); on the Mac from the private .env file. Neither is ever uploaded to GitHub.
_env_file = Path(__file__).with_name(".env")
ENV = dict(line.split("=", 1) for line in _env_file.read_text().splitlines() if "=" in line) if _env_file.exists() else {}
HEADERS = {"User-Agent": (os.environ.get("SEC_USER_AGENT") or ENV.get("SEC_USER_AGENT", "FinSight educational app")).strip()}

# Companies label the same number in different ways, so we try each label.
METRICS = {
    "revenue": ["RevenueFromContractWithCustomerExcludingAssessedTax", "Revenues", "SalesRevenueNet"],
    "net_income": ["NetIncomeLoss"],
}

_ciks = {}   # ticker -> SEC id number, filled the first time we need it
_names = {}  # ticker -> company name, e.g. "Apple Inc."
_facts = {}  # ticker -> all of its SEC numbers, so we download each company only once


def get_cik(ticker):
    """Turn a stock ticker like 'AAPL' into the SEC's id number for that company."""
    if not _ciks:
        try:
            data = requests.get("https://www.sec.gov/files/company_tickers.json", headers=HEADERS, timeout=30).json()
        except Exception:
            return None   # SEC unreachable or refused us: callers fall back to other data instead of crashing
        for company in data.values():
            _ciks[company["ticker"]] = company["cik_str"]
            _names[company["ticker"]] = company["title"]
    return _ciks.get(ticker.upper())


def get_company_name(ticker):
    get_cik(ticker)
    return _names.get(ticker.upper(), ticker.upper())


def get_history(ticker, metric):
    """Every full fiscal year of revenue or net income: a list of (year end date, dollars), oldest first."""
    cik = get_cik(ticker)
    if cik is None or metric not in METRICS:
        return []
    if ticker not in _facts:
        url = f"https://data.sec.gov/api/xbrl/companyfacts/CIK{cik:010d}.json"
        try:
            _facts[ticker] = requests.get(url, headers=HEADERS, timeout=60).json()["facts"].get("us-gaap", {})
        except Exception:
            return []
    years = {}  # end date of the fiscal year -> value
    for label in METRICS[metric]:
        for row in _facts[ticker].get(label, {}).get("units", {}).get("USD", []):
            if row.get("form") != "10-K" or "start" not in row:
                continue
            days = (date.fromisoformat(row["end"]) - date.fromisoformat(row["start"])).days
            if 350 <= days <= 380:  # a full year, not a 3-month quarter
                years[row["end"]] = row["val"]
    return sorted(years.items())


def get_financials(ticker: str, metric: str) -> str:
    """
    Get a US public company's yearly revenue or net income from its official SEC reports.

    Args:
        ticker: The stock ticker, for example "AAPL" for Apple or "MSFT" for Microsoft
        metric: Either "revenue" or "net_income"

    Returns:
        The last 3 fiscal years of that number in US dollars, with the growth % between years
    """
    if get_cik(ticker) is None:
        return f"Unknown ticker: {ticker}"
    if metric not in METRICS:
        return f"Unknown metric: {metric}. Use 'revenue' or 'net_income'."
    history = get_history(ticker.upper(), metric)
    if not history:
        return f"No {metric} data found for {ticker}."
    last_3 = history[-3:]
    lines = []
    for i, (end, val) in enumerate(last_3):
        line = f"Fiscal year ending {end}: ${val / 1e9:,.1f} billion"   # easier for the AI to read than 12 digits
        if i > 0:  # compare with the year before, using exact Python maths
            previous = last_3[i - 1][1]
            line += f" ({(val - previous) / abs(previous) * 100:+.1f}% vs previous year)"
        lines.append(line + ("  <- LATEST" if i == len(last_3) - 1 else ""))
    return f"{ticker.upper()} {metric} (source: SEC 10-K filings):\n" + "\n".join(lines)


# Run this file by itself to test it
if __name__ == "__main__":
    print(get_financials("AAPL", "revenue"))
    print(get_financials("MSFT", "net_income"))
    print(get_financials("NOTREAL", "revenue"))
