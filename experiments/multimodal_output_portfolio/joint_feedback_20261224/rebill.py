"""Amount payable given the signed cumulative exchange before and after a trade."""
import json
from itertools import product

CAP = 15*2**20
REFUSE = CAP+1


def rebill(base, prior, signed, level, witness):
    if not (0 <= base <= CAP and 0 <= prior <= 2*CAP and 0 <= signed <= 2*CAP
            and 0 <= level <= 4 and 0 <= witness <= CAP):
        return REFUSE
    delta = signed-CAP
    if witness != abs(delta)*level//4:
        return REFUSE
    adjusted = base+(witness if delta >= 0 else -witness)-(prior-CAP)
    return adjusted if 0 <= adjusted <= CAP else REFUSE


def cases():
    for base, prior, dx, k in product((0, 1234, CAP), (0, CAP, 2*CAP),
                                      (-CAP, -43, 0, 19, CAP), range(5)):
        w = abs(dx)*k//4
        for t in (w, w+1):
            yield (base, prior, CAP+dx, k, t)


def workload():
    return dict(schema="hepta.hia.agent.workload.v1", warmup_iterations=1, repetitions=3, cases=[
        dict(function="rebill", arguments=list(x), expected=dict(status="returned", values=[rebill(*x)]))
        for x in cases()])


if __name__ == "__main__":
    print(json.dumps(workload(), separators=(",", ":")))
