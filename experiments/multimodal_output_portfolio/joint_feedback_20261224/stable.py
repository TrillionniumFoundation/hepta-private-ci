"""Test whether any future affordable text update could exceed the current stability allowance."""
from itertools import product
import json
from debit import UNIT


def stable(held, cash, allowance):
    if not (0 <= held <= UNIT and 0 <= cash <= 15*UNIT and 0 <= allowance <= UNIT):
        return 2
    return int(min(UNIT-held, cash//4) <= allowance)


def workload():
    values = list(product((0, UNIT-1, UNIT, UNIT+1, 2**32-1), (0, 4, 15*UNIT, 15*UNIT+1),
                          (0, 1, UNIT, UNIT+1, 2**32-1)))
    for limit in (0, 1, UNIT//3, UNIT-1):
        for amount in (UNIT-limit-1, UNIT-limit, UNIT-limit+1):
            for slack in (-1, 0, 1):
                values.append((amount, 4*(limit+1)+slack, limit))
    cases = [dict(function="stable", arguments=list(v),
                  expected=dict(status="returned", values=[stable(*v)])) for v in values]
    return dict(schema="hepta.hia.agent.workload.v1", warmup_iterations=1, repetitions=3, cases=cases)


if __name__ == "__main__":
    print(json.dumps(workload(), separators=(",", ":")))
