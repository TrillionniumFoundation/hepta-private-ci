"""Exact secondary arithmetic over published aggregates only."""
from fractions import Fraction
from itertools import combinations
from pathlib import Path
import json

HERE = Path(__file__).resolve().parent


def envelope(lines):
    # Value is score - price * requests. Test all open intervals between intersections.
    intersections = {Fraction(0)}
    for (u, a), (v, b) in combinations(lines.values(), 2):
        if a != b:
            intersections.add(max(Fraction(0), Fraction(u-v, a-b)))
    edges = sorted(intersections)
    result = []
    for x, y in zip(edges, edges[1:]+[edges[-1]+1]):
        middle = (x+y)/2
        scores = {k: u-middle*n for k, (u, n) in lines.items()}
        winners = sorted(k for k, x in scores.items() if x == max(scores.values()))
        if not result or winners != result[-1]["names"]:
            result.append(dict(after=str(x), names=winners))
    return result


def derive(lock, data):
    # Same fixed labels for every predictor. The selected bit is learned with two reads.
    base = data["totals"]["none"]["utility"]["utility"]
    rows = {}
    for k, totals in data["totals"].items():
        if k in ("none", "deny"):
            continue
        test = data["operations"][k]
        training_reads = lock["teachers"]*(2 if k in ("UD", "C") else 1)
        cold = training_reads+test["queries"]
        with_id = cold+lock["teachers"]+test["identification"]
        visits = with_id+lock["teachers"]+test["user_permissions"]
        score = totals["utility"]["utility"]
        delta = score-base
        extra = score-data["limits"]["none"]["utility"]
        tariff = dict(read_only=test["queries"], warm=test["entered"],
                      cold_read_only=cold, cold=with_id, cold_with_permission=visits)
        rows[k] = dict(training_reads=training_reads, utility=score,
                       gain=delta, above_prior_ceiling=extra,
                       above_prior_max_hits=totals["utility"]["hits"]-data["limits"]["none"]["hits"],
                       tariff=tariff,
                       price_vs_baseline={name: str(Fraction(delta, n)) if n else None
                                          for name, n in tariff.items()})
    curve = {}
    for item in rows["C"]["tariff"]:
        line = {"none": (base, 0)}
        line.update({k: (v["utility"], v["tariff"][item]) for k, v in rows.items()})
        curve[item] = envelope(line)
    return dict(arms=rows, best_by_price=curve)


if __name__ == "__main__":
    print(json.dumps(derive(json.loads((HERE/"lock.json").read_text()),
                            json.loads((HERE/"results.json").read_text())), sort_keys=True, indent=2))
