# reports.py - Step 4: read a company's annual report (10-K) and search it by meaning (RAG)
import json
import re
from pathlib import Path

import numpy as np
import requests
from bs4 import BeautifulSoup

import ai_backend
from sec_data import HEADERS, get_cik

DATA_DIR = Path(__file__).with_name("data")   # downloaded reports and their "maps" are saved here
EMBED_MODEL = "nomic-embed-text"
CHUNK_WORDS = 200    # about one paragraph per chunk
OVERLAP = 40         # chunks share 40 words, so a sentence cut in half still appears whole somewhere
SECTION = re.compile(r"^Item\s+\d+[A-C]?\.?\s", re.IGNORECASE)   # headings like "Item 1A. Risk Factors"


# ---------- 1. GET the latest 10-K from the SEC ----------
def download_10k(ticker):
    cik = get_cik(ticker)
    filings = requests.get(f"https://data.sec.gov/submissions/CIK{cik:010d}.json",
                           headers=HEADERS, timeout=30).json()["filings"]["recent"]
    i = filings["form"].index("10-K")   # the newest annual report
    folder = filings["accessionNumber"][i].replace("-", "")
    url = f"https://www.sec.gov/Archives/edgar/data/{cik}/{folder}/{filings['primaryDocument'][i]}"
    soup = BeautifulSoup(requests.get(url, headers=HEADERS, timeout=60).text, "html.parser")
    for hidden in soup.find_all("ix:header"):   # hidden computer-only data, not readable text
        hidden.decompose()
    return soup.get_text("\n"), filings["reportDate"][i], url


# ---------- 2. CUT the report into overlapping chunks, remembering each chunk's section ----------
def make_chunks(text):
    chunks, words, section = [], [], "Introduction"
    for line in (l.strip() for l in text.splitlines()):
        if not line:
            continue
        if SECTION.match(line) and len(line) < 120:   # a new section starts here
            if words:
                chunks.append({"section": section, "text": " ".join(words)})
            words, section = [], line
        words += line.split()
        while len(words) >= CHUNK_WORDS:
            chunks.append({"section": section, "text": " ".join(words[:CHUNK_WORDS])})
            words = words[CHUNK_WORDS - OVERLAP:]
    if words:
        chunks.append({"section": section, "text": " ".join(words)})
    return [c for c in chunks if len(c["text"].split()) >= 30]   # skip tiny bits like the table of contents


# ---------- 3. MAP each piece of text to a list of numbers that captures its meaning ----------
def embed(texts):
    vectors = []
    for start in range(0, len(texts), 32):   # 32 at a time, so Ollama isn't overloaded
        import ollama
        vectors += ollama.embed(model=EMBED_MODEL, input=texts[start:start + 32], keep_alive="1h").embeddings
    vectors = np.array(vectors)
    return vectors / np.linalg.norm(vectors, axis=1, keepdims=True)   # same length, so we can compare fairly


# ---------- 4. STORE: build the index once, then reuse it from disk ----------
def load_index(ticker):
    """The report's chunks, plus their meaning-vectors when Ollama is available (on the Mac).
    On the website there's no Ollama, so vectors is None and we search by keywords instead."""
    ticker = ticker.upper()
    info_file, vectors_file = DATA_DIR / f"{ticker}.json", DATA_DIR / f"{ticker}.npy"
    if not info_file.exists():
        print(f"  (first time: reading {ticker}'s annual report, this takes a minute or two...)")
        text, year_end, url = download_10k(ticker)
        DATA_DIR.mkdir(exist_ok=True)
        info_file.write_text(json.dumps({"year_end": year_end, "url": url, "chunks": make_chunks(text)}))
    info = json.loads(info_file.read_text())
    if not ai_backend.local_available():
        return info, None
    if not vectors_file.exists():
        np.save(vectors_file, embed(["search_document: " + c["text"] for c in info["chunks"]]))
    return info, np.load(vectors_file)


WORD = re.compile(r"[a-z]{3,}")


def keyword_scores(chunks, question):
    """Score each chunk by the question's words it contains; rarer words count more (like a search engine)."""
    words = set(WORD.findall(question.lower()))
    docs = [WORD.findall(c["text"].lower()) for c in chunks]
    n = len(docs)
    scores = np.zeros(n)
    for w in words:
        has = np.array([d.count(w) for d in docs])
        found = (has > 0).sum()
        if found:
            scores += np.log(1 + n / found) * has / (has + 1.5)
    return scores


# ---------- 5. SEARCH: the tool the agent uses ----------
def search_reports(ticker: str, question: str) -> str:
    """
    Search a company's latest annual report (10-K) for written information, such as risks,
    strategy, products, competition or employees. Not for revenue or net income numbers.

    Args:
        ticker: The stock ticker, for example "AAPL" for Apple
        question: The specific topic, using the user's own words, for example "supply chain risks"

    Returns:
        The 4 most relevant passages from the report, each with its section for citing
    """
    if get_cik(ticker) is None:
        return f"Unknown ticker: {ticker}"
    info, vectors = load_index(ticker)
    if vectors is not None:
        question_vector = embed(["search_query: " + question])[0]
        scores = vectors @ question_vector          # how close each chunk's meaning is to the question
    else:
        scores = keyword_scores(info["chunks"], question)
    best = np.argsort(scores)[::-1][:4]             # the 4 closest chunks
    passages = [f"[{n}] ({ticker.upper()} 10-K, fiscal year ending {info['year_end']}, "
                f"{' '.join(info['chunks'][i]['section'].split())[:60]})\n{info['chunks'][i]['text']}"
                for n, i in enumerate(best, start=1)]
    return "\n\n".join(passages)


# Run this file by itself to test it
if __name__ == "__main__":
    print(search_reports("AAPL", "risks from depending on suppliers and manufacturing in other countries"))
