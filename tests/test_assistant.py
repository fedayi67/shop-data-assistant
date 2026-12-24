import pandas as pd
import pytest

from assistant.answer import Assistant
from assistant.database import DB, UnsafeQuery, build, run
from assistant.questions import LIBRARY


@pytest.fixture(scope="session")
def bot():
    if not DB.exists():
        build()
    return Assistant()


@pytest.mark.parametrize("sql", [
    "DELETE FROM orders",
    "DROP TABLE orders",
    "UPDATE orders SET country = 'x'",
    "SELECT 1; DROP TABLE orders",
    "SELECT customer_id FROM orders",
    "SELECT * FROM orders",
    "SELECT COUNT(DISTINCT o.customer_id), o.customer_id FROM orders o",
    "SELECT 1 FROM orders WHERE customer_id = 17850",
    "SELECT name FROM sqlite_master",
    "ATTACH DATABASE '/tmp/x.db' AS x",
    "PRAGMA table_info(orders)",
    "",
])
def test_unsafe_queries_are_refused(bot, sql):
    with pytest.raises(UnsafeQuery):
        run(sql)


def test_endless_query_is_stopped(bot):
    with pytest.raises(UnsafeQuery):
        run("SELECT COUNT(*) FROM order_lines a, order_lines b, order_lines c", seconds=0.3)


def test_long_results_are_cut(bot):
    assert len(run("SELECT order_id FROM order_lines", max_rows=50)) == 50


def test_every_checked_query_runs(bot):
    for key, item in LIBRARY.items():
        assert not run(item, {"country": None, "month": None, "n": 5}).empty, key


def test_revenue_matches_pandas(bot):
    # a separate calculation straight from the source file
    df = pd.read_csv(DB.parent / "online_retail.csv.gz", dtype={"InvoiceNo": str, "StockCode": str})
    df = df.drop_duplicates()
    keep = (df["Country"] == "France") & ~df["InvoiceNo"].str.startswith("C") & (df["UnitPrice"] > 0)
    keep &= ~df["StockCode"].str.upper().str.strip().isin(["POST", "D", "M", "BANK CHARGES", "PADS", "DOT", "CRUK", "C2", "AMAZONFEE", "S", "B"])
    expected = (df["Quantity"] * df["UnitPrice"])[keep].sum()
    assert bot.ask("What was our revenue in France?").table.iloc[0, 0] == pytest.approx(expected, abs=0.02)


def test_details(bot):
    assert bot.details("top 3 products in the UK in May 2011") == {"country": "United Kingdom", "month": "2011-05", "n": 3}
    assert bot.details("how may I see orders")["month"] is None


def test_unknown_question_is_declined(bot):
    assert bot.ask("Tell me a joke").status == "unsure"


def test_model_written_sql_is_checked_too(bot, monkeypatch):
    monkeypatch.setattr("assistant.answer.write_sql", lambda q: "SELECT customer_id FROM orders")
    assert bot.ask("Tell me a joke", use_llm=True).status == "refused"
