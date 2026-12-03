# finsight_agent.py - FinSight Agent: an AI agent with calculator, SEC data and report-search tools
import ollama

from reports import search_reports    # Step 4: our third tool searches annual reports (RAG)
from sec_data import get_financials   # Step 3: our second tool lives in sec_data.py

def ai_available():
    """True when Ollama is running on this computer. It isn't on the free website, so AI features switch off there."""
    try:
        return any(m.model.startswith(MODEL) for m in ollama.list().models)
    except Exception:
        return False


MODEL = "qwen2.5:3b"   # tested: much better at using tools than llama3.2 (same size)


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


# A "toolbox": tool name -> the function that does the work
TOOLS = {"calculate": calculate, "get_financials": get_financials, "search_reports": search_reports}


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
                                      "4. Finally answer in plain words. Cite passages like [1] and say numbers come "
                                      "from SEC 10-K filings. Only use facts the tools gave you."},
        {"role": "user", "content": question},
    ]

    for step in range(5):  # safety limit: at most 5 rounds
        # Ask the AI. We also show it the toolbox, so it knows the calculator exists.
        response = ollama.chat(model=MODEL, messages=messages,
                               tools=[calculate, get_financials, search_reports], keep_alive="1h")
        messages.append(response.message)

        # Did the AI decide to use a tool?
        if not response.message.tool_calls:
            show(f"✅ FINAL ANSWER: {response.message.content}")
            return response.message.content

        for call in response.message.tool_calls:
            name, args = call.function.name, call.function.arguments
            show(f"🤔 AI decides: use the '{name}' tool with {args}")
            try:
                result = TOOLS[name](**args)
            except Exception as error:  # a broken tool must never crash the agent
                result = f"Tool error: {error}. Get the real numbers first, then try again."
            show(f"🧮 Tool result: {result}")
            # Hand the result back to the AI so it can finish its answer
            messages.append({"role": "tool", "content": str(result), "tool_name": name})

    return "Sorry, I couldn't finish that question in 5 steps. Please try asking it more simply."


# ---------- Part 3: Try it (only when this file is run directly, not when app.py uses it) ----------
if __name__ == "__main__":
    run_agent("What are Apple's main supply chain risks?")
    run_agent("How fast did Apple's revenue grow last year, and what risks did it warn about?")
