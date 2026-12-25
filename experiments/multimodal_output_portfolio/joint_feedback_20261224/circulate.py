"""One checked receiver in a two-date capital exchange. Two successful calls fund a joint exchange."""
from itertools import product
import json
from debit import UNIT

CAP = 15*UNIT//16
REJECT = CAP+1


def circulate(origin, row, column, delta):
    if min(origin, row, column, delta) < 0 or origin+max(row, column) > CAP or delta > min(row, column):
        return REJECT
    return origin+delta


def workload():
    v = (0, 1, CAP//2, CAP, 2**32-1)
    return dict(schema="hepta.hia.agent.workload.v1", warmup_iterations=1, repetitions=3, cases=[
        dict(function="circulate", arguments=list(x), expected=dict(status="returned", values=[circulate(*x)]))
        for x in product((0, CAP//2, CAP, 2**32-1), v, v, v)])


if __name__ == "__main__":
    print(json.dumps(workload(), separators=(",", ":")))
