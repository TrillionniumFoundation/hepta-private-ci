"""Standard-library recheck of the previously chosen plan and comparator costs."""
from fractions import Fraction
from itertools import combinations
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
OLD = ("old_L", "old_LA", "old_H")
FIXED = ("H", "L", "LA", "LB", "LAB", "M")


def line(result, roles, name, price, teacher):
    return (result[name]["passed"], result[name]["requests"]+roles[name]["subscriptions"]*price
            +roles[name]["teacher"]*teacher)


def compare(x, y):
    ds, dc = x[0]-y[0], x[1]-y[1]
    return dict(completions=ds, cost_delta=dc,
                equal_at=str(Fraction(dc, ds)) if ds else None)


def envelope(lines):
    cuts = {Fraction(0)}
    for (s, c), (t, d) in combinations(lines.values(), 2):
        if s != t:
            cuts.add(max(Fraction(0), Fraction(c-d, s-t)))
    cuts = sorted(cuts)
    changes = []
    for a, b in zip(cuts, cuts[1:]+[cuts[-1]+1]):
        mid = (a+b)/2
        costs = {k: s*mid-c for k, (s, c) in lines.items()}
        keys = sorted(k for k, val in costs.items() if val == max(costs.values()))
        if not changes or changes[-1]["methods"] != keys:
            changes.append(dict(after=str(a), methods=keys))
    return changes


def summary(report):
    out = {}
    for panel, arms in report["totals"].items():
        roles = report["roles"][panel]
        cases = {}
        for label, price, teacher in (("requests", 0, 0), ("unit", 1, 1)):
            lines = {k: line(arms, roles, k, price, teacher) for k in arms if k != "deny"}
            candidates = {k: compare(lines["choose"], v) for k, v in lines.items() if k != "choose"}
            cases[label] = dict(cost={k: c for k, (s, c) in lines.items()},
                                prior=envelope({k: lines[k] for k in OLD}),
                                chosen_minus=candidates)
        prices = {}
        for ratio, row in report["alternate"][panel].items():
            k = Fraction(ratio)
            selected = row["requests"]+row["teacher"]+k*row["subscriptions"]
            fixed = {name: line(arms, roles, name, k, 1)[1] for name in FIXED}
            low = min(fixed.values())
            prices[ratio] = dict(selected=str(selected), best_fixed=str(low),
                                 delta=str(selected-low),
                                 winners=sorted(m for m in fixed if fixed[m] == low))
        out[panel] = dict(**cases, fees=prices)
    return out


if __name__ == "__main__":
    print(json.dumps(summary(json.loads((HERE/"results.json").read_text())),
                     sort_keys=True, indent=2))
