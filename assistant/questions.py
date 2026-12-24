"""Checked queries, and the words the assistant understands."""

SALES = "FROM orders o JOIN order_lines l USING (order_id) WHERE o.cancelled = 0"
FILTER = "AND (:country IS NULL OR o.country = :country) AND (:month IS NULL OR substr(o.ordered_at, 1, 7) = :month)"

LIBRARY = {
    "revenue": f"SELECT ROUND(SUM(l.quantity * l.unit_price), 2) AS revenue_gbp {SALES} {FILTER}",
    "order_count": f"SELECT COUNT(DISTINCT o.order_id) AS orders {SALES} {FILTER}",
    "top_products_revenue": f"SELECT p.name AS product, ROUND(SUM(l.quantity * l.unit_price), 2) AS revenue_gbp "
               f"FROM orders o JOIN order_lines l USING (order_id) JOIN products p USING (product_id) WHERE o.cancelled = 0 "
               f"{FILTER} GROUP BY p.product_id ORDER BY revenue_gbp DESC LIMIT :n",
    "top_products_units": f"SELECT p.name AS product, SUM(l.quantity) AS units "
               f"FROM orders o JOIN order_lines l USING (order_id) JOIN products p USING (product_id) WHERE o.cancelled = 0 "
               f"{FILTER} GROUP BY p.product_id ORDER BY units DESC LIMIT :n",
    "revenue_by_country": f"SELECT o.country, ROUND(SUM(l.quantity * l.unit_price), 2) AS revenue_gbp {SALES} {FILTER} "
               f"GROUP BY o.country ORDER BY revenue_gbp DESC LIMIT :n",
    "revenue_by_month": f"SELECT substr(o.ordered_at, 1, 7) AS month, ROUND(SUM(l.quantity * l.unit_price), 2) AS revenue_gbp "
               f"{SALES} {FILTER} GROUP BY month ORDER BY month",
    "average_order": f"SELECT ROUND(SUM(l.quantity * l.unit_price) / COUNT(DISTINCT o.order_id), 2) AS average_order_gbp {SALES} {FILTER}",
    "customer_count": f"SELECT COUNT(DISTINCT o.customer_id) AS customers {SALES} {FILTER}",
    "cancellation_rate": f"SELECT ROUND(100.0 * SUM(o.cancelled) / COUNT(*), 1) AS cancelled_percent FROM orders o WHERE 1 = 1 {FILTER}",
    "busiest_hours": f"SELECT CAST(substr(o.ordered_at, 12, 2) AS INTEGER) AS hour, COUNT(*) AS orders FROM orders o "
               f"WHERE o.cancelled = 0 {FILTER} GROUP BY hour ORDER BY orders DESC LIMIT :n",
}

# Each word points to one idea. A question with a word that is in neither list is not answered.
IDEAS = {
    "money": "revenue income sales sale turnover earn earned earning earnings money cash value sold sell selling take takings "
             "worth spend spent gbp pounds",
    "orders": "order orders ordered ordering purchase purchases transactions invoices",
    "customers": "customer customers buyer buyers shopper shoppers client clients people",
    "units": "units unit quantity quantities pieces volume",
    "products": "product products item items goods",
    "countries": "country countries market markets nation nations",
    "monthly": "monthly month months trend",
    "hours": "hour hours hourly",
    "average": "average mean typical typically",
    "cancelled": "cancel cancels cancelled canceled cancellation cancellations returned",
    "popular": "popular bestselling bestseller bestsellers",
    "busy": "busy busiest peak",
}
WORD_IDEAS = {word: idea for idea, words in IDEAS.items() for word in words.split()}
FILLER = set("""a an and are as at be been biggest bought bring brings brought buy buys by came can come comes count did different do does
during each find first for from generate generated get gets give had has have highest how i in is it largest list made make makes many
me most much number of off often on one our over overall per percent percentage placed please rate see share shop show since that the
their them there these they this time times top total unique up us was we were what when where which who with best big large
how's what's day changed change changes out""".split())
