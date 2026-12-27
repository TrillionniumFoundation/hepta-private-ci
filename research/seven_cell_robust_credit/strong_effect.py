"""Simultaneous lower effect sizes obtained from the frozen sign test. Stdlib only."""
from fractions import Fraction as F
import json
from pathlib import Path
import sys

from scale_audit import check


UNIT = 10**8
OUT = 10**12
PLANS = {"iid":(118250000,152600000,11,F("1.9")),
         "ood":(111000000,205100000,25,F(4)),
         "pooled":(117625000,205100000,25,F(5))}
SIZES = [32768,65536,131072,262144]


def lower(m,b,n):
    margin = F(m,UNIT)-11
    check(margin>=0)
    return b*margin/(n+margin)


def cuts(n,name,rec):
    a,cap,D,b = PLANS[name]
    limits = [F("1.9"),F(2),b]
    check(5-1-F(cap,UNIT)>=limits[0] and 8-6>=limits[1])
    check(D-1-F(a,UNIT)-20*F(cap-a,UNIT)>=b)
    check(rec["child"]==a and -UNIT<=rec["worst_parent"]<=cap)
    raw = rec["log_lower"]
    check(rec["passed"]==(min(raw)>=11*UNIT))
    if not rec["passed"]:
        return None
    bounds = [lower(m,q,n) for m,q in zip(raw,limits,strict=True)]
    for m,q,t in zip(raw,limits,bounds,strict=True):
        check(t>=0 and q>t and F(m,UNIT)-n*t/(q-t)==11)
    mean,calls,risk = bounds
    vals = [mean,risk,calls,mean+risk/4+calls/100]
    return [x*OUT//1 for x in vals]


def audit(raw):
    stages = []
    complete = False
    for i,item in enumerate(raw["prefixes"]):
        n = SIZES[i]
        check(item["pairs"]==n and not complete)
        groups = {}
        for law in ("learned","independent"):
            result = item["cert"][law]
            check(result["pairs"]==n and result["native_calls"]==9*n)
            for name in PLANS:
                groups[name+"/"+law] = cuts(n,name,result["groups"][name])
            check(result["passed"]==all(groups[k+"/"+law] is not None for k in PLANS))
        complete = all(t is not None for t in groups.values())
        check(complete==item["passed"])
        stages.append(dict(pairs=n,all_pass=complete,lower=groups))
    check(complete or stages[-1]["pairs"]==SIZES[-1])
    return dict(units=OUT,order=["mean","risk_reduction","calls_reduction","J"],
                stages=stages,passed=complete)


if __name__=="__main__":
    print(json.dumps(audit(json.loads(Path(sys.argv[1]).read_bytes())),indent=2,sort_keys=True))
