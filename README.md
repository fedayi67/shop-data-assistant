# Shop data assistant

Ask a shop's sales database a question in plain English, such as "top 5 products by revenue in Germany in November".

A wrong number is worse than no number. So the assistant only answers when it understands every word, it shows how it got the answer, and it can't change or leak data.

I worked on a database chatbot for an e-commerce company. **This is new code on public data.** It contains no company code, data or results.

## Results

I wrote 33 test questions after building the final version, and ran them once:

| | Result |
|---|---|
| Questions it should answer | **17 of 23 correct**, 6 declined |
| Questions the data can't answer | **10 of 10 declined** |
| Wrong answers given | **0** |

The 6 declined questions used words it doesn't know yet, such as "rank" and "usually". I left them out of its word list so the score stays honest. I wrote the questions myself, so real users may do worse.

**My first version was worse.** It picked the most similar known question, and gave 9 wrong answers to 29 questions. Asked "How many staff do we have?", it gave the number of orders. That is why I changed the design.

## How it works

1. **Understand:** every word must be a known idea (such as "revenue" or "country"), a small word, a country or a month. If not, it says which word it didn't understand.
2. **Pick a query:** the ideas choose one of 10 checked SQL queries. The country and month are passed as parameters, never pasted into the SQL.
3. **Run safely:** the database is opened read-only, and SQLite itself blocks changes, other tables and customer numbers. Slow queries stop after 5 seconds.
4. **Show the work:** the app shows the SQL behind each answer.

## Optional: add a language model

A language model can try the questions the assistant doesn't know. It works with any OpenAI-compatible service: set `LLM_URL`, `LLM_MODEL` and `LLM_API_KEY`. Its SQL goes through the same safety checks.

**I tested the safety checks on model-written SQL, but I haven't measured how accurate a model's answers are.**

## Run it

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
pytest                     # 19 tests, 12 of them try to break the safety rules
python evaluate.py         # scores the test questions
streamlit run app.py
```

Use Python 3.12 or newer. The database is built the first time you run it.

## Data

[Online Retail](https://archive.ics.uci.edu/dataset/352/online+retail), Daqing Chen, UCI Machine Learning Repository, CC BY 4.0. A UK gift shop, December 2010 to December 2011. I removed duplicate lines, postage and fees.
