"""Task suite for the model cost/token experiment.

Every task is deliberately *low complexity*: something a competent person answers
in a few seconds. Each carries a machine-checkable expected answer so that cost
can be compared per *correct* answer, not just per call.

Fields
------
id         stable identifier (used as the join key across runs)
category   grouping for the report
difficulty "trivial" | "easy" | "tricky"
prompt     the user message (system prompt is shared, see experiment.py)
check      grading spec, see grade() below
"""

from __future__ import annotations

import json
import re
import unicodedata

# --------------------------------------------------------------------------- #
# Tasks
# --------------------------------------------------------------------------- #

TASKS = [
    # ---------------- arithmetic ----------------
    dict(id="arith_01", category="arithmetic", difficulty="trivial",
         prompt="What is 17 * 23?", check={"type": "numeric", "value": 391}),
    dict(id="arith_02", category="arithmetic", difficulty="trivial",
         prompt="What is 1024 / 8?", check={"type": "numeric", "value": 128}),
    dict(id="arith_03", category="arithmetic", difficulty="trivial",
         prompt="What is 15% of 240?", check={"type": "numeric", "value": 36}),
    dict(id="arith_04", category="arithmetic", difficulty="easy",
         prompt="What is the sum of all integers from 1 to 100?",
         check={"type": "numeric", "value": 5050}),
    dict(id="arith_05", category="arithmetic", difficulty="easy",
         prompt="What is 2^10 minus 3^4?", check={"type": "numeric", "value": 943}),
    dict(id="arith_06", category="arithmetic", difficulty="trivial",
         prompt="A shirt costs $40 and is discounted 25%. What is the sale price in dollars?",
         check={"type": "numeric", "value": 30}),

    # ---------------- string manipulation ----------------
    dict(id="str_01", category="string", difficulty="trivial",
         prompt="Reverse the string: stressed",
         check={"type": "exact", "answers": ["desserts"]}),
    dict(id="str_02", category="string", difficulty="easy",
         prompt="How many times does the letter r appear in the word strawberry?",
         check={"type": "numeric", "value": 3}),
    dict(id="str_03", category="string", difficulty="trivial",
         prompt="Convert to uppercase: hello world",
         check={"type": "exact", "answers": ["hello world"], "casefold": True}),
    dict(id="str_04", category="string", difficulty="trivial",
         prompt="How many words are in this sentence: the quick brown fox",
         check={"type": "numeric", "value": 4}),
    dict(id="str_05", category="string", difficulty="easy",
         prompt="Remove all vowels from the word programming.",
         check={"type": "exact", "answers": ["prgrmmng"]}),
    dict(id="str_06", category="string", difficulty="trivial",
         prompt="Is the word level a palindrome? Answer yes or no.",
         check={"type": "exact", "answers": ["yes"]}),
    dict(id="str_07", category="string", difficulty="trivial",
         prompt="Convert this sentence to title case: the wind in the willows",
         check={"type": "exact", "answers": ["the wind in the willows"], "casefold": True}),

    # ---------------- classification ----------------
    dict(id="cls_01", category="classification", difficulty="trivial",
         prompt="Classify the sentiment as positive, negative, or neutral: "
                "\"This movie was a complete waste of time.\"",
         check={"type": "exact", "answers": ["negative"]}),
    dict(id="cls_02", category="classification", difficulty="trivial",
         prompt="Classify the sentiment as positive, negative, or neutral: "
                "\"Absolutely loved the new update, it works great!\"",
         check={"type": "exact", "answers": ["positive"]}),
    dict(id="cls_03", category="classification", difficulty="easy",
         prompt="Classify the sentiment as positive, negative, or neutral: "
                "\"The package arrived on Tuesday.\"",
         check={"type": "exact", "answers": ["neutral"]}),
    dict(id="cls_04", category="classification", difficulty="trivial",
         prompt="What language is this sentence written in? \"¿Dónde está la biblioteca?\"",
         check={"type": "exact", "answers": ["spanish", "espanol", "español"]}),
    dict(id="cls_05", category="classification", difficulty="easy",
         prompt="Classify this headline into exactly one of: sports, finance, health, technology. "
                "\"The Federal Reserve raised interest rates by 25 basis points.\"",
         check={"type": "exact", "answers": ["finance"]}),
    dict(id="cls_06", category="classification", difficulty="trivial",
         prompt="Is this message spam or not spam? "
                "\"CONGRATULATIONS!!! You have WON $1,000,000. CLICK HERE NOW to claim.\"",
         check={"type": "exact", "answers": ["spam"]}),
    dict(id="cls_07", category="classification", difficulty="easy",
         prompt="Classify this support ticket into exactly one of: billing, bug, feature_request. "
                "\"The export button does nothing when I click it on Firefox.\"",
         check={"type": "exact", "answers": ["bug"]}),

    # ---------------- extraction ----------------
    dict(id="ext_01", category="extraction", difficulty="trivial",
         prompt="Extract the email address: \"Please contact jane.doe@example.com before Friday.\"",
         check={"type": "exact", "answers": ["jane.doe@example.com"]}),
    dict(id="ext_02", category="extraction", difficulty="trivial",
         prompt="Extract the year: \"The Apollo 11 mission landed on the Moon in 1969.\"",
         check={"type": "numeric", "value": 1969}),
    dict(id="ext_03", category="extraction", difficulty="trivial",
         prompt="Extract the phone number: \"You can reach the front desk at 555-0142 any time.\"",
         check={"type": "exact", "answers": ["555-0142", "5550142"]}),
    dict(id="ext_04", category="extraction", difficulty="easy",
         prompt="Extract every number from this text as a comma-separated list, in order of appearance: "
                "\"We ordered 3 pizzas, 7 salads, and 12 drinks.\"",
         check={"type": "regex", "pattern": r"\b3\s*,\s*7\s*,\s*12\b"}),
    dict(id="ext_05", category="extraction", difficulty="trivial",
         prompt="Extract the person's full name: \"The report was signed by Maria Gonzalez on Monday.\"",
         check={"type": "exact", "answers": ["maria gonzalez"], "casefold": True}),
    dict(id="ext_06", category="extraction", difficulty="easy",
         prompt="Extract the total amount: \"Subtotal $42.00, tax $3.36, total $45.36.\"",
         check={"type": "numeric", "value": 45.36, "tol": 0.005}),

    # ---------------- formatting / JSON ----------------
    dict(id="fmt_01", category="formatting", difficulty="easy",
         prompt="Convert to a JSON object with keys \"name\" and \"age\": name: Ada, age: 36. "
                "Output only the JSON.",
         check={"type": "json", "value": {"name": "Ada", "age": 36}}),
    dict(id="fmt_02", category="formatting", difficulty="easy",
         prompt="Reformat the date \"March 3, 2021\" as YYYY-MM-DD.",
         check={"type": "exact", "answers": ["2021-03-03"]}),
    dict(id="fmt_03", category="formatting", difficulty="easy",
         prompt="Convert this CSV row to a JSON object using the given header. "
                "header: sku,qty ; row: A17,4 . Output only the JSON, with qty as a number.",
         check={"type": "json", "value": {"sku": "A17", "qty": 4}}),
    dict(id="fmt_04", category="formatting", difficulty="trivial",
         prompt="Turn this into a markdown bullet list: apples, bananas, cherries",
         check={"type": "regex",
                "pattern": r"[-*]\s*apples[\s\S]*[-*]\s*bananas[\s\S]*[-*]\s*cherries"}),
    dict(id="fmt_05", category="formatting", difficulty="easy",
         prompt="Given the list [\"a\", \"b\", \"c\"], output only a JSON object with keys "
                "\"count\" (the number of items) and \"first\" (the first item).",
         check={"type": "json", "value": {"count": 3, "first": "a"}}),
    dict(id="fmt_06", category="formatting", difficulty="easy",
         prompt="Output only a JSON array of the numbers 1 through 5 in ascending order.",
         check={"type": "json", "value": [1, 2, 3, 4, 5]}),

    # ---------------- code ----------------
    dict(id="code_01", category="code", difficulty="trivial",
         prompt="Write a Python expression that reverses the list `xs`. Output only the expression.",
         check={"type": "regex", "pattern": r"(xs\[::-1\]|reversed\(\s*xs\s*\)|list\(\s*reversed)"}),
    dict(id="code_02", category="code", difficulty="trivial",
         prompt="Write a Python function named `square` that returns its argument squared. "
                "Output only the code.",
         check={"type": "regex",
                "pattern": r"def\s+square\s*\([\s\S]*return[\s\S]*(\*\*\s*2|\*\s*\w+)"}),
    dict(id="code_03", category="code", difficulty="trivial",
         prompt="In Python, what does len(\"hello\") return?",
         check={"type": "numeric", "value": 5}),
    dict(id="code_04", category="code", difficulty="easy",
         prompt="How many lines does this Python print? for i in range(10): print(i)",
         check={"type": "numeric", "value": 10}),
    dict(id="code_05", category="code", difficulty="trivial",
         prompt="Write a SQL query that counts all rows in the table `users`. Output only the SQL.",
         check={"type": "regex", "pattern": r"select\s+count\s*\(\s*\*?\s*\w*\s*\)\s+from\s+users"}),
    dict(id="code_06", category="code", difficulty="easy",
         prompt="What is the value of x after this Python runs? x = [1, 2, 3]; x.append(4); x = len(x)",
         check={"type": "numeric", "value": 4}),
    dict(id="code_07", category="code", difficulty="easy",
         prompt="Write a bash command that counts the number of lines in the file data.txt. "
                "Output only the command.",
         check={"type": "regex", "pattern": r"wc\s+-l"}),

    # ---------------- factual recall ----------------
    dict(id="fact_01", category="factual", difficulty="trivial",
         prompt="What is the capital of Australia?",
         check={"type": "exact", "answers": ["canberra"], "casefold": True}),
    dict(id="fact_02", category="factual", difficulty="trivial",
         prompt="What is the chemical symbol for gold?",
         check={"type": "exact", "answers": ["au"], "casefold": True}),
    dict(id="fact_03", category="factual", difficulty="trivial",
         prompt="How many continents are there, by the conventional seven-continent model?",
         check={"type": "numeric", "value": 7}),
    dict(id="fact_04", category="factual", difficulty="trivial",
         prompt="Who wrote the novel Pride and Prejudice?",
         check={"type": "exact", "answers": ["jane austen"], "casefold": True}),
    dict(id="fact_05", category="factual", difficulty="trivial",
         prompt="What is the largest planet in our solar system?",
         check={"type": "exact", "answers": ["jupiter"], "casefold": True}),
    dict(id="fact_06", category="factual", difficulty="easy",
         prompt="In what year did the Berlin Wall fall?",
         check={"type": "numeric", "value": 1989}),

    # ---------------- unit conversion ----------------
    dict(id="conv_01", category="conversion", difficulty="easy",
         prompt="How many miles is 100 kilometers? Give the number rounded to one decimal place.",
         check={"type": "numeric", "value": 62.1, "tol": 0.15}),
    dict(id="conv_02", category="conversion", difficulty="trivial",
         prompt="What is 32 degrees Fahrenheit in Celsius?",
         check={"type": "numeric", "value": 0, "tol": 0.01}),
    dict(id="conv_03", category="conversion", difficulty="trivial",
         prompt="How many minutes are in 2.5 hours?",
         check={"type": "numeric", "value": 150}),
    dict(id="conv_04", category="conversion", difficulty="trivial",
         prompt="How many hours are in 3 days?",
         check={"type": "numeric", "value": 72}),
    dict(id="conv_05", category="conversion", difficulty="easy",
         prompt="How many bytes are in 4 kibibytes (KiB)?",
         check={"type": "numeric", "value": 4096}),

    # ---------------- simple reasoning ----------------
    dict(id="logic_01", category="logic", difficulty="easy",
         prompt="All bloops are razzies. All razzies are lazzies. Are all bloops lazzies? "
                "Answer yes or no.",
         check={"type": "exact", "answers": ["yes"]}),
    dict(id="logic_02", category="logic", difficulty="easy",
         prompt="Alice is taller than Bob. Bob is taller than Carol. Who is shortest?",
         check={"type": "exact", "answers": ["carol"], "casefold": True}),
    dict(id="logic_03", category="logic", difficulty="trivial",
         prompt="What is the next number in the sequence 2, 4, 8, 16?",
         check={"type": "numeric", "value": 32}),
    dict(id="logic_04", category="logic", difficulty="trivial",
         prompt="What day of the week comes three days after Friday?",
         check={"type": "exact", "answers": ["monday"], "casefold": True}),
    dict(id="logic_05", category="logic", difficulty="trivial",
         prompt="Is 7 a prime number? Answer true or false.",
         check={"type": "exact", "answers": ["true"]}),
    dict(id="logic_06", category="logic", difficulty="easy",
         prompt="A meeting starts at 10:45 and lasts 50 minutes. What time does it end? "
                "Use 24-hour HH:MM format.",
         check={"type": "exact", "answers": ["11:35"]}),

    # ---------------- list / data wrangling ----------------
    dict(id="data_01", category="data", difficulty="trivial",
         prompt="Sort these numbers ascending and output only a JSON array: [3, 1, 4, 1, 5, 9, 2, 6]",
         check={"type": "json", "value": [1, 1, 2, 3, 4, 5, 6, 9]}),
    dict(id="data_02", category="data", difficulty="trivial",
         prompt="Alphabetize and output only a JSON array: [\"banana\", \"apple\", \"cherry\"]",
         check={"type": "json", "value": ["apple", "banana", "cherry"]}),
    dict(id="data_03", category="data", difficulty="trivial",
         prompt="What is the largest number in this list: 8, 42, 15, 4, 23?",
         check={"type": "numeric", "value": 42}),
    dict(id="data_04", category="data", difficulty="easy",
         prompt="Remove duplicates, preserving order, and output only a JSON array: "
                "[\"a\", \"b\", \"a\", \"c\", \"b\"]",
         check={"type": "json", "value": ["a", "b", "c"]}),
    dict(id="data_05", category="data", difficulty="trivial",
         prompt="What is the mean of 2, 4, 6, and 8?",
         check={"type": "numeric", "value": 5}),
    dict(id="data_06", category="data", difficulty="easy",
         prompt="How many items in this list are greater than 10: 4, 11, 9, 25, 10, 3, 17?",
         check={"type": "numeric", "value": 3}),

    # ---------------- short text generation (constraint-checked) ----------------
    dict(id="text_01", category="text", difficulty="easy",
         prompt="Summarize in 10 words or fewer: \"The library will close for renovations starting "
                "in June. All borrowed books are due by May 30. A temporary reading room will open "
                "in the community center.\"",
         check={"type": "wordcount", "max_words": 12,
                "contains_any": ["librar", "renovat", "clos"]}),
    dict(id="text_02", category="text", difficulty="easy",
         prompt="Rewrite this sentence formally, with no contractions: \"We can't ship it till next "
                "week 'cause the parts aren't here yet.\"",
         check={"type": "absent", "forbidden": ["can't", "aren't", "won't", "'cause", "till next"],
                "min_words": 8, "contains_any": ["ship", "part", "week"]}),
    dict(id="text_03", category="text", difficulty="trivial",
         prompt="Translate to French: Good morning",
         check={"type": "exact", "answers": ["bonjour"], "casefold": True}),
    dict(id="text_04", category="text", difficulty="trivial",
         prompt="Give one antonym of the word 'increase'. Answer with a single word.",
         check={"type": "exact",
                "answers": ["decrease", "reduce", "decline", "diminish", "lower", "lessen",
                            "drop", "shrink"], "casefold": True}),
    dict(id="text_05", category="text", difficulty="easy",
         prompt="Write a subject line of 6 words or fewer for an email announcing that the office "
                "will be closed on Monday.",
         check={"type": "wordcount", "max_words": 8, "contains_any": ["clos", "monday", "holiday"]}),

    # ---------------- easy-but-tricky (where small models slip) ----------------
    dict(id="trick_01", category="tricky", difficulty="tricky",
         prompt="If it takes 5 machines 5 minutes to make 5 widgets, how long would it take "
                "100 machines to make 100 widgets?",
         check={"type": "numeric", "value": 5}),
    dict(id="trick_02", category="tricky", difficulty="tricky",
         prompt="A farmer had 17 sheep. All but 9 died. How many sheep are left?",
         check={"type": "numeric", "value": 9}),
    dict(id="trick_03", category="tricky", difficulty="tricky",
         prompt="You are running a race and you pass the person in second place. "
                "What place are you in now?",
         check={"type": "regex", "pattern": r"\b(2nd|second)\b"}),
    dict(id="trick_04", category="tricky", difficulty="tricky",
         prompt="Which is heavier: a kilogram of feathers or a kilogram of steel?",
         check={"type": "regex", "pattern": r"\b(same|equal|neither|identical|weigh the same)\b"}),
    dict(id="trick_05", category="tricky", difficulty="tricky",
         prompt="Sally has 3 brothers. Each brother has 2 sisters. How many sisters does Sally have?",
         check={"type": "numeric", "value": 1}),
    dict(id="trick_06", category="tricky", difficulty="tricky",
         prompt="A bat and a ball cost $1.10 in total. The bat costs $1.00 more than the ball. "
                "How much does the ball cost, in cents?",
         check={"type": "numeric", "value": 5, "tol": 0.001}),
]

# --------------------------------------------------------------------------- #
# Grading
# --------------------------------------------------------------------------- #

_FENCE = re.compile(r"```[a-zA-Z0-9_+-]*\n?|```")
_NUM = re.compile(r"-?\d{1,3}(?:,\d{3})+(?:\.\d+)?|-?\d+(?:\.\d+)?")


SUITE = "easy"
for _t in TASKS:
    _t.setdefault("suite", SUITE)


def normalize(text: str) -> str:
    """Lowercase, strip fences/quotes/trailing punctuation, collapse whitespace."""
    t = unicodedata.normalize("NFKC", text or "")
    t = _FENCE.sub(" ", t)
    t = t.strip().strip("`").strip()
    t = re.sub(r"\s+", " ", t)
    t = t.strip(" \"'“”‘’")
    t = t.rstrip(".!")
    return t.strip().lower()


def _numbers(text: str):
    return [float(m.replace(",", "")) for m in _NUM.findall(text or "")]


def _extract_json(text: str):
    t = _FENCE.sub("\n", text or "")
    for opener, closer in (("{", "}"), ("[", "]")):
        i, j = t.find(opener), t.rfind(closer)
        if i != -1 and j > i:
            try:
                return json.loads(t[i:j + 1])
            except json.JSONDecodeError:
                continue
    return None


def _extract_pattern(text: str):
    """Pull a regex out of a model response: strip fences, quotes, r-prefix, /.../ delims.

    Test strings are short, so a pathological pattern cannot backtrack for long, but the
    grader is still executing model-authored regexes — patterns over 300 chars are refused.
    """
    t = _FENCE.sub("\n", text or "").strip()
    line = next((ln.strip() for ln in t.splitlines() if ln.strip()), "")
    line = line.strip("`").strip()
    m = re.match(r"^[rubRUB]{0,2}(['\"])(.*)\1$", line, re.DOTALL)
    if m:
        return m.group(2)
    m = re.match(r"^/(.*)/[gimsuxy]*$", line, re.DOTALL)
    if m:
        return m.group(1)
    return line or None


def grade(task: dict, response_text: str) -> bool:
    """Deterministic pass/fail for one response. No model is used to grade."""
    if response_text is None:
        return False
    chk = task["check"]
    kind = chk["type"]
    norm = normalize(response_text)

    if kind == "exact":
        answers = [normalize(a) for a in chk["answers"]]
        if chk.get("casefold"):
            # Case-insensitive membership: also accept the answer appearing alone
            # after a short lead-in such as "The capital is Canberra".
            return any(norm == a or re.fullmatch(rf"[\w\s,'-]*\b{re.escape(a)}\b[.\s]*", norm)
                       for a in answers)
        return any(norm == a or re.search(rf"\b{re.escape(a)}\b", norm) for a in answers)

    if kind == "numeric":
        nums = _numbers(response_text)
        if not nums:
            return False
        tol = chk.get("tol", 1e-9)
        # Accept if the target appears anywhere in the answer (models often write
        # "391" or "17 * 23 = 391"); the last number is checked first.
        return any(abs(n - chk["value"]) <= tol for n in (nums[-1], *nums))

    if kind == "regex":
        return re.search(chk["pattern"], response_text or "", re.IGNORECASE) is not None

    if kind == "json":
        return _extract_json(response_text) == chk["value"]

    if kind == "wordcount":
        words = re.findall(r"[\w'-]+", response_text or "")
        if len(words) > chk["max_words"]:
            return False
        low = (response_text or "").lower()
        return any(s in low for s in chk.get("contains_any", [""]))

    if kind == "regex_behavior":
        # Grade a regex the model wrote by *running* it, not by string-matching the source.
        pat = _extract_pattern(response_text)
        if pat is None or len(pat) > 300:
            return False
        try:
            rx = re.compile(pat)
        except re.error:
            return False
        try:
            return (all(rx.search(s_) for s_ in chk["must_match"]) and
                    not any(rx.search(s_) for s_ in chk["must_not_match"]))
        except (re.error, RecursionError):
            return False

    if kind == "absent":
        low = (response_text or "").lower()
        if any(s.lower() in low for s in chk["forbidden"]):
            return False
        words = re.findall(r"[\w'-]+", response_text or "")
        if len(words) < chk.get("min_words", 0):
            return False
        return any(s in low for s in chk.get("contains_any", [""]))

    raise ValueError(f"unknown check type: {kind}")


def self_test() -> None:
    """Sanity-check every grader against a known-good and known-bad answer."""
    good = {
        "arith_01": "391", "arith_02": "128", "arith_03": "36", "arith_04": "5050",
        "arith_05": "943", "arith_06": "30",
        "str_01": "desserts", "str_02": "3", "str_03": "HELLO WORLD", "str_04": "4",
        "str_05": "prgrmmng", "str_06": "Yes", "str_07": "The Wind in the Willows",
        "cls_01": "negative", "cls_02": "positive", "cls_03": "neutral", "cls_04": "Spanish",
        "cls_05": "finance", "cls_06": "spam", "cls_07": "bug",
        "ext_01": "jane.doe@example.com", "ext_02": "1969", "ext_03": "555-0142",
        "ext_04": "3, 7, 12", "ext_05": "Maria Gonzalez", "ext_06": "$45.36",
        "fmt_01": '{"name": "Ada", "age": 36}', "fmt_02": "2021-03-03",
        "fmt_03": '{"sku": "A17", "qty": 4}',
        "fmt_04": "- apples\n- bananas\n- cherries",
        "fmt_05": '{"count": 3, "first": "a"}', "fmt_06": "[1, 2, 3, 4, 5]",
        "code_01": "xs[::-1]", "code_02": "def square(x):\n    return x ** 2", "code_03": "5",
        "code_04": "10", "code_05": "SELECT COUNT(*) FROM users;", "code_06": "4",
        "code_07": "wc -l data.txt",
        "fact_01": "Canberra", "fact_02": "Au", "fact_03": "7", "fact_04": "Jane Austen",
        "fact_05": "Jupiter", "fact_06": "1989",
        "conv_01": "62.1", "conv_02": "0", "conv_03": "150", "conv_04": "72", "conv_05": "4096",
        "logic_01": "Yes", "logic_02": "Carol", "logic_03": "32", "logic_04": "Monday",
        "logic_05": "True", "logic_06": "11:35",
        "data_01": "[1, 1, 2, 3, 4, 5, 6, 9]", "data_02": '["apple", "banana", "cherry"]',
        "data_03": "42", "data_04": '["a", "b", "c"]', "data_05": "5", "data_06": "3",
        "text_01": "Library closes for renovations; books due May 30.",
        "text_02": "We cannot ship it until next week because the parts have not arrived.",
        "text_03": "Bonjour", "text_04": "decrease",
        "text_05": "Office closed Monday",
        "trick_01": "5 minutes", "trick_02": "9", "trick_03": "Second place",
        "trick_04": "They weigh the same.", "trick_05": "1", "trick_06": "5 cents",
    }
    bad = {"type": "obviously wrong answer 999999", "json": "{}"}
    failures = []
    for t in TASKS:
        tid = t["id"]
        if tid not in good:
            failures.append(f"{tid}: no self-test fixture")
            continue
        if not grade(t, good[tid]):
            failures.append(f"{tid}: correct answer graded FALSE ({good[tid]!r})")
        wrong = bad["json"] if t["check"]["type"] == "json" else bad["type"]
        if grade(t, wrong):
            failures.append(f"{tid}: wrong answer graded TRUE")
    if failures:
        raise AssertionError("grader self-test failed:\n  " + "\n  ".join(failures))
    print(f"grader self-test passed for all {len(TASKS)} tasks")


if __name__ == "__main__":
    self_test()
