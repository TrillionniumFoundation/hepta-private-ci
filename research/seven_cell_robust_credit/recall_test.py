"""Numerical and expiry checks. No BFCL data needed."""
from fractions import Fraction as F
from itertools import product
import json
import os
from pathlib import Path
import sys

from quarter_bare import mapped
from recall_live import LOCK
from recall_review import Window
from sense_prepare import check,digest


def expect_refusal(work):
    try:
        work()
    except ValueError:
        return 1
    raise ValueError("expected a refusal")


def run(folder):
    w = Window(1)
    refused = expect_refusal(lambda:w.enter(1,0,3))
    w.enter(0,1,4)
    refused += expect_refusal(lambda:w.enter(1,1,2))
    refused += expect_refusal(lambda:w.buy(1,0))
    refused += expect_refusal(lambda:w.buy(0,True))
    check(w.buy(0,2)==0,"complement")
    refused += expect_refusal(lambda:w.buy(0,2))
    refused += expect_refusal(lambda:w.carry([[0,0],[0,1]]))
    refused += expect_refusal(lambda:w.carry([[0,2]]))
    w.carry([[0,3]])
    refused += expect_refusal(lambda:w.buy(0,3))
    w.enter(1,0,2)
    refused += expect_refusal(lambda:w.buy(0,0))
    check(w.buy(0,3)==0 and w.buy(1,0)==1,"earlier observer")
    w.carry([[1,1]])
    w.enter(2,1,1)
    w.carry([])
    w.enter(3,1,2)
    refused += expect_refusal(lambda:w.buy(1,1))
    refused += expect_refusal(lambda:w.carry([[3,0]]))
    w.carry([])
    w.enter(4,1,1)
    refused += expect_refusal(lambda:w.buy(3,1))
    w.carry([])
    w.enter(5,1,1)
    w.carry([])
    refused += expect_refusal(lambda:w.enter(6,0,1))
    w.enter(6,1,1)
    w.carry([])
    owned = []
    order = mapped(folder,LOCK,"recall",owned)["recall_weight"]
    values = {}
    valid = errors = 0
    try:
        invalid = 2**64-1
        for w,n,k in product((0,1,2,7,11,124,127,128,129,1000,9999,10000,10001,invalid),
                             (*range(130),invalid),(*range(9),invalid)):
            rank = order(w,n,k)
            if w<=10000 and 1<=n<=128 and 1<=k<=7:
                check(rank==(w*k*16384)//n,"floor")
                value = F(w*k,n)
                check(values.setdefault(value,rank)==rank,"equal ratios")
                valid += 1
            else:
                check(rank==invalid,"invalid arguments")
                errors += 1
        ordered = [values[k] for k in sorted(values)]
        check(all(a<b for a,b in zip(ordered,ordered[1:])),"ordering")
        check(order(1,127,1)>order(1,128,1),"close")
        check(100//127==100//128,"small scale negative control")
    finally:
        while owned:
            os.close(owned.pop())
    return dict(source=digest(Path(__file__)),kernel=LOCK,access_refusals=refused,
                valid=valid,distinct=len(ordered),domain_refusals=errors)


if __name__=="__main__":
    print(json.dumps(run(Path(sys.argv[1])),indent=2,sort_keys=True))
