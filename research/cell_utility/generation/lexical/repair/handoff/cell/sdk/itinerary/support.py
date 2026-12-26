"""Exact subsample sensitivity of the equal-price route choice, anonymous counts only."""
import json
from math import comb
from pathlib import Path

HERE = Path(__file__).resolve().parent


def supports(report):
    locations = report["location"]
    a, b = locations["home"], locations["away"]
    positive = a["N"]-a["tasks"]
    negative = 2*b["tasks"]-b["N"]
    neutral = a["tasks"]+b["tasks"]-positive-negative
    return positive, negative, neutral


def summary():
    train = json.loads((HERE/"lock.json").read_text())
    tests = json.loads((HERE/"results.json").read_text())
    pos, neg, ties = supports(train["sample"])
    if (pos, neg, ties) != (1, 20, 6):
        raise ValueError("training witness counts differ")
    costs = train["sample"]["totals"]
    teaching = sum(costs[k]["entered"] for k in ("D", "B", "M", "N"))
    holdout = {}
    for name, entry in tests.items():
        a, b, t = supports(entry["readings"])
        holdout[name] = dict(home_favors_B=a, away_favors_N=b, neutral=t,
                             fixed_N_regret=a, fixed_B_regret=b)
    values = {}
    for k in range(1, pos+neg+ties+1):
        total = comb(pos+neg+ties, k)
        conditional = pooled = count = 0
        for i in range(pos+1):
            for j in range(neg+1):
                needed = k-i-j
                if 0 <= needed <= ties:
                    ways = comb(pos, i)*comb(neg, j)*comb(ties, needed)
                    conditional += ways*int(i > 0)
                    pooled += ways*int(i > j)
                    count += ways
        if count != total or conditional*27 != k*total or pooled != comb(6, k-1):
            raise ValueError("subset calculation")
        values[str(k)] = dict(total=total, grouped_home_B=conditional, pooled_B=pooled)
    return dict(teacher_calls=teaching, subset_counts=values, witnesses=holdout)


if __name__ == "__main__":
    print(json.dumps(summary(), sort_keys=True, indent=2))
