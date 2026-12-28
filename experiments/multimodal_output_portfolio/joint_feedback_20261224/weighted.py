"""Integer capital times paid holdings, summed before the one and only floor division."""
from itertools import product
import json

Q = 1 << 24
CAP = Q*Q
REFUSE = CAP+1


def weighted(prior, capital, amount):
    if not (0 <= prior <= CAP and 0 <= capital <= Q and 0 <= amount <= Q):
        return REFUSE
    return min(REFUSE, prior+capital*amount)


def workload():
    values = list(product((0, 1, Q, CAP-1, CAP, CAP+1, 2**64-1),
                          (0, 1, Q//2, Q-1, Q, Q+1, 2**32-1), (0, 1, Q, Q+1)))
    values.extend((CAP-a*b+d, a, b) for a, b in ((1, 1), (29, 313), (Q//2, Q-1)) for d in (-1, 0, 1))
    cases = [dict(function="weighted", arguments=list(v),
                  expected=dict(status="returned", values=[weighted(*v)])) for v in values]
    return dict(schema="hepta.hia.agent.workload.v1", warmup_iterations=1, repetitions=3, cases=cases)


if __name__ == "__main__":
    print(json.dumps(workload(), separators=(",", ":")))
