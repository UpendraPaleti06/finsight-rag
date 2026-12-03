# ai_backend.py - one place that talks to the AI, so the rest of the app doesn't care where it runs.
#   Online (the public website): Groq's free API, which runs open models. Needs GROQ_API_KEY.
#   On the Mac without a key: Ollama, running qwen2.5:3b locally.
import inspect
import json
import os
import re
from pathlib import Path

import requests

GROQ_URL = "https://api.groq.com/openai/v1/chat/completions"
GROQ_MODELS = ["openai/gpt-oss-120b", "openai/gpt-oss-20b", "qwen/qwen3.8-27b"]   # best first, then backups
LOCAL_MODEL = "qwen2.5:3b"   # tested: much better at using tools than llama3.2 (same size)


def _groq_key():
    """The Groq key: from Streamlit secrets online, from the environment, or from the private .env file."""
    try:
        import streamlit as st
        if "GROQ_API_KEY" in st.secrets:
            return st.secrets["GROQ_API_KEY"]
    except Exception:
        pass
    if os.environ.get("GROQ_API_KEY"):
        return os.environ["GROQ_API_KEY"]
    env_file = Path(__file__).with_name(".env")
    if env_file.exists():
        for line in env_file.read_text().splitlines():
            if line.startswith("GROQ_API_KEY="):
                return line.split("=", 1)[1].strip()
    return None


def using_groq():
    return bool(_groq_key())


def local_available():
    try:
        import ollama
        return any(m.model.startswith(LOCAL_MODEL) for m in ollama.list().models)
    except Exception:
        return False


def available():
    """True when some AI can answer: Groq online, or Ollama on this computer."""
    return using_groq() or local_available()


def model_label():
    return "an open AI model via Groq" if using_groq() else f"{LOCAL_MODEL} on this Mac"


def tool_schema(func):
    """Describe a Python function as a tool, from its type hints and docstring (the same info Ollama reads)."""
    doc = inspect.getdoc(func) or ""
    summary = doc.split("\n\n")[0].replace("\n", " ").strip()
    arg_help = dict(re.findall(r"^\s*(\w+): (.+)$", doc.split("Args:")[1].split("Returns:")[0], re.M)) if "Args:" in doc else {}
    types = {str: "string", float: "number", int: "integer", bool: "boolean"}
    params = inspect.signature(func).parameters
    return {"type": "function", "function": {
        "name": func.__name__, "description": summary,
        "parameters": {"type": "object", "required": list(params),
                       "properties": {n: {"type": types.get(p.annotation, "string"), "description": arg_help.get(n, "")}
                                      for n, p in params.items()}}}}


def chat(messages, tools=None):
    """Send a conversation to the AI.
    Returns (message to append to the conversation, text reply, list of tool calls as (id, name, arguments))."""
    if using_groq():
        body = {"messages": messages, "temperature": 0.2}
        if tools:
            body["tools"] = [tool_schema(f) for f in tools]
        for model in GROQ_MODELS:
            r = requests.post(GROQ_URL, headers={"Authorization": f"Bearer {_groq_key()}"},
                              json={"model": model, **body}, timeout=90)
            if r.status_code == 200:
                msg = r.json()["choices"][0]["message"]
                calls = [(c["id"], c["function"]["name"], json.loads(c["function"]["arguments"] or "{}"))
                         for c in msg.get("tool_calls") or []]
                keep = {"role": "assistant", "content": msg.get("content") or ""}
                if msg.get("tool_calls"):
                    keep["tool_calls"] = msg["tool_calls"]
                return keep, msg.get("content") or "", calls
            if r.status_code == 429:
                raise RuntimeError("The AI has reached today's free limit. Please try again later.")
        raise RuntimeError("The AI is not available right now. Please try again later.")

    import ollama
    response = ollama.chat(model=LOCAL_MODEL, messages=messages, tools=tools, keep_alive="1h")
    calls = [(None, c.function.name, c.function.arguments) for c in response.message.tool_calls or []]
    return response.message, response.message.content or "", calls


def tool_result(call_id, name, result):
    """The message that hands a tool's result back to the AI."""
    if using_groq():
        return {"role": "tool", "tool_call_id": call_id, "content": str(result)}
    return {"role": "tool", "content": str(result), "tool_name": name}


def ask(prompt):
    """One question, one answer, no tools."""
    return chat([{"role": "user", "content": prompt}])[1]
