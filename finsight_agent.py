# finsight_agent.py - FinSight Agent: an AI agent with calculator, SEC data and report-search tools
import ai_backend
from predictor import describe as describe_outlook
from reports import search_reports    # Step 4: our third tool searches annual reports (RAG)
from sec_data import get_financials   # Step 3: our second tool lives in sec_data.py

def ai_available():
    """True when an AI can answer: Groq on the website, or Ollama on this computer."""
    return ai_backend.available()


MODEL = ai_backend.LOCAL_MODEL   # used on the Mac; the website uses Groq (see ai_backend.py)


# ---------- Part 1: The tool (a normal Python function) ----------
def calculate(a: float, b: float, operation: str) -> float:
    """
    Do exact maths on two numbers. Use this for ANY arithmetic.

    Args:
        a: The first number
        b: The second number
        operation: One of "add", "subtract", "multiply", "divide", "percent_change" (from a to b)

    Returns:
        The exact result
    """
    a, b = float(a), float(b)
    if operation == "add":
        return a + b
    if operation == "subtract":
        return a - b
    if operation == "multiply":
        return a * b
    if operation == "divide":
        return round(a / b, 2)
    if operation == "percent_change":
        return f"{round((b - a) / a * 100, 2)}%"
    return f"Unknown operation: {operation}"


def short_term_outlook(ticker: str) -> str:
    """
    Live short-term outlook for a share price: rise, drop or steady for the next minute, next hour and
    next trading day, with the chance of a rise, the likely price range and how accurate the method was in tests.
    Use this for ANY question about what a share price will do soon (next second, minute, hour, day, tomorrow).

    Args:
        ticker: The Yahoo Finance symbol, for example "NVDA" for Nvidia, "2330.TW" for TSMC in Taiwan, "RELIANCE.NS"

    Returns:
        The outlook for each time frame, in plain text
    """
    from companies import quote
    try:
        divide = quote(ticker)["divide"]
    except Exception:
        divide = 1.0
    return describe_outlook(ticker, divide)


def who_is_trading(ticker: str) -> str:
    """
    Who has been buying and selling a company's shares: trading volume and buying vs selling pressure for the
    last 10, 20 and 30 trading days, company insiders' buys and sales, and the biggest institutional owners.

    Args:
        ticker: The Yahoo Finance symbol, for example "NVDA" or "RELIANCE.NS"

    Returns:
        A plain-text summary
    """
    from investors import describe
    return describe(ticker)


# A "toolbox": tool name -> the function that does the work
TOOLS = {"calculate": calculate, "get_financials": get_financials, "search_reports": search_reports,
         "short_term_outlook": short_term_outlook, "who_is_trading": who_is_trading}


# ---------- Part 2: The agent loop (think -> use tool -> answer) ----------
def run_agent(question, show=print):
    """Answer a question. 'show' receives progress messages: print for the terminal, or the web page."""
    show(f"🙋 QUESTION: {question}")
    messages = [
        {"role": "system", "content": "You are FinSight, a financial research assistant. NEVER guess numbers. "
                                      "Work one step at a time and call only ONE tool per step:\n"
                                      "1. If the question is about a company's revenue or net income, FIRST call "
                                      "get_financials.\n"
                                      "2. THEN, if maths is needed, call calculate using the exact numbers from step 1.\n"
                                      "3. For written topics (risks, strategy, products, competition), call search_reports.\n"
                                      "4. For what a share price may do soon (next second, minute, hour or day), call "
                                      "short_term_outlook and answer clearly: Rise, Drop or Steady with the chance, "
                                      "the likely range and the tested accuracy. Say plainly these are statistics, "
                                      "not promises, and that seconds can't be predicted.\n"
                                      "For who has been buying or selling the shares, call who_is_trading.\n"
                                      "5. Finally answer in plain words. Cite passages like [1] and say numbers come "
                                      "from SEC 10-K filings. Only use facts the tools gave you."},
        {"role": "user", "content": question},
    ]

    for step in range(5):  # safety limit: at most 5 rounds
        # Ask the AI. We also show it the toolbox, so it knows the calculator exists.
        reply, text, calls = ai_backend.chat(messages, tools=[calculate, get_financials, search_reports, short_term_outlook, who_is_trading])
        messages.append(reply)

        # Did the AI decide to use a tool?
        if not calls:
            show(f"✅ FINAL ANSWER: {text}")
            return text

        for call_id, name, args in calls:
            show(f"🤔 AI decides: use the '{name}' tool with {args}")
            try:
                result = TOOLS[name](**args)
            except Exception as error:  # a broken tool must never crash the agent
                result = f"Tool error: {error}. Get the real numbers first, then try again."
            show(f"🧮 Tool result: {result}")
            # Hand the result back to the AI so it can finish its answer
            messages.append(ai_backend.tool_result(call_id, name, result))

    return "Sorry, I couldn't finish that question in 5 steps. Please try asking it more simply."


# ---------- Part 3: Try it (only when this file is run directly, not when app.py uses it) ----------
if __name__ == "__main__":
    run_agent("What are Apple's main supply chain risks?")
    run_agent("How fast did Apple's revenue grow last year, and what risks did it warn about?")
