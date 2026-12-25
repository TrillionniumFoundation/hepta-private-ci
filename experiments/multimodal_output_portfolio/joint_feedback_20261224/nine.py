"""Single family, prespecified signs and a separate keep/replace gate."""
from math import comb
from statistics import mean

from verify_spoken import require

ARMS = {
    "A": "leak_exchange_mean", "B": "leak_exchange_risk", "C": "centered_exchange_mean",
    "D": "centered_exchange_risk", "O": "centered_exchange_risk_off",
    "S": "centered_schedule_risk", "P": "centered_protected", "F": "centered_cushion",
    "L": "leak_protected", "G": "gru_protected", "Q": "q_risk", "T": "qlocal_risk",
}
PAIRS = ("P-O", "F-O", "D-O", "D-S", "P-L", "P-G", "B-A", "D-C", "D-C-B+A", "Q-T")
EPS = 1.e-12


def compute(key, v):
    if key == "D-C-B+A":
        return (v["D"]-v["C"])-(v["B"]-v["A"])
    a, b = key.split("-")
    return v[a]-v[b]


def sign(lo, hi):
    n = lo+hi
    return min(1., 2*sum(comb(n, k) for k in range(1+min(lo, hi)))/2**n)


def adjustment(rows):
    order = sorted(PAIRS, key=lambda s: rows[s]["p"])
    h = 0.
    for j, k in enumerate(order):
        z = rows[k]
        h = min(1., max(h, (len(order)-j)*z["p"]))
        z["holm"] = h
        z["direction"] = 0
        for direction in (1, -1):
            if h <= .05 and min(direction*z["pooled"], direction*z["average"],
                               direction*(z["above"]-z["below"])) > 0.:
                z["direction"] = direction


def contrasts(pooled, people):
    results = {}
    for key in PAIRS:
        dx = [compute(key, x) for x in people]
        a, b = sum(v > EPS for v in dx), sum(v < -EPS for v in dx)
        results[key] = dict(pooled=compute(key, pooled), average=mean(dx), low=min(dx), high=max(dx),
                            above=a, below=b, ties=len(dx)-a-b, p=sign(a, b))
    adjustment(results)
    return results


def decision(results, stress, floor, paid):
    gate = {}
    for key, policy in stress.items():
        risk = policy["robust"]
        margin = floor if key == "F" else 0.
        checks = dict(direction=results[key+"-O"]["direction"] == 1, paid=paid[key],
                      improvement=risk[0] < -EPS, people=max(policy["people"]) <= 0.,
                      transformed=risk[0] <= -margin,
                      **{k: v <= -margin for k, v in zip(("text", "image", "energy", "motion"),
                                                       risk[1:], strict=True)})
        gate[key] = dict(checks=checks, margin=margin, replace=all(checks.values()))
    return gate
