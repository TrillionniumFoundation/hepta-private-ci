"""Never-before-tested places and years. Both narrations are deterministic."""
import csv
from decimal import Decimal, ROUND_HALF_UP
import hashlib
import io
import json
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parent
BLOB = "83c5ce6ded2b5156101ee3537e7781185cefcf2c"
ARMS = ("year", "place")


def select(raw, seen):
    if hashlib.sha1(b"blob %d\0" % len(raw) + raw).hexdigest() != BLOB:
        raise ValueError("unexpected second data source")
    data = csv.DictReader(io.StringIO(raw.decode()), delimiter="\t")
    table = {(r["country"], int(r["year"])): r["pop"] for r in data}
    eligible = {c for c, y in table if re.fullmatch(r"[A-Za-z ]+", c)} - {r["place"] for r in seen}
    assert len(eligible) == 81
    ordered = sorted(eligible, key=lambda c: hashlib.sha256(("v11-holdout:" + c).encode()).digest())
    chosen = []
    for c in ordered:
        i = len(chosen)
        if i >= 60:
            break
        for step in range(10):
            y = 1952 + 5 * ((i + step) % 10)
            row = dict(id=i, place=c, measure="population", years=[y, y + 10],
                       values=[table[c, y], table[c, y + 10]])
            if 2 <= fact(row)[1] <= 95:
                chosen.append(row)
                break
    assert len(chosen) == 60
    return chosen


def fact(row):
    a, b = map(Decimal, row["values"])
    percent = (100 * abs(b-a) / a).quantize(Decimal(1), rounding=ROUND_HALF_UP)
    return ("rose" if b > a else "fell"), int(percent)


def inputs():
    return json.loads((ROOT / "holdout.json").read_text())


def caption(row, arm):
    place = row["place"]
    if place in {"Central African Republic", "Czech Republic", "Slovak Republic", "Gambia", "West Bank and Gaza"}:
        place = "the " + place
    y, z = row["years"]
    verb, amount = fact(row)
    if arm == "year":
        return f"From {y} to {z}, the estimated population in {place} {verb} by {amount}%."
    if arm == "place":
        return f"In {place}, the estimated population {verb} by {amount}% between {y} and {z}."
    raise ValueError(arm)


if __name__ == "__main__":
    print(json.dumps(select(Path(sys.argv[1]).read_bytes(),
                            json.loads((ROOT.parent / "inputs.json").read_text())), separators=(",", ":")))
