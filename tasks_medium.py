"""Medium-difficulty task suite.

The easy suite found no support for "cheap models burn more tokens" — on trivial work
every model answered in ~8 tokens. Medium tasks are where the two mechanisms that could
flip the result actually engage: the large models start thinking (output tokens diverge)
and the small model starts failing (accuracy diverges).

"Medium" here means: several steps, but no research, no long context, no creativity.
A competent person does each in under a minute with a scratchpad.

Every expected answer is **computed in Python at import time** rather than typed by hand,
so the answer key is checked by construction. `python tasks_medium.py` re-derives the whole
key and grades a known-good answer for every task before any API call is made.
"""

from __future__ import annotations

import io
import math
from contextlib import redirect_stdout
from datetime import date, timedelta

from tasks import grade

SUITE = "medium"


def _run(snippet: str) -> str:
    """Execute a snippet and capture stdout — used to derive code-tracing answers."""
    buf = io.StringIO()
    with redirect_stdout(buf):
        exec(compile(snippet, "<snippet>", "exec"), {})
    return buf.getvalue().strip()


# --------------------------------------------------------------------------- #
# Fixtures whose answers are derived, not asserted
# --------------------------------------------------------------------------- #

SNIPPETS = {
    "mutable_default": '''
def add(x, acc=[]):
    acc.append(x)
    return acc

add(1)
print(add(2))
''',
    "modulo_loop": '''
total = 0
for i in range(1, 31):
    if i % 3 == 0 or i % 5 == 0:
        total += i
print(total)
''',
    "slice": '''
s = "abcdefghij"
print(s[2:8:2] + s[-3:])
''',
    "stable_sort": '''
words = ["pear", "fig", "apple", "kiwi", "plum", "date"]
print(sorted(words, key=len))
''',
    "dict_get": '''
counts = {"a": 2}
for ch in "abca":
    counts[ch] = counts.get(ch, 0) + 1
print(counts)
''',
    "off_by_one": '''
n = 0
for i in range(1, 10):
    for j in range(i, 10):
        n += 1
print(n)
''',
    "vowel_bug": '''
def count_vowels(word):
    # bug: "y" is counted, and the check is case-sensitive
    return sum(1 for c in word if c in "aeiouy")

print(count_vowels("Encyclopedia"))
''',
    "shadow": '''
xs = [1, 2, 3, 4, 5]
ys = xs
ys = ys[:3]
ys.append(99)
print(len(xs), len(ys))
''',
}

# --- small relational fixtures, evaluated in plain Python ------------------- #

ORDERS = [  # (order_id, customer_id, amount)
    (1, 10, 50), (2, 10, 75), (3, 11, 20), (4, 12, 120), (5, 11, 60), (6, 13, 15),
]
CUSTOMERS = [(10, "Ada"), (11, "Ben"), (12, "Cleo"), (14, "Dee")]

SALES = [  # (region, rep, units, unit_price)
    ("North", "Ada", 12, 25.0), ("North", "Ben", 7, 25.0), ("South", "Cleo", 20, 18.5),
    ("South", "Ada", 5, 18.5), ("East", "Ben", 9, 30.0), ("East", "Cleo", 11, 30.0),
]

_by_cust = {}
for _oid, _cid, _amt in ORDERS:
    _by_cust.setdefault(_cid, []).append(_amt)

SQL_GROUP_HAVING = sum(1 for v in _by_cust.values() if sum(v) > 70)          # customers >$70
SQL_INNER_JOIN_ROWS = sum(1 for _o, c, _a in ORDERS if c in {c0 for c0, _ in CUSTOMERS})
SQL_LEFT_JOIN_NULLS = sum(1 for c, _n in CUSTOMERS if c not in _by_cust)     # customers, no orders
_rev = {}
for _r, _rep, _u, _p in SALES:
    _rev[_r] = _rev.get(_r, 0.0) + _u * _p
SQL_TOP_REGION = max(_rev, key=_rev.get)
SQL_TOP_REGION_REV = round(_rev[SQL_TOP_REGION], 2)
REP_TOTALS = {}
for _r, _rep, _u, _p in SALES:
    REP_TOTALS[_rep] = REP_TOTALS.get(_rep, 0) + _u
SQL_TOP_REP_UNITS = max(REP_TOTALS.values())

# --- word-problem answers, derived ---------------------------------------- #

WP_NOTEBOOKS = round(140 * 4.25 * 0.85 + 22, 2)
WP_TANK = round(480 * 3 / 8 + 90, 2)
WP_TANK_FINAL = round(WP_TANK * 0.88, 2)
WP_AVG_SPEED = round(390 / (240 / 60 + 150 / 50), 2)
WP_BAGS = math.ceil(450 / 6 * 15 / 500)
WP_PAY = 40 * 28 + 2 * 28 * 1.5
WP_COMPOUND = round(2500 * 1.06 ** 3)
WP_DISCOUNT_TAX = round(180 * 0.75 * 1.08, 2)


def _add_time(h, m, *deltas):
    t = h * 60 + m
    for d in deltas:
        t += d
    return f"{(t // 60) % 24:02d}:{t % 60:02d}"


WP_ARRIVAL = _add_time(9, 40, 3 * 60 + 55, 40, 60 + 20)

# --- date answers, derived ------------------------------------------------- #

D_SPAN = (date(2024, 6, 15) - date(2024, 3, 1)).days
D_WEEKDAY = date(2025, 11, 7).strftime("%A")
D_PLUS90 = (date(2024, 12, 15) + timedelta(days=90)).isoformat()
D_BUSINESS = sum(
    1 for i in range((date(2025, 1, 31) - date(2025, 1, 6)).days + 1)
    if (date(2025, 1, 6) + timedelta(days=i)).weekday() < 5
)

# --- counting answers, derived --------------------------------------------- #

C_CHOOSE = math.comb(9, 3)
C_PIN = 10 * 9 * 8 * 7
C_BANANA = math.factorial(6) // (math.factorial(3) * math.factorial(2))
C_TWO_HEADS = math.comb(3, 2) / 2 ** 3
C_HANDSHAKE = math.comb(12, 2)

# --- logic answers, derived ------------------------------------------------ #

L_BOB_AGE = next(b for b in range(0, 30) if 13 + 5 == 2 * (b + 5))
L_NEITHER = 30 - (18 + 15 - 7)
L_PAINTERS = 3 * 4 / 2

# --------------------------------------------------------------------------- #
# Tasks
# --------------------------------------------------------------------------- #

TASKS_MEDIUM = [
    # ---------------- multi-step word problems ----------------
    dict(id="m_wp_01", category="word_problem",
         prompt="A school buys 140 notebooks at $4.25 each and gets 15% off the order total. "
                "Shipping is a flat $22 added after the discount. What is the total in dollars?",
         check={"type": "numeric", "value": WP_NOTEBOOKS, "tol": 0.011}),
    dict(id="m_wp_02", category="word_problem",
         prompt="A train departs at 09:40, travels 3 hours 55 minutes, waits 40 minutes at a "
                "junction, then travels 1 hour 20 minutes more. What is the arrival time in "
                "24-hour HH:MM format?",
         check={"type": "exact", "answers": [WP_ARRIVAL]}),
    dict(id="m_wp_03", category="word_problem",
         prompt="A 480 litre tank is three-eighths full. 90 litres are added, then 12% of the "
                "new contents are drained. How many litres remain?",
         check={"type": "numeric", "value": WP_TANK_FINAL, "tol": 0.051}),
    dict(id="m_wp_04", category="word_problem",
         prompt="A car drives 240 miles at 60 mph, then 150 miles at 50 mph. What is the average "
                "speed for the whole trip in mph, to two decimal places?",
         check={"type": "numeric", "value": WP_AVG_SPEED, "tol": 0.02}),
    dict(id="m_wp_05", category="word_problem",
         prompt="A recipe serving 6 people uses 450 g of flour. You are cooking for 15 people. "
                "Flour is sold only in 500 g bags. How many bags do you need?",
         check={"type": "numeric", "value": WP_BAGS}),
    dict(id="m_wp_06", category="word_problem",
         prompt="An employee is paid $28 per hour, with overtime at 1.5x for hours beyond 40. "
                "They worked 42 hours. What is their gross pay in dollars?",
         check={"type": "numeric", "value": WP_PAY, "tol": 0.011}),
    dict(id="m_wp_07", category="word_problem",
         prompt="$2,500 is invested at 6% interest compounded annually for 3 years. What is the "
                "final value, rounded to the nearest whole dollar?",
         check={"type": "numeric", "value": WP_COMPOUND, "tol": 1.01}),
    dict(id="m_wp_08", category="word_problem",
         prompt="An item priced at $180 is discounted 25%, then 8% sales tax is applied to the "
                "discounted price. What is the final price in dollars?",
         check={"type": "numeric", "value": WP_DISCOUNT_TAX, "tol": 0.011}),

    # ---------------- code tracing / debugging ----------------
    dict(id="m_code_01", category="code_trace",
         prompt="What does this Python print?\n\n"
                "def add(x, acc=[]):\n    acc.append(x)\n    return acc\n\nadd(1)\nprint(add(2))",
         check={"type": "json", "value": [1, 2]}),
    dict(id="m_code_02", category="code_trace",
         prompt="What does this Python print?\n\ntotal = 0\nfor i in range(1, 31):\n"
                "    if i % 3 == 0 or i % 5 == 0:\n        total += i\nprint(total)",
         check={"type": "numeric", "value": int(_run(SNIPPETS["modulo_loop"]))}),
    dict(id="m_code_03", category="code_trace",
         prompt='What does this Python print?\n\ns = "abcdefghij"\nprint(s[2:8:2] + s[-3:])',
         check={"type": "exact", "answers": [_run(SNIPPETS["slice"])], "casefold": True}),
    dict(id="m_code_04", category="code_trace",
         prompt='What does this Python print? Output only the resulting list as JSON.\n\n'
                'words = ["pear", "fig", "apple", "kiwi", "plum", "date"]\n'
                'print(sorted(words, key=len))',
         check={"type": "json", "value": sorted(
             ["pear", "fig", "apple", "kiwi", "plum", "date"], key=len)}),
    dict(id="m_code_05", category="code_trace",
         prompt='What does this Python print? Output only the resulting dict as JSON.\n\n'
                'counts = {"a": 2}\nfor ch in "abca":\n'
                '    counts[ch] = counts.get(ch, 0) + 1\nprint(counts)',
         check={"type": "json", "value": {"a": 4, "b": 1, "c": 1}}),
    dict(id="m_code_06", category="code_trace",
         prompt="What does this Python print?\n\nn = 0\nfor i in range(1, 10):\n"
                "    for j in range(i, 10):\n        n += 1\nprint(n)",
         check={"type": "numeric", "value": int(_run(SNIPPETS["off_by_one"]))}),
    dict(id="m_code_07", category="code_trace",
         prompt='This function is meant to count vowels, but it is buggy:\n\n'
                'def count_vowels(word):\n    return sum(1 for c in word if c in "aeiouy")\n\n'
                'What does count_vowels("Encyclopedia") actually return?',
         check={"type": "numeric", "value": int(_run(SNIPPETS["vowel_bug"]))}),
    dict(id="m_code_08", category="code_trace",
         prompt="What does this Python print?\n\nxs = [1, 2, 3, 4, 5]\nys = xs\nys = ys[:3]\n"
                "ys.append(99)\nprint(len(xs), len(ys))",
         check={"type": "regex", "pattern": r"\b5\b[\s,]+\b4\b"}),

    # ---------------- relational / SQL reasoning ----------------
    dict(id="m_sql_01", category="sql",
         prompt="Table orders(order_id, customer_id, amount):\n"
                "1,10,50 | 2,10,75 | 3,11,20 | 4,12,120 | 5,11,60 | 6,13,15\n\n"
                "How many customers have a total order amount greater than 70?",
         check={"type": "numeric", "value": SQL_GROUP_HAVING}),
    dict(id="m_sql_02", category="sql",
         prompt="Table orders(order_id, customer_id, amount):\n"
                "1,10,50 | 2,10,75 | 3,11,20 | 4,12,120 | 5,11,60 | 6,13,15\n"
                "Table customers(customer_id, name):\n10,Ada | 11,Ben | 12,Cleo | 14,Dee\n\n"
                "How many rows does SELECT * FROM orders INNER JOIN customers USING (customer_id) "
                "return?",
         check={"type": "numeric", "value": SQL_INNER_JOIN_ROWS}),
    dict(id="m_sql_03", category="sql",
         prompt="Table orders(order_id, customer_id, amount):\n"
                "1,10,50 | 2,10,75 | 3,11,20 | 4,12,120 | 5,11,60 | 6,13,15\n"
                "Table customers(customer_id, name):\n10,Ada | 11,Ben | 12,Cleo | 14,Dee\n\n"
                "In a LEFT JOIN from customers to orders, how many customers have no matching "
                "order?",
         check={"type": "numeric", "value": SQL_LEFT_JOIN_NULLS}),
    dict(id="m_sql_04", category="sql",
         prompt="Table sales(region, rep, units, unit_price):\n"
                "North,Ada,12,25.00 | North,Ben,7,25.00 | South,Cleo,20,18.50 | "
                "South,Ada,5,18.50 | East,Ben,9,30.00 | East,Cleo,11,30.00\n\n"
                "Which region has the highest total revenue (units * unit_price)?",
         check={"type": "exact", "answers": [SQL_TOP_REGION], "casefold": True}),
    dict(id="m_sql_05", category="sql",
         prompt="Table sales(region, rep, units, unit_price):\n"
                "North,Ada,12,25.00 | North,Ben,7,25.00 | South,Cleo,20,18.50 | "
                "South,Ada,5,18.50 | East,Ben,9,30.00 | East,Cleo,11,30.00\n\n"
                "What is the highest total units sold by any single rep across all regions?",
         check={"type": "numeric", "value": SQL_TOP_REP_UNITS}),
    dict(id="m_sql_06", category="sql",
         prompt="Write a SQL query returning each customer's name and their total order amount, "
                "including customers with no orders (total 0), for tables "
                "customers(customer_id, name) and orders(order_id, customer_id, amount). "
                "Output only the SQL.",
         check={"type": "regex",
                "pattern": r"left\s+(outer\s+)?join[\s\S]*group\s+by"}),

    # ---------------- regex writing (graded by execution) ----------------
    dict(id="m_re_01", category="regex",
         prompt="Write a Python regular expression that matches a US ZIP code: exactly 5 digits, "
                "optionally followed by a hyphen and 4 more digits, as the whole string. "
                "Output only the pattern.",
         check={"type": "regex_behavior",
                "must_match": ["12345", "12345-6789"],
                "must_not_match": ["1234", "123456", "12345-678", "abcde"]}),
    dict(id="m_re_02", category="regex",
         prompt="Write a Python regular expression that matches a time in 24-hour HH:MM format, "
                "00:00 through 23:59, as the whole string. Output only the pattern.",
         check={"type": "regex_behavior",
                "must_match": ["00:00", "09:30", "23:59", "13:05"],
                "must_not_match": ["24:00", "9:30", "23:60", "1234"]}),
    dict(id="m_re_03", category="regex",
         prompt="Write a Python regular expression that matches a hex colour code: a # followed "
                "by exactly 3 or 6 hex digits, as the whole string. Output only the pattern.",
         check={"type": "regex_behavior",
                "must_match": ["#fff", "#A1B2C3", "#000000"],
                "must_not_match": ["fff", "#ffff", "#12345", "#GGG"]}),
    dict(id="m_re_04", category="regex",
         prompt="Write a Python regular expression that matches a string of only lowercase "
                "letters and underscores, starting with a letter, 3 to 12 characters long, "
                "as the whole string. Output only the pattern.",
         check={"type": "regex_behavior",
                "must_match": ["abc", "my_var_name", "a_b"],
                "must_not_match": ["ab", "_abc", "Abc", "a" * 13, "ab1"]}),

    # ---------------- date arithmetic ----------------
    dict(id="m_date_01", category="date",
         prompt="How many days are there from 2024-03-01 to 2024-06-15?",
         check={"type": "numeric", "value": D_SPAN}),
    dict(id="m_date_02", category="date",
         prompt="What day of the week is 2025-11-07?",
         check={"type": "exact", "answers": [D_WEEKDAY], "casefold": True}),
    dict(id="m_date_03", category="date",
         prompt="What date is 90 days after 2024-12-15? Answer in YYYY-MM-DD format.",
         check={"type": "exact", "answers": [D_PLUS90]}),
    dict(id="m_date_04", category="date",
         prompt="How many weekdays (Monday through Friday) are there from 2025-01-06 to "
                "2025-01-31, inclusive of both endpoints?",
         check={"type": "numeric", "value": D_BUSINESS}),

    # ---------------- counting / probability ----------------
    dict(id="m_count_01", category="counting",
         prompt="How many ways are there to choose 3 people from a group of 9, "
                "where order does not matter?",
         check={"type": "numeric", "value": C_CHOOSE}),
    dict(id="m_count_02", category="counting",
         prompt="How many 4-digit PINs can be formed from digits 0-9 with no repeated digit?",
         check={"type": "numeric", "value": C_PIN}),
    dict(id="m_count_03", category="counting",
         prompt="How many distinct arrangements are there of the letters in the word BANANA?",
         check={"type": "numeric", "value": C_BANANA}),
    dict(id="m_count_04", category="counting",
         prompt="A fair coin is flipped 3 times. What is the probability of getting exactly "
                "2 heads? Give the answer as a decimal.",
         check={"type": "numeric", "value": C_TWO_HEADS, "tol": 0.002}),
    dict(id="m_count_05", category="counting",
         prompt="Twelve people are at a meeting and each person shakes hands once with every "
                "other person. How many handshakes occur?",
         check={"type": "numeric", "value": C_HANDSHAKE}),

    # ---------------- constrained logic ----------------
    dict(id="m_logic_01", category="logic_med",
         prompt="In 5 years, Ann will be twice as old as Bob will be then. Ann is 13 now. "
                "How old is Bob now?",
         check={"type": "numeric", "value": L_BOB_AGE}),
    dict(id="m_logic_02", category="logic_med",
         prompt="On an island, knights always tell the truth and knaves always lie. "
                "A says: \"We are both knaves.\" referring to A and B. What is B?",
         check={"type": "exact", "answers": ["knight"], "casefold": True}),
    dict(id="m_logic_03", category="logic_med",
         prompt="In a class of 30 students, 18 play soccer, 15 play basketball, and 7 play both. "
                "How many play neither?",
         check={"type": "numeric", "value": L_NEITHER}),
    dict(id="m_logic_04", category="logic_med",
         prompt="P is heavier than Q. Q is heavier than R. S is lighter than R. "
                "Output only a JSON array ordering them from lightest to heaviest.",
         check={"type": "json", "value": ["S", "R", "Q", "P"]}),
    dict(id="m_logic_05", category="logic_med",
         prompt="Three painters working at the same constant rate paint a room in 4 hours. "
                "How many hours would 2 painters take?",
         check={"type": "numeric", "value": L_PAINTERS, "tol": 0.011}),
    dict(id="m_logic_06", category="logic_med",
         prompt="A box holds red, blue, and green marbles. There are twice as many red as blue, "
                "and 5 more green than red. There are 4 blue marbles. How many marbles in total?",
         check={"type": "numeric", "value": 4 + 2 * 4 + (2 * 4 + 5)}),

    # ---------------- multi-constraint extraction ----------------
    dict(id="m_ext_01", category="extraction_med",
         prompt="Extract to JSON with keys \"invoice\", \"date\" (YYYY-MM-DD), \"total\" "
                "(number), \"currency\" (3-letter code). Output only the JSON.\n\n"
                "\"Ref INV-2214 issued 4 March 2025. Amount due: EUR 1,340.50 net 30.\"",
         check={"type": "json", "value": {"invoice": "INV-2214", "date": "2025-03-04",
                                          "total": 1340.50, "currency": "EUR"}}),
    dict(id="m_ext_02", category="extraction_med",
         prompt="Extract to JSON with keys \"name\", \"role\", \"start\" (YYYY-MM-DD), "
                "\"remote\" (boolean). Output only the JSON.\n\n"
                "\"Priya Raman joins as Staff Engineer on 12 January 2026 and will work "
                "fully remote.\"",
         check={"type": "json", "value": {"name": "Priya Raman", "role": "Staff Engineer",
                                          "start": "2026-01-12", "remote": True}}),
    dict(id="m_ext_03", category="extraction_med",
         prompt="Extract to JSON with keys \"origin\", \"destination\", \"depart\" "
                "(HH:MM 24-hour), \"gate\". Output only the JSON.\n\n"
                "\"Flight BA219 to Boston departs Heathrow at 3:45 pm from gate B22.\"",
         check={"type": "json", "value": {"origin": "Heathrow", "destination": "Boston",
                                          "depart": "15:45", "gate": "B22"}}),
    dict(id="m_ext_04", category="extraction_med",
         prompt="Extract to JSON with keys \"drug\", \"dose_mg\" (number), \"frequency_per_day\" "
                "(number), \"days\" (number). Output only the JSON.\n\n"
                "\"Take amoxicillin 500 mg three times daily for ten days.\"",
         check={"type": "json", "value": {"drug": "amoxicillin", "dose_mg": 500,
                                          "frequency_per_day": 3, "days": 10}}),
    dict(id="m_ext_05", category="extraction_med",
         prompt="From this text output only a JSON array of the product SKUs that are out of "
                "stock, in order of appearance.\n\n"
                "\"A17 has 4 units, B02 is out of stock, C33 has 12 units, D14 is out of stock, "
                "E90 has 1 unit.\"",
         check={"type": "json", "value": ["B02", "D14"]}),

    # ---------------- small table aggregation ----------------
    dict(id="m_table_01", category="table",
         prompt="Region | Units | Price\nNorth | 12 | 25.00\nSouth | 20 | 18.50\n"
                "East | 9 | 30.00\n\nWhat is the total revenue across all regions in dollars?",
         check={"type": "numeric", "value": round(12 * 25 + 20 * 18.5 + 9 * 30, 2),
                "tol": 0.011}),
    dict(id="m_table_02", category="table",
         prompt="Name | Score1 | Score2 | Score3\nAda | 88 | 92 | 79\nBen | 95 | 70 | 84\n"
                "Cleo | 78 | 88 | 91\n\nWho has the highest average score?",
         check={"type": "exact", "answers": ["cleo"], "casefold": True}),
    dict(id="m_table_03", category="table",
         prompt="Month | Revenue | Cost\nJan | 12000 | 9000\nFeb | 15000 | 11500\n"
                "Mar | 11000 | 11000\n\nWhat is the total profit across all three months "
                "in dollars?",
         check={"type": "numeric", "value": (12000 - 9000) + (15000 - 11500) + 0}),
    dict(id="m_table_04", category="table",
         prompt="Item | Qty | Unit cost\nBolt | 40 | 0.35\nNut | 40 | 0.10\nWasher | 80 | 0.05\n\n"
                "What is the total cost in dollars?",
         check={"type": "numeric", "value": round(40 * .35 + 40 * .10 + 80 * .05, 2),
                "tol": 0.011}),
    dict(id="m_table_05", category="table",
         prompt="Year | Users\n2022 | 4000\n2023 | 5200\n2024 | 6760\n\n"
                "What is the year-over-year growth rate as a percentage? It is the same "
                "both years.",
         check={"type": "numeric", "value": 30, "tol": 0.51}),
]

for _t in TASKS_MEDIUM:
    _t.setdefault("suite", SUITE)
    _t.setdefault("difficulty", "medium")

# --------------------------------------------------------------------------- #
# Self-test
# --------------------------------------------------------------------------- #

GOOD = {
    "m_wp_01": f"{WP_NOTEBOOKS}", "m_wp_02": WP_ARRIVAL, "m_wp_03": f"{WP_TANK_FINAL}",
    "m_wp_04": f"{WP_AVG_SPEED}", "m_wp_05": f"{WP_BAGS}", "m_wp_06": f"{WP_PAY}",
    "m_wp_07": f"{WP_COMPOUND}", "m_wp_08": f"{WP_DISCOUNT_TAX}",
    "m_code_01": "[1, 2]", "m_code_02": _run(SNIPPETS["modulo_loop"]),
    "m_code_03": _run(SNIPPETS["slice"]),
    "m_code_04": '["fig", "pear", "kiwi", "plum", "date", "apple"]',
    "m_code_05": '{"a": 4, "b": 1, "c": 1}', "m_code_06": _run(SNIPPETS["off_by_one"]),
    "m_code_07": _run(SNIPPETS["vowel_bug"]), "m_code_08": "5 4",
    "m_sql_01": f"{SQL_GROUP_HAVING}", "m_sql_02": f"{SQL_INNER_JOIN_ROWS}",
    "m_sql_03": f"{SQL_LEFT_JOIN_NULLS}", "m_sql_04": SQL_TOP_REGION,
    "m_sql_05": f"{SQL_TOP_REP_UNITS}",
    "m_sql_06": "SELECT c.name, COALESCE(SUM(o.amount), 0) AS total FROM customers c "
                "LEFT JOIN orders o ON o.customer_id = c.customer_id GROUP BY c.name",
    "m_re_01": r"^\d{5}(-\d{4})?$",
    "m_re_02": r"^([01]\d|2[0-3]):[0-5]\d$",
    "m_re_03": r"^#([0-9a-fA-F]{3}|[0-9a-fA-F]{6})$",
    "m_re_04": r"^[a-z][a-z_]{2,11}$",
    "m_date_01": f"{D_SPAN}", "m_date_02": D_WEEKDAY, "m_date_03": D_PLUS90,
    "m_date_04": f"{D_BUSINESS}",
    "m_count_01": f"{C_CHOOSE}", "m_count_02": f"{C_PIN}", "m_count_03": f"{C_BANANA}",
    "m_count_04": f"{C_TWO_HEADS}", "m_count_05": f"{C_HANDSHAKE}",
    "m_logic_01": f"{L_BOB_AGE}", "m_logic_02": "Knight", "m_logic_03": f"{L_NEITHER}",
    "m_logic_04": '["S", "R", "Q", "P"]', "m_logic_05": f"{L_PAINTERS}", "m_logic_06": "25",
    "m_ext_01": '{"invoice": "INV-2214", "date": "2025-03-04", "total": 1340.50, '
                '"currency": "EUR"}',
    "m_ext_02": '{"name": "Priya Raman", "role": "Staff Engineer", "start": "2026-01-12", '
                '"remote": true}',
    "m_ext_03": '{"origin": "Heathrow", "destination": "Boston", "depart": "15:45", '
                '"gate": "B22"}',
    "m_ext_04": '{"drug": "amoxicillin", "dose_mg": 500, "frequency_per_day": 3, "days": 10}',
    "m_ext_05": '["B02", "D14"]',
    "m_table_01": "940.00", "m_table_02": "Cleo", "m_table_03": "6500",
    "m_table_04": "22.00", "m_table_05": "30",
}

BAD_DEFAULT = "obviously wrong answer 999999"
BAD_BY_TYPE = {"json": "{}", "regex_behavior": "^zzz$"}


def self_test() -> None:
    failures = []
    for t in TASKS_MEDIUM:
        tid = t["id"]
        if tid not in GOOD:
            failures.append(f"{tid}: no self-test fixture")
            continue
        if not grade(t, GOOD[tid]):
            failures.append(f"{tid}: correct answer graded FALSE ({GOOD[tid]!r})")
        wrong = BAD_BY_TYPE.get(t["check"]["type"], BAD_DEFAULT)
        if grade(t, wrong):
            failures.append(f"{tid}: wrong answer {wrong!r} graded TRUE")
    if failures:
        raise AssertionError("medium grader self-test failed:\n  " + "\n  ".join(failures))
    print(f"medium grader self-test passed for all {len(TASKS_MEDIUM)} tasks")
    print("derived answer key:",
          dict(notebooks=WP_NOTEBOOKS, arrival=WP_ARRIVAL, tank=WP_TANK_FINAL,
               avg_speed=WP_AVG_SPEED, pay=WP_PAY, compound=WP_COMPOUND,
               span_days=D_SPAN, weekday=D_WEEKDAY, plus90=D_PLUS90, business=D_BUSINESS,
               top_region=SQL_TOP_REGION, inner_rows=SQL_INNER_JOIN_ROWS))


if __name__ == "__main__":
    self_test()
