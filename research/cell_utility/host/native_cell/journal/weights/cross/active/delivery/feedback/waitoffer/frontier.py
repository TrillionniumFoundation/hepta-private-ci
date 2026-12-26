"""Post-run counterfactual. Commit to one offer type before any extra approval is requested."""
from collections import Counter
from fractions import Fraction
import json

from ..option.ordinary import candidates, charge
from ..option.planner import primary


def frontier():
    rows = Counter()
    for plan in primary():
        for group, offer, _, gains in candidates(plan.inputs, plan):
            if offer is None:
                continue
            start, q = offer
            paid = sum(charge(plan.inputs, group, start, q).values())
            wait = max(gains[j] for j in range(start, len(plan.inputs)))
            if wait <= paid or paid < 0:
                raise ValueError("invalid threshold")
            rows[(Fraction(paid, wait), len(group), paid, wait)] += 1
    points = {Fraction(x, 10) for x in range(11)} | {key[0] for key in rows}
    curve = []
    for p in sorted(points):
        net = 0
        accept = 0
        for (cut, n, a, b), count in rows.items():
            net += count*max(a, b*p)
            accept += count*n*int(p >= cut)
        curve.append(dict(probability=str(p), expected_reads_saved=str(net), wait_attempts=accept))
    return dict(classes=[dict(cut=str(c), cases=n, paid=a, wait=b, groups=m)
                         for (c, n, a, b), m in sorted(rows.items())], curve=curve)


if __name__ == "__main__":
    print(json.dumps(frontier(), sort_keys=True, separators=(",", ":")))
