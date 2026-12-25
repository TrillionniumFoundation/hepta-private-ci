"""Independent full-sentence grammar and exact finite-action audit.

This audit is post-hoc. It can reject unseen phrasing. The policy does not import it.
"""
from fractions import Fraction
from itertools import combinations
import json
import re

from corpus import inputs
from speech import lines
from slots import allocate


def signed(row):
    a, b = map(Fraction, row["values"])
    ratio = (b - a) * 100 / a
    amount = int(abs(ratio) + Fraction(1, 2))
    return amount if ratio > 0 else -amount


def check(row, text):
    scope = re.escape(row["place"])
    label = row["measure"]
    m = "fertility(?: rate)?" if label == "fertility" else "population"
    prefix = rf"(?:(?:The )?{scope}'s? {m}|The {m} of (?:the )?{scope}|In {scope}, {m})"
    y, z = row["years"]
    p = signed(row)
    verb = "rose" if p > 0 else "fell"
    rule = prefix + rf" {verb} by {abs(p)}% from {y} to {z}\."
    return bool(re.fullmatch(rule, text))


def best_score(batch, second, budget=3):
    achievable = []
    for n in range(budget + 1):
        for subset in combinations(range(len(batch)), n):
            hits = sum(second[j] if j in subset else batch[j] for j in range(len(batch)))
            achievable.append(hits)
    return max(achievable)


def run():
    rows = inputs()
    masks = {p: [check(r, text) for r, text in zip(rows, lines(p), strict=True)]
             for p in ("draft", "edit", "patch")}
    decisions = []
    for j in range(0, 60, 6):
        stage = slice(j, j + 6)
        first = masks["draft"][stage]
        choice = allocate(rows[stage], lines("draft")[stage])
        record = dict(start=j, base=sum(first), cost=sum(choice),
                      perfect_repair_bound=min(6, sum(first) + 3))
        for p in ("edit", "patch"):
            follow = masks[p][stage]
            after = sum(next_ok if action else before
                        for next_ok, action, before in zip(follow, choice, first, strict=True))
            record[p] = dict(actual=after, hindsight=best_score(first, follow))
        decisions.append(record)
    return dict(full_match=masks, batches=decisions)


if __name__ == "__main__":
    print(json.dumps(run(), separators=(",", ":")))
