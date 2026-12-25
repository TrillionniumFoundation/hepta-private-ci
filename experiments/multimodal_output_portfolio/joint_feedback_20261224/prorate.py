"""An offset-encoded signed numerator, exact toward-zero rounding and previous balance."""
from itertools import product
import json
from rebill import CAP, REFUSE


def prorate(base, prior, numer, shifted):
    if not (0 <= base <= CAP and 0 <= prior <= 2*CAP and 0 <= numer <= 8*CAP and 0 <= shifted <= 2*CAP):
        return REFUSE
    dx = numer-4*CAP
    if shifted != CAP+int(dx/4):
        return REFUSE
    amount = base+shifted-prior
    return amount if 0 <= amount <= CAP else REFUSE


def workload():
    cases = []
    for x, p, n in product((0, 11, CAP), (0, CAP, CAP+13, 2*CAP, 2**32-1),
                           (0, 3, 4*CAP-5, 4*CAP-1, 4*CAP, 4*CAP+1, 4*CAP+5, 8*CAP-3, 8*CAP, 8*CAP+1)):
        for step in (-1, 0, 1):
            s = (CAP+int((n-4*CAP)/4)+step)%(2**32)
            args = [x, p, n, s]
            cases.append(dict(function="prorate", arguments=args,
                              expected=dict(status="returned", values=[prorate(*args)])))
    return dict(schema="hepta.hia.agent.workload.v1", warmup_iterations=1, repetitions=3, cases=cases)


if __name__ == "__main__":
    print(json.dumps(workload(), separators=(",", ":")))
