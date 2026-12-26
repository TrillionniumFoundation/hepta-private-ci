"""Remaining production scale as a numerator with constant denominator 15 * Q24."""
import json
from debit import UNIT

CAP = 15*UNIT
REJECT = CAP+1


def room(prior, left):
    if not (0 <= prior <= UNIT and 0 <= left <= CAP):
        return REJECT
    return min(15*(UNIT-prior), left)


def workload():
    pairs = []
    for u in (0, 1, UNIT//3, UNIT//2, UNIT-1, UNIT):
        pivot = 15*(UNIT-u)
        for v in (0, 1, max(0, pivot-1), pivot, pivot+1, CAP, CAP+1):
            pairs.append((u, v))
    for u in (UNIT+1, 2**28, 2**31, 2**32-1):
        for v in (0, 1, CAP, 2**32-1):
            pairs.append((u, v))
    cases = [dict(function="room", arguments=[u, v],
                  expected=dict(status="returned", values=[room(u, v)])) for u, v in pairs]
    return dict(schema="hepta.hia.agent.workload.v1", warmup_iterations=1, repetitions=3, cases=cases)


if __name__ == "__main__":
    print(json.dumps(workload(), separators=(",", ":")))
