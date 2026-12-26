"""Causal choice from frozen empirical reference endpoints. No target outcomes or stream metadata."""
from collections import deque
from fractions import Fraction
import json
import os
from pathlib import Path
import sys

from quarter_bare import mapped
from sense_prepare import HERE, check, digest, dump, pin

LOCK = "adeee8859cf4960072d3e55085ace6a8bb71fe730582f2d3b4162d279cb0bcec"
PLAN = "909079e79cbacd8e39662b67ef7f0c03c6d251b66d4f93f4c30a642e55c00a26"
PRIOR = "475f58dcf76013748b1284923b9f1ea81733a570986be2d93671684f0d6b441d"
NAMES = ("shift","plain","half")


def thresholds():
    check(digest(HERE/"SHIFT_PLAN.md")==PLAN and digest(HERE/"follow_limits.json")==PRIOR,"references")
    tables = json.loads((HERE/"follow_limits.json").read_bytes())["domains"]
    result = {}
    for name, reference in tables.items():
        b,d = [reference[k]["counts"] for k in "BD"]
        delta_b,delta_d = [r["top_guarded"]-r["chosen"] for r in (b,d)]
        num = delta_d*b["forced_multi"]-delta_b*d["forced_multi"]
        den = delta_d*b["n"]-delta_b*d["n"]
        check(delta_d>0>delta_b and 0<num<den<=2**32-1,"orientation")
        check(b["forced_multi"]*d["n"]>d["forced_multi"]*b["n"],"ordered")
        result[name] = [num,den]
    return result


def specs(params):
    x,y = params
    return ((x,y,1),(x,y,0),(1,2,0))


class Stream:
    def __init__(self,fn,params):
        self.fn = fn
        self.edges = specs(params)
        self.history = deque(maxlen=64)

    def before(self):
        n = len(self.history)
        m = sum(self.history)
        return [self.fn(m,n,*p) for p in self.edges]

    def after(self,observed):
        check(type(observed) is bool,"history")
        self.history.append(observed)


def audit(folder):
    owned = []
    edges = thresholds()
    try:
        fn = mapped(folder,LOCK,"shift",owned)["shift_pick"]
        params = sorted({x for t in edges.values() for x in specs(t)}|{(0,1,0),(1,1,1),(1,1,0),
                         (2**32-1,2**32-1,1),(2**32-2,2**32-1,0)})
        answers = bytearray()
        for x,y,guard in params:
            for n in range(65):
                for m in range(n+1):
                    value = fn(m,n,x,y,guard)
                    expect = n>=16 and Fraction(m,n)+Fraction(guard,8)<Fraction(x,y)
                    check(value==int(expect),"rational decision")
                    answers.append(value)
        outside = [(1,0,1,2,0),(0,65,1,2,0),(64,64,0,0,1),(10,16,3,2,1),
                   (15,32,1,2**32,1),(0,16,1,2,2),(2**64-1,1,1,2,1)]
        for args in outside:
            check(fn(*args)==2**64-1,"rejection")
        return dict(plan=PLAN,prior=PRIOR,edge=edges,library=LOCK,code=digest(Path(__file__)),
                    settings=params,tests=len(answers),refused=len(outside),out=pin(answers))
    finally:
        for fd in owned:
            os.close(fd)


if __name__=="__main__":
    print(json.dumps(audit(Path(sys.argv[1])),indent=2,sort_keys=True))
