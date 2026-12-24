"""Turn a question into a query. Works offline; a language model is optional."""
import json
import os
import re
import urllib.request
from dataclasses import dataclass

import pandas as pd

from .database import SCHEMA, UnsafeQuery, run
from .questions import FILLER, LIBRARY, WORD_IDEAS

MONTHS = ["january", "february", "march", "april", "may", "june", "july", "august", "september", "october", "november", "december"]
NICKNAMES = {"uk": "United Kingdom", "britain": "United Kingdom", "ireland": "EIRE", "usa": "USA", "holland": "Netherlands"}

@dataclass
class Answer:
    status: str  # "ok", "unsure" or "refused"
    message: str
    question_type: str | None = None
    sql: str | None = None
    params: dict | None = None
    table: pd.DataFrame | None = None


class Assistant:
    def __init__(self):
        self.countries = run("SELECT DISTINCT country FROM orders")["country"].tolist()

    def details(self, question):
        """Find the country, month and list length in the question."""
        text = question.lower()
        country = next((c for c in self.countries if re.search(rf"\b{re.escape(c.lower())}\b", text)), None)
        country = country or next((full for nick, full in NICKNAMES.items() if re.search(rf"\b{nick}\b", text)), None)
        # "may" is also a verb, so it needs "in", "for", "during" or a year next to it
        found = re.search(rf"\b(?:({'|'.join(m for m in MONTHS if m != 'may')})|(?:in|for|during) (may)|(may)(?= 201\d))\b", text)
        month = None
        if found:
            number = MONTHS.index(next(g for g in found.groups() if g)) + 1
            year = re.search(r"\b(201\d)\b", text)
            # the data runs from December 2010 to December 2011
            month = f"{year.group(1) if year else 2011}-{number:02d}"
        size = re.search(r"\b(?:top|best|first|biggest)\s+(\d{1,2})\b|\b(\d{1,2})\s+(?:products|items|countries|best|most|biggest)", text)
        n = int(next(g for g in size.groups() if g)) if size else 5
        return {"country": country, "month": month, "n": max(1, min(n, 50))}

    def understand(self, question):
        """Which checked query fits. Returns (query name, None) or (None, reason)."""
        text = question.lower().replace("\u2019", "'")
        for name in sorted([c.lower() for c in self.countries] + list(NICKNAMES), key=len, reverse=True):
            text = re.sub(rf"\b{re.escape(name)}\b", " ", text)
        words = [w for w in re.findall(r"[a-z']+", text) if w not in MONTHS]
        unknown = [w for w in words if w not in WORD_IDEAS and w not in FILLER]
        if unknown:
            return None, f"I don't know what \u201c{unknown[0]}\u201d means here."
        ideas = {WORD_IDEAS[w] for w in words if w in WORD_IDEAS}
        query = choose(ideas, words)
        return (query, None) if query else (None, "I couldn't tell what to calculate.")

    def ask(self, question, use_llm=False):
        key, reason = self.understand(question)
        if key:
            sql, params = LIBRARY[key], self.details(question)
        elif use_llm:
            key, sql, params = "written by the language model", write_sql(question), {}
        else:
            return Answer("unsure", f"{reason} Try asking about revenue, orders, products, countries, customers or cancellations.")
        try:
            table = run(sql, params)
        except UnsafeQuery as error:
            return Answer("refused", f"I didn't run that query: {error}", key, sql, params)
        return Answer("ok", f"{len(table)} rows", key, sql, params, table)


def choose(ideas, words):
    """Turn the ideas in a question into one query, most specific first."""
    counting = ("how" in words and "many" in words) or "number" in words or "count" in words
    if "cancelled" in ideas:
        return "cancellation_rate" if ideas <= {"cancelled", "orders"} else None
    if "hours" in ideas or "busy" in ideas or ("when" in words and "orders" in ideas):
        return "busiest_hours" if ideas <= {"hours", "busy", "orders", "customers"} else None
    if "average" in ideas:
        return "average_order" if ideas & {"orders", "money"} and ideas <= {"average", "orders", "money", "customers"} else None
    if "products" in ideas or "popular" in ideas or "units" in ideas:
        if counting or not ideas <= {"products", "popular", "units", "money", "orders", "customers"}:
            return None
        by_units = "units" in ideas or "popular" in ideas or (
            "money" in ideas and {"sold", "sell", "selling"} & set(words) and not {"revenue", "money", "value", "income"} & set(words))
        if by_units or not ideas & {"money"} and "make" not in words:
            return "top_products_units"
        return "top_products_revenue"
    if "monthly" in ideas or ("money" in ideas and {"change", "changed", "changes"} & set(words)):
        return "revenue_by_month" if ideas <= {"monthly", "money"} else None
    if "countries" in ideas or ("money" in ideas and "where" in words):
        return "revenue_by_country" if not counting and ideas <= {"countries", "money", "orders"} else None
    if "customers" in ideas:
        return "customer_count" if counting and "money" not in ideas else None
    if "orders" in ideas:
        return "order_count" if "money" not in ideas else None
    if "money" in ideas or ("make" in words and "we" in words):
        return "revenue" if not {"who", "when", "which"} & set(words) else None
    return None


def write_sql(question):
    """Ask any OpenAI-compatible model for SQL. Set LLM_URL, LLM_MODEL and LLM_API_KEY."""
    examples = "\n".join(f"{name}: {sql}" for name, sql in list(LIBRARY.items())[:4])
    prompt = (f"Write one SQLite SELECT for this database. Return only SQL, with no parameters.\n{SCHEMA}\n"
              f"In the examples, :country, :month and :n are placeholders. Write real values instead.\n{examples}")
    body = {"model": os.environ["LLM_MODEL"], "temperature": 0,
            "messages": [{"role": "system", "content": prompt}, {"role": "user", "content": question}]}
    request = urllib.request.Request(os.environ["LLM_URL"].rstrip("/") + "/chat/completions", json.dumps(body).encode(),
                                     {"Content-Type": "application/json", "Authorization": f"Bearer {os.environ['LLM_API_KEY']}"})
    with urllib.request.urlopen(request, timeout=60) as reply:
        text = json.load(reply)["choices"][0]["message"]["content"]
    return re.sub(r"^```\w*|```$", "", text.strip(), flags=re.M).strip().rstrip(";")
