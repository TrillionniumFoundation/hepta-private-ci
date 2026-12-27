"""Boundary, finite adversarial charge and recorded E6 tests for the signed-free fee gate."""
from collections import Counter
from fractions import Fraction as F
from itertools import product
import json
import os
from pathlib import Path
import sys

from fremont_reference import recorded
from quarter_bare import mapped
from scale_audit import check

PIN = "083bdfdc716eb221e619be453ba7b1d8ee3b58c8f18e12e8a4de9b687cae4b6b"
MAX = 10**17
BAD = 2**64-1


def oracle(m,r,j,u,b):
    if max(m,r,j,u,b)>MAX:
        return BAD
    mean = min(b,u)
    tail = min(b,20*u)
    return int(m>=mean and r>=tail and j>mean+F(tail,4))


def envelopes(verify):
    # Forty equal probability atoms. Last 36 losses are -5 with zero charge.
    # The two largest of the other four determine CVaR95, even with ties.
    count = Counter()
    for x in product(range(-1,2),repeat=4):
        old = sum(sorted(x)[-2:])
        for bound in range(5):
            best = {}
            for z in product(range(bound+1),repeat=4):
                use = sum(z)
                tail = sum(sorted(a+b for a,b in zip(x,z,strict=True))[-2:])-old
                best[use] = max(best.get(use,0),tail)
                count["allocations"] += 1
            for use in range(4*bound+1):
                # Multiply gains by 40 so that a mean charge is integral.
                tail = 20*best[use]
                check(tail==min(40*bound,20*use))
                j = use+tail//4
                check(verify(use,tail,j,use,40*bound)==0)
                check(verify(use,tail,j+1,use,40*bound)==1)
                if tail:
                    check(verify(use,tail-1,j+1,use,40*bound)==0)
                    check(verify(use-1,tail,j+1,use,40*bound)==0)
                count["extrema"] += 1
    return count


def boundary(verify):
    # Cover all boundary sides, overflow sentinels and sub-unit ties.
    n = 0
    for u,b in product((0,1,2,5,21,MAX//20,MAX//20+1,MAX-1,MAX,MAX+1,BAD),repeat=2):
        v,w = min(u,b),min(20*u,b)
        for m,r,j in product(*[sorted({0,MAX,MAX+1,BAD,max(0,q-1),q,min(BAD,q+1)}) for q in
                               (v,w,min(BAD,v+w//4))]):
            verify(m,r,j,u,b)
            n += 1
    return n


def actual(verify):
    info = recorded("fee_inputs.json")
    ref = recorded("guard_cost.json")
    check(info["commit"]==ref["main"] and info["manifest"]==ref["manifest"])
    check(info["fields"]==["mean","risk","calls","J"] and info["scale"]==10**12)
    results = {}
    for name,law,cohort,m,r,n,j in info["rows"]:
        check(min(m,r,n,j)>0 and max(m,r,n,j)<MAX)
        previous = next(row for row in ref["trial"]["prices"][name]["rows"]
                        if (row["law"],row["cohort"])==(law,cohort))
        check(all(abs(previous[k]*info["scale"]-v)<1.001 for k,v in zip(info["fields"],(m,r,n,j),strict=True)))
        fees = {}
        for label,multiple in (("fixed",1),("double",2),("five",5),("average",20)):
            lo,hi = 0,min(MAX//multiple,m+1)
            check(verify(m,r,j,lo,multiple*lo)==1 and verify(m,r,j,hi,multiple*hi)==0)
            while hi-lo>1:
                mid = (hi+lo)//2
                if verify(m,r,j,mid,multiple*mid):
                    lo = mid
                else:
                    hi = mid
            check(lo==min(m,r//multiple,(4*j-1)//(4+multiple)))
            fees[label] = lo
        check(len(fees)==4)
        results.setdefault(name,{})[law+"/"+cohort] = fees
    for k,v in results.items():
        check(len(v)==6)
        for case in ("fixed","average"):
            gate = min(r[case] for r in v.values())
            limit = F(ref["trial"]["prices"][k]["worst"][case]["value"])*info["scale"]
            check(0<=limit-gate<2)
    return results


def main(lib):
    owned = []
    total = Counter()
    try:
        raw = mapped(lib,PIN,"fee",owned)["admit_fee"]
        def verify(*inputs):
            check(len(inputs)==5 and all(type(x)==int and 0<=x<=BAD for x in inputs))
            decision = raw(*inputs)
            check(decision==oracle(*inputs))
            total["accept" if decision==1 else "hold" if decision==0 else "invalid"] += 1
            return decision
        extreme = envelopes(verify)
        edges = boundary(verify)
        sample = actual(verify)
        return dict(calls=total,extreme=extreme,edges=edges,units=10**12,records=sample)
    finally:
        while owned:
            os.close(owned.pop())


if __name__=="__main__":
    print(json.dumps(main(Path(sys.argv[1])),sort_keys=True,indent=2))
