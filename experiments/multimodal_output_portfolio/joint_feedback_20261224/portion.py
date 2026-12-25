"""Multiply one base-16 digit against a shifted quantity, accumulating within the Q48 limit."""
from itertools import product
import json

Q = 1 << 24
CAP = Q*Q
REFUSE = CAP+1


def portion(prior, quantity, digit):
    if not (0 <= prior <= CAP and 0 <= quantity <= CAP and 0 <= digit < 16):
        return REFUSE
    return min(REFUSE, prior+digit*quantity)


def workload():
    values = list(product((0, 1, CAP, CAP+1, 2**64-1), (0, Q, CAP, CAP+1), (0, 1, 8, 15, 16)))
    values.extend((CAP-719*i+d, 719, i) for i in range(1, 16) for d in (-1, 0, 1))
    values.extend((0, i, 2**64-1) for i in (0, 1, Q, CAP, 2**64-1))
    cases = [dict(function="portion", arguments=list(v),
                  expected=dict(status="returned", values=[portion(*v)])) for v in values]
    return dict(schema="hepta.hia.agent.workload.v1", warmup_iterations=1, repetitions=3, cases=cases)


if __name__ == "__main__":
    print(json.dumps(workload(), separators=(",", ":")))
