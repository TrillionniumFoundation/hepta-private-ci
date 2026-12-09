"""Exact public observations and three read-only SQL tool operations."""
import csv
from decimal import Decimal
from pathlib import Path
import sqlite3
import time

ROOT = Path(__file__).resolve().parent
INITIAL = """
SELECT a.country, a.health_cents, b.country,
       ((b.health_cents / 500) * 500) AS lower,
       ((b.health_cents / 500) * 500) + 500 AS upper
FROM measurements a JOIN measurements b ON b.country = ?
WHERE a.country = ?
""".strip()
VALUE = "SELECT country, health_cents FROM measurements WHERE country = ?"
DIFFERENCE = """
SELECT a.country, b.country, a.health_cents - b.health_cents
FROM measurements a JOIN measurements b ON b.country = ?
WHERE a.country = ?
""".strip()


def database(path):
    conn = sqlite3.connect(path)
    conn.execute("CREATE TABLE measurements(country TEXT PRIMARY KEY, health_cents INTEGER NOT NULL)")
    with (ROOT / "source/gapminder-health-income.csv").open() as stream:
        data = [(r["country"], Decimal(r["health"]) * 100) for r in csv.DictReader(stream)]
    assert len(data) == 187 and all(v == int(v) and v > 0 for _, v in data)
    conn.executemany("INSERT INTO measurements VALUES (?,?)", [(k, int(v)) for k, v in data])
    conn.commit()
    conn.close()
    result = sqlite3.connect(f"file:{path}?mode=ro&immutable=1", uri=True)
    result.execute("PRAGMA query_only=ON")
    assert result.execute("PRAGMA query_only").fetchone() == (1,)
    return result


def query(conn, statement, params):
    start = time.monotonic_ns()
    records = conn.execute(statement, params).fetchall()
    elapsed = time.monotonic_ns() - start
    assert len(records) == 1
    return {"sql": statement, "params": params, "row": records[0], "ns": elapsed}


def evidence(conn, task):
    params = [task["interval_country"], task["exact_country"]]
    return {
        "initial": query(conn, INITIAL, params),
        "value": query(conn, VALUE, params[:1]),
        "difference": query(conn, DIFFERENCE, params),
    }


def format_number(cents):
    return f"{Decimal(cents) / 100:.2f}"


def render(task, order, stage, reads):
    first, second = order
    exact, exact_value, other, low, high = reads["initial"]["row"]
    question = (f"Which country has the {task['direction']} numerical health value "
                "in the supplied historical dataset?")
    if stage == "null":
        description = {c: "value is hidden" for c in order}
    else:
        description = {exact: f"exact value {format_number(exact_value)}",
                       other: f"value at least {format_number(low)} and below {format_number(high)}"}
    rows = "\n".join(f"{c}: {description[c]}" for c in order)
    body = f"Question: {question}\nCandidate countries: {first} and {second}.\nRecorded observations:\n{rows}"
    if stage == "value":
        key, number = reads["value"]["row"]
        body += f"\nAdditional numerical measurement: {key} has value {format_number(number)}."
    elif stage == "difference":
        a, b, delta = reads["difference"]["row"]
        assert {a, b} == set(order)
        displayed_delta = delta if first == a else -delta
        body += (f"\nAdditional computed comparison: the value of {first} minus "
                 f"the value of {second} equals {format_number(displayed_delta)}.")
    elif stage not in ("null", "initial"):
        raise ValueError(stage)
    return [
        {"role": "system", "content": "Use the supplied numerical observations. Answer with only one complete country name."},
        {"role": "user", "content": body + "\nWrite only the complete country name as recorded."},
    ]


def deterministic(reads, direction):
    a, x, b, lo, hi = reads["initial"]["row"]
    b2, y = reads["value"]["row"]
    a2, b3, diff = reads["difference"]["row"]
    assert (a, b) == (a2, b3) and b == b2 and x-y == diff and lo <= y < hi
    assert x != y and 2*x != lo+hi and x not in (lo, hi)
    choose = lambda positive: a if positive == (direction == "higher") else b
    return {
        "initial": choose(2*x > lo+hi),
        "value": choose(x > y),
        "difference": choose(diff > 0),
        "unresolved": lo < x < hi,
    }
