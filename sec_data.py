# sec_data.py - Step 3: get real company numbers from the SEC's free API
from datetime import date
from pathlib import Path

import requests

# The SEC asks every visitor to say who they are. Read it from the private .env file.
ENV = dict(line.split("=", 1) for line in Path(__file__).with_name(".env").read_text().splitlines() if "=" in line)
HEADERS = {"User-Agent": ENV["SEC_USER_AGENT"].strip()}

# Companies label the same number in different ways, so we try each label.
METRICS = {
    "revenue": ["RevenueFromContractWithCustomerExcludingAssessedTax", "Revenues", "SalesRevenueNet"],
    "net_income": ["NetIncomeLoss"],
}

_ciks = {}  # ticker -> SEC id number, filled the first time we need it


def get_cik(ticker):
    """Turn a stock ticker like 'AAPL' into the SEC's id number for that company."""
    if not _ciks:
        data = requests.get("https://www.sec.gov/files/company_tickers.json", headers=HEADERS, timeout=30).json()
        for company in data.values():
            _ciks[company["ticker"]] = company["cik_str"]
    return _ciks.get(ticker.upper())


def get_financials(ticker: str, metric: str) -> str:
    """
    Get a US public company's yearly revenue or net income from its official SEC reports.

    Args:
        ticker: The stock ticker, for example "AAPL" for Apple or "MSFT" for Microsoft
        metric: Either "revenue" or "net_income"

    Returns:
        The last 3 fiscal years of that number in US dollars, with the growth % between years
    """
    cik = get_cik(ticker)
    if cik is None:
        return f"Unknown ticker: {ticker}"
    if metric not in METRICS:
        return f"Unknown metric: {metric}. Use 'revenue' or 'net_income'."

    url = f"https://data.sec.gov/api/xbrl/companyfacts/CIK{cik:010d}.json"
    facts = requests.get(url, headers=HEADERS, timeout=60).json()["facts"].get("us-gaap", {})

    years = {}  # end date of the fiscal year -> value
    for label in METRICS[metric]:
        for row in facts.get(label, {}).get("units", {}).get("USD", []):
            if row.get("form") != "10-K" or "start" not in row:
                continue
            days = (date.fromisoformat(row["end"]) - date.fromisoformat(row["start"])).days
            if 350 <= days <= 380:  # a full year, not a 3-month quarter
                years[row["end"]] = row["val"]

    if not years:
        return f"No {metric} data found for {ticker}."
    last_3 = sorted(years.items())[-3:]
    lines = []
    for i, (end, val) in enumerate(last_3):
        line = f"Fiscal year ending {end}: ${val:,}"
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
