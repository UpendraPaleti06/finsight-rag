# 📊 FinSight

A free public website for following companies around the world:

- Live share prices for companies in 41 countries, with the price in US dollars too
- Today's world stock markets, and the US dollar against major currencies
- Company growth: revenue, net income and growth per year
- What's happening: news mood bar, key highlights and a news timeline
- AI outlook: positive signs, risks and what to watch next
- An AI analyst that answers questions from official SEC filings and cites its sources
- Profiles of upcoming private companies (startups)

For learning and research only, not investment advice.

## How it works
- Prices and company results: Yahoo Finance and SEC filings
- News: Google News
- AI: open models through Groq's free API online, or Ollama on my Mac
- Website: Streamlit

## Run on my Mac
1. python3 -m venv .venv
2. .venv/bin/pip install -r requirements.txt
3. .venv/bin/streamlit run app.py

## Secrets (never uploaded)
Put these in `.streamlit/secrets.toml` on the Mac, or in the app's Secrets settings on Streamlit Cloud:

    GROQ_API_KEY = "your-groq-key"
    SEC_USER_AGENT = "Your Name your-email@example.com"
