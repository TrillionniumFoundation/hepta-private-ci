"""Exhaustive HIA gate behavior, paired with direct integer logic and changed weights."""
from pathlib import Path
import json
import booking_register as g
from itertools import product


def run():
    result=json.loads((Path(__file__).resolve().parent/"booking_reg_physical.json").read_bytes())
    w=g.verify(g.immutable(result["read"]["table"]))
    if w!=g.immutable(g.program()):
        raise ValueError("logical table")
    accepted=[]
    for n,bits in enumerate(product(range(2),repeat=len(g.TESTS))):
        if g.release(bits,w):
            accepted.append(n)
    if accepted!=[4095]:
        raise ValueError("HIA mismatch")
    sensitivity=[]
    for i,row in enumerate(w):
        for j,x in enumerate(row):
            if x:
                v=[list(r) for r in w]
                v[i][j]=0
                try:
                    g.verify(g.immutable(v))
                except ValueError:
                    sensitivity.append([i,j])
    all_bits=sum(1 for _ in product(range(2),repeat=len(g.TESTS)))
    return dict(choices=16,gate_cases=all_bits,accepted=accepted,individual_zero_rejected=sensitivity,
                nonzero=len(result["coordinates"]),device_actions=0)


if __name__=="__main__":
    print(json.dumps(run(),sort_keys=True))
