# companies.py - find ANY company in ~40 countries (listed or private) and get its numbers
from datetime import datetime
from zoneinfo import ZoneInfo

import requests
import yfinance as yf

from sec_data import get_cik, get_company_name, get_history

MON_FRI, SUN_THU = {0, 1, 2, 3, 4}, {6, 0, 1, 2, 3}

# Every country we support: flag, Yahoo exchange codes, time zone, trading hours (local), trading days,
# and its biggest listed companies. "rising" = recent IPOs and fast growers: examples, not investment advice.
COUNTRIES = {
    "Argentina": ("🇦🇷", ["BUE"], "America/Argentina/Buenos_Aires", (11, 0), (17, 0), MON_FRI, ["GGAL.BA", "YPFD.BA", "PAMP.BA", "BMA.BA"]),
    "Australia": ("🇦🇺", ["ASX"], "Australia/Sydney", (10, 0), (16, 0), MON_FRI, ["BHP.AX", "CBA.AX", "CSL.AX", "WBC.AX", "WES.AX"]),
    "Austria": ("🇦🇹", ["VIE"], "Europe/Vienna", (9, 0), (17, 30), MON_FRI, ["EBS.VI", "OMV.VI", "VER.VI"]),
    "Belgium": ("🇧🇪", ["BRU"], "Europe/Brussels", (9, 0), (17, 30), MON_FRI, ["ABI.BR", "UCB.BR", "KBC.BR"]),
    "Brazil": ("🇧🇷", ["SAO"], "America/Sao_Paulo", (10, 0), (17, 0), MON_FRI, ["PETR4.SA", "VALE3.SA", "ITUB4.SA", "BBDC4.SA", "WEGE3.SA"]),
    "Canada": ("🇨🇦", ["TOR", "VAN", "CNQ"], "America/Toronto", (9, 30), (16, 0), MON_FRI, ["RY.TO", "SHOP.TO", "TD.TO", "ENB.TO", "CNR.TO"]),
    "Chile": ("🇨🇱", ["SGO"], "America/Santiago", (9, 30), (16, 0), MON_FRI, ["SQM-B.SN", "FALABELLA.SN", "CHILE.SN"]),
    "China": ("🇨🇳", ["SHH", "SHZ"], "Asia/Shanghai", (9, 30), (15, 0), MON_FRI, ["600519.SS", "300750.SZ", "601318.SS", "000858.SZ", "601398.SS"]),
    "Denmark": ("🇩🇰", ["CPH"], "Europe/Copenhagen", (9, 0), (17, 0), MON_FRI, ["NOVO-B.CO", "MAERSK-B.CO", "DSV.CO", "ORSTED.CO"]),
    "Egypt": ("🇪🇬", ["CAI"], "Africa/Cairo", (10, 0), (14, 30), SUN_THU, ["COMI.CA", "EAST.CA", "TMGH.CA"]),
    "Finland": ("🇫🇮", ["HEL"], "Europe/Helsinki", (10, 0), (18, 30), MON_FRI, ["NOKIA.HE", "NDA-FI.HE", "KNEBV.HE"]),
    "France": ("🇫🇷", ["PAR"], "Europe/Paris", (9, 0), (17, 30), MON_FRI, ["MC.PA", "OR.PA", "TTE.PA", "AIR.PA", "SAN.PA"]),
    "Germany": ("🇩🇪", ["GER", "FRA"], "Europe/Berlin", (9, 0), (17, 30), MON_FRI, ["SAP.DE", "SIE.DE", "ALV.DE", "DTE.DE", "MBG.DE"]),
    "Hong Kong": ("🇭🇰", ["HKG"], "Asia/Hong_Kong", (9, 30), (16, 0), MON_FRI, ["0700.HK", "9988.HK", "3690.HK", "1299.HK", "0005.HK"]),
    "India": ("🇮🇳", ["NSI", "BSE"], "Asia/Kolkata", (9, 15), (15, 30), MON_FRI,
              ["RELIANCE.NS", "TCS.NS", "HDFCBANK.NS", "INFY.NS", "BHARTIARTL.NS", "ITC.NS"],
              ["ETERNAL.NS", "SWIGGY.NS", "PAYTM.NS", "NYKAA.NS", "POLICYBZR.NS", "OLAELEC.NS"]),
    "Indonesia": ("🇮🇩", ["JKT"], "Asia/Jakarta", (9, 0), (16, 0), MON_FRI, ["BBCA.JK", "BBRI.JK", "BMRI.JK", "TLKM.JK"]),
    "Ireland": ("🇮🇪", ["ISE"], "Europe/Dublin", (8, 0), (16, 30), MON_FRI, ["RYA.IR", "KRZ.IR", "BIRG.IR"]),
    "Israel": ("🇮🇱", ["TLV"], "Asia/Jerusalem", (9, 59), (17, 25), MON_FRI, ["TEVA.TA", "LUMI.TA", "ESLT.TA", "NICE.TA"]),
    "Italy": ("🇮🇹", ["MIL"], "Europe/Rome", (9, 0), (17, 30), MON_FRI, ["RACE.MI", "ENEL.MI", "ISP.MI", "UCG.MI", "ENI.MI"]),
    "Japan": ("🇯🇵", ["JPX"], "Asia/Tokyo", (9, 0), (15, 30), MON_FRI, ["7203.T", "6758.T", "8306.T", "9984.T", "6861.T"]),
    "Malaysia": ("🇲🇾", ["KLS"], "Asia/Kuala_Lumpur", (9, 0), (17, 0), MON_FRI, ["1155.KL", "1295.KL", "5347.KL"]),
    "Mexico": ("🇲🇽", ["MEX"], "America/Mexico_City", (8, 30), (15, 0), MON_FRI, ["WALMEX.MX", "AMXB.MX", "GFNORTEO.MX", "FEMSAUBD.MX"]),
    "Netherlands": ("🇳🇱", ["AMS"], "Europe/Amsterdam", (9, 0), (17, 30), MON_FRI, ["ASML.AS", "PRX.AS", "INGA.AS", "ADYEN.AS"]),
    "New Zealand": ("🇳🇿", ["NZE"], "Pacific/Auckland", (10, 0), (16, 45), MON_FRI, ["FPH.NZ", "AIA.NZ", "MEL.NZ"]),
    "Norway": ("🇳🇴", ["OSL"], "Europe/Oslo", (9, 0), (16, 20), MON_FRI, ["EQNR.OL", "DNB.OL", "NHY.OL", "TEL.OL"]),
    "Poland": ("🇵🇱", ["WSE"], "Europe/Warsaw", (9, 0), (17, 0), MON_FRI, ["PKO.WA", "PKN.WA", "PZU.WA", "CDR.WA"]),
    "Portugal": ("🇵🇹", ["LIS"], "Europe/Lisbon", (8, 0), (16, 30), MON_FRI, ["EDP.LS", "GALP.LS", "JMT.LS"]),
    "Qatar": ("🇶🇦", ["DOH"], "Asia/Qatar", (9, 30), (13, 15), SUN_THU, ["QNBK.QA", "IQCD.QA", "QIBK.QA"]),
    "Saudi Arabia": ("🇸🇦", ["SAU"], "Asia/Riyadh", (10, 0), (15, 0), SUN_THU, ["2222.SR", "1120.SR", "2010.SR", "7010.SR"]),
    "Singapore": ("🇸🇬", ["SES"], "Asia/Singapore", (9, 0), (17, 0), MON_FRI, ["D05.SI", "O39.SI", "U11.SI", "Z74.SI"]),
    "South Africa": ("🇿🇦", ["JNB"], "Africa/Johannesburg", (9, 0), (17, 0), MON_FRI, ["NPN.JO", "FSR.JO", "SBK.JO", "MTN.JO"]),
    "South Korea": ("🇰🇷", ["KSC", "KOE"], "Asia/Seoul", (9, 0), (15, 30), MON_FRI, ["005930.KS", "000660.KS", "373220.KS", "005380.KS", "035420.KS"]),
    "Spain": ("🇪🇸", ["MCE"], "Europe/Madrid", (9, 0), (17, 30), MON_FRI, ["ITX.MC", "SAN.MC", "IBE.MC", "BBVA.MC"]),
    "Sweden": ("🇸🇪", ["STO"], "Europe/Stockholm", (9, 0), (17, 30), MON_FRI, ["VOLV-B.ST", "ATCO-A.ST", "ERIC-B.ST", "INVE-B.ST"]),
    "Switzerland": ("🇨🇭", ["EBS"], "Europe/Zurich", (9, 0), (17, 30), MON_FRI, ["NESN.SW", "NOVN.SW", "UBSG.SW", "ZURN.SW"]),
    "Taiwan": ("🇹🇼", ["TAI", "TWO"], "Asia/Taipei", (9, 0), (13, 30), MON_FRI, ["2330.TW", "2317.TW", "2454.TW", "2308.TW"]),
    "Thailand": ("🇹🇭", ["SET"], "Asia/Bangkok", (10, 0), (16, 30), MON_FRI, ["PTT.BK", "AOT.BK", "CPALL.BK"]),
    "Turkey": ("🇹🇷", ["IST"], "Europe/Istanbul", (10, 0), (18, 0), MON_FRI, ["THYAO.IS", "ASELS.IS", "BIMAS.IS", "KCHOL.IS"]),
    "United Arab Emirates": ("🇦🇪", ["DFM", "ABU"], "Asia/Dubai", (10, 0), (15, 0), MON_FRI, ["EMAAR.AE", "DEWA.AE", "EMIRATESNBD.AE"]),
    "United Kingdom": ("🇬🇧", ["LSE"], "Europe/London", (8, 0), (16, 30), MON_FRI, ["AZN.L", "SHEL.L", "HSBA.L", "ULVR.L", "RR.L"]),
    "United States": ("🇺🇸", ["NMS", "NGM", "NCM", "NYQ", "ASE", "PCX"], "America/New_York", (9, 30), (16, 0), MON_FRI,
                      ["AAPL", "MSFT", "NVDA", "GOOGL", "AMZN", "META", "TSLA"],
                      ["HOOD", "SOFI", "RDDT", "ARM", "APP", "IONQ", "DUOL", "CAVA"]),
}
ALL = "🌍 All countries"
WORLD_LEADERS = ["2330.TW", "RELIANCE.NS", "NVDA", "2222.SR", "005930.KS", "ASML.AS", "7203.T", "0700.HK", "MC.PA", "SAP.DE"]
SUFFIX_COUNTRY = {s.split(".")[-1]: c for c, v in COUNTRIES.items() for s in v[6] if "." in s}
SUFFIX_COUNTRY.update({"BO": "India", "SZ": "China", "KQ": "South Korea", "V": "Canada", "TWO": "Taiwan", "AD": "United Arab Emirates"})
EXCHANGE_COUNTRY = {code: c for c, v in COUNTRIES.items() for code in v[1]}

# Prices quoted in small coins: shown in the main currency instead (100 pence = 1 pound)
MINOR_UNITS = {"GBp": ("GBP", 100), "ZAc": ("ZAR", 100), "ILA": ("ILS", 100)}
SYMBOLS = {"USD": "$", "INR": "₹", "EUR": "€", "GBP": "£", "JPY": "¥", "CNY": "¥", "HKD": "HK$", "KRW": "₩",
           "TWD": "NT$", "SGD": "S$", "AUD": "A$", "NZD": "NZ$", "CAD": "C$", "BRL": "R$", "MXN": "MX$", "ZAR": "R ",
           "ILS": "₪", "IDR": "Rp ", "MYR": "RM ", "THB": "฿", "TRY": "₺", "CHF": "CHF ", "SEK": "SEK ", "NOK": "NOK ",
           "DKK": "DKK ", "PLN": "zł ", "SAR": "SAR ", "AED": "AED ", "QAR": "QAR ", "EGP": "E£", "ARS": "AR$", "CLP": "CLP$"}

WIKI = "https://en.wikipedia.org"
WIKI_HEADERS = {"User-Agent": "FinSight-portfolio-app/0.1 (educational project)"}


def country_of(symbol):
    return SUFFIX_COUNTRY.get(symbol.split(".")[-1], "United States") if "." in symbol else "United States"


def flag(country):
    return COUNTRIES[country][0] if country in COUNTRIES else "🌍"


def market_status(symbol):
    """Is this company's stock market open right now? Returns (open?, local time, country). Ignores holidays."""
    country = country_of(symbol)
    _, _, zone, opens, closes, days, *_ = COUNTRIES[country]
    now = datetime.now(ZoneInfo(zone))
    return now.weekday() in days and opens <= (now.hour, now.minute) < closes, now, country


def watchlist(country):
    """(top companies, rising companies) for a country."""
    if country == ALL:
        return WORLD_LEADERS, []
    entry = COUNTRIES[country]
    return entry[6], (entry[7] if len(entry) > 7 else [])


def search(query, country=ALL):
    """Find companies by name, optionally only in one country. Returns (listed, private)."""
    allowed = set(EXCHANGE_COUNTRY) if country == ALL else set(COUNTRIES[country][1])
    listed = []
    try:
        for q in yf.Search(query, max_results=15, news_count=0).quotes:
            if q.get("quoteType") == "EQUITY" and q.get("exchange") in allowed:
                c = EXCHANGE_COUNTRY[q["exchange"]]
                listed.append({"symbol": q["symbol"], "name": q.get("longname") or q.get("shortname") or q["symbol"],
                               "country": c, "flag": flag(c)})
    except Exception:
        pass   # if Yahoo search is down, we still try Wikipedia below
    private = None if listed else wikipedia_company(query)
    return listed, private


def wikipedia_company(query):
    """Look a (possibly private) company up on Wikipedia. Returns a short profile, or None."""
    try:
        found = requests.get(f"{WIKI}/w/api.php", headers=WIKI_HEADERS, timeout=20, params={
            "action": "query", "list": "search", "srsearch": f"{query} company", "srlimit": 1, "format": "json"}).json()
        title = found["query"]["search"][0]["title"]
        page = requests.get(f"{WIKI}/api/rest_v1/page/summary/{title.replace(' ', '_')}",
                            headers=WIKI_HEADERS, timeout=20).json()
        return {"name": page["title"], "about": page.get("extract", ""), "short": page.get("description", ""),
                "image": page.get("thumbnail", {}).get("source"), "url": page["content_urls"]["desktop"]["page"]}
    except Exception:
        return None


def is_us_sec(symbol):
    return "." not in symbol and get_cik(symbol) is not None


def company_name(symbol):
    if is_us_sec(symbol):
        return get_company_name(symbol)
    try:
        info = yf.Ticker(symbol).info
        return info.get("longName") or info.get("shortName") or symbol
    except Exception:
        return symbol


def quote(symbol):
    """Latest price numbers, converted from small coins (pence, cents) to the main currency."""
    fi = yf.Ticker(symbol).fast_info
    currency, divide = MINOR_UNITS.get(fi["currency"], (fi["currency"], 1))
    return {"price": fi["last_price"] / divide, "previous": fi["previous_close"] / divide,
            "high": fi["day_high"] / divide, "low": fi["day_low"] / divide,
            "market_cap": (fi["market_cap"] or 0) / divide, "currency": currency, "divide": divide}


def yearly_results(symbol):
    """Yearly revenue and net income: ([(year end, revenue, net income)], currency, source), oldest first.
    US companies: up to 20 years from SEC filings. Others: about 4 years from Yahoo Finance."""
    if is_us_sec(symbol):
        income = dict(get_history(symbol, "net_income"))
        return [(end, rev, income.get(end)) for end, rev in get_history(symbol, "revenue")], "USD", "SEC 10-K filings"
    ticker = yf.Ticker(symbol)
    table = ticker.income_stmt
    try:
        currency = ticker.info.get("financialCurrency")
    except Exception:   # Yahoo often refuses these details on cloud servers
        currency = None
    if not currency:    # fall back to the currency the shares trade in, never a guess of "USD"
        try:
            currency = MINOR_UNITS.get(ticker.fast_info["currency"], (ticker.fast_info["currency"], 1))[0]
        except Exception:
            currency = "USD"
    if table is None or table.empty or "Total Revenue" not in table.index:
        return [], currency, "Yahoo Finance"
    rows = []
    for year_end in table.columns:
        revenue = table.at["Total Revenue", year_end]
        income = table.at["Net Income", year_end] if "Net Income" in table.index else None
        if revenue == revenue:   # skip empty values (NaN is not equal to itself)
            rows.append((str(year_end)[:10], float(revenue), float(income) if income == income else None))
    return sorted(rows), currency, "annual reports via Yahoo Finance"


def money(amount, currency):
    """Format big money the way people read it: ₹1,234 Cr (crore) in India, $1.2 B, €3.4 T elsewhere."""
    if amount is None:
        return "—"
    if currency == "INR":
        crore = amount / 1e7
        return f"₹{crore / 1e5:,.2f} lakh Cr" if abs(crore) >= 1e5 else f"₹{crore:,.0f} Cr"
    sign = SYMBOLS.get(currency, currency + " ")
    for size, letter in ((1e12, "T"), (1e9, "B"), (1e6, "M")):
        if abs(amount) >= size:
            return f"{sign}{amount / size:,.2f} {letter}"
    return f"{sign}{amount:,.0f}"


def price(amount, currency):
    return f"{SYMBOLS.get(currency, currency + ' ')}{amount:,.2f}"


if __name__ == "__main__":
    print(len(COUNTRIES), "countries")
    for s in ["AZN.L", "NPN.JO", "TEVA.TA", "7203.T", "RELIANCE.NS", "AAPL"]:
        q = quote(s)
        print(s, country_of(s), price(q["price"], q["currency"]), money(q["market_cap"], q["currency"]), market_status(s)[0])
    print(search("toyota", "Japan")[0][:2])
    print(search("bank", "Saudi Arabia")[0][:2])
    print(yearly_results("7203.T")[1:], yearly_results("7203.T")[0][-1])


# ---------- The US dollar and world markets (from Market Insights) ----------
WORLD_MARKETS = {
    "^GSPC": "🇺🇸 S&P 500", "^IXIC": "🇺🇸 Nasdaq", "^N225": "🇯🇵 Nikkei 225",
    "^BSESN": "🇮🇳 Sensex", "^HSI": "🇭🇰 Hang Seng", "^STOXX50E": "🇪🇺 Euro Stoxx 50",
}
WORLD_CURRENCIES = {"EUR": "🇪🇺 Euro", "JPY": "🇯🇵 Japanese yen", "INR": "🇮🇳 Indian rupee",
                    "CNY": "🇨🇳 Chinese yuan", "GBP": "🇬🇧 British pound", "TWD": "🇹🇼 Taiwan dollar"}


def usd_rate(currency):
    """How many units of this currency 1 US dollar buys: now, a month ago and a year ago. None for USD."""
    if currency == "USD":
        return None
    try:
        hist = yf.Ticker(f"{currency}=X").history(period="1y")["Close"].dropna()
    except Exception:
        return None
    if hist.empty:
        return None
    month_ago = hist.iloc[-22] if len(hist) > 22 else hist.iloc[0]
    return {"now": float(hist.iloc[-1]), "month_ago": float(month_ago), "year_ago": float(hist.iloc[0])}


def world_overview():
    """Today's change for major stock markets, and the US dollar against major currencies."""
    markets = []
    for symbol, name in WORLD_MARKETS.items():
        try:
            close = yf.Ticker(symbol).history(period="5d")["Close"].dropna()
            if len(close) >= 2:
                markets.append((name, float(close.iloc[-1]), (close.iloc[-1] / close.iloc[-2] - 1) * 100))
        except Exception:
            pass
    currencies = []
    for code, name in WORLD_CURRENCIES.items():
        rate = usd_rate(code)
        if rate:
            currencies.append((name, code, rate["now"], (rate["now"] / rate["year_ago"] - 1) * 100))
    return markets, currencies
