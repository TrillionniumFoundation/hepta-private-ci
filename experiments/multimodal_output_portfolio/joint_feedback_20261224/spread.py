"""Q24 cut points suffice to recover four nonnegative quantities with exact total."""
from itertools import product
import json
from debit import UNIT


def spread(head, a, b, c):
    if not (0 <= head <= 3 and 0 <= a <= b <= c <= UNIT):
        return UNIT+1
    return (a, b-a, c-b, UNIT-c)[head]


def workload():
    v = (0, UNIT//3, UNIT, UNIT+1)
    args = product([0, 1, 2, 3, 4, 2**32-1], v, v, v)
    return dict(schema="hepta.hia.agent.workload.v1", warmup_iterations=1, repetitions=3, cases=[
        dict(function="spread", arguments=list(x), expected=dict(status="returned", values=[spread(*x)]))
        for x in args])


if __name__ == "__main__":
    print(json.dumps(workload(), separators=(",", ":")))
