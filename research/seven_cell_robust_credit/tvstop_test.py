"""Direct native paths, failure boundaries, conditional-radius cases and GPU cross-checks."""
from itertools import product
import json
from pathlib import Path
import sys

from deferred_check import HERE
from fremont_reference import recorded
from scale_audit import check
from settle_split_check import digest
from tvstop import BAD,Guard,PAY


def network():
    cpu,device,receipt = [recorded("tvstop_"+k+".json") for k in ("cpu","device","receipt")]
    raw = (HERE/"tvstop_device.json").read_bytes()
    check(receipt["artifact"]=={"size":len(raw),"sha256":digest(raw)})
    check(receipt["source"]==digest((HERE/"tvstop_device.py").read_bytes()))
    check(receipt["release"]=="released" and receipt["stopped"] and receipt["missing"]==[])
    check(receipt["outcome"]["compute_succeeded"] and device["device"]=="Tesla T4")
    check(device["allocated"]<3*1024**3)
    for x,y in zip(device["results"],cpu["results"],strict=True):
        check(x==dict(y,tensor="cuda:0"))
    return sum(t["cases"] for t in cpu["results"])


def direct(api):
    n = 5
    possible = [p for p in product(range(n+1),repeat=3) if sum(p)==n]
    out = bytearray()
    passed,range_only,omitted = 0,0,0
    for r in range(n+1):
        for v in product(range(3),repeat=6):
            b,c = v[:3],v[3:]
            gain = [y-x for x,y in zip(b,c,strict=True)]
            def score(q):
                return sum(i*j for i,j in zip(q,gain,strict=True))
            def cdf(q):
                return all(sum(q[j] for j in range(3) if b[j]<=a)>=sum(
                           q[j] for j in range(3) if c[j]<=a) for a in (0,1,2))
            values = {q:(score(q),int(cdf(q))) for q in possible}
            for p in possible:
                result = api.audit(p,b,c,r)
                expected = [values[q] for q in possible if sum(abs(q[j]-p[j]) for j in range(3))<=2*r]
                mean = min(x[0] for x in expected)
                order = min(x[1] for x in expected)
                check(mean==result["worst"] and result["ordered"]==order)
                check(result["action"]==(4 if mean>0 and order else 1))
                out.extend((mean+32,order))
                passed += int(result["action"]==4)
                coarse = values[p][0]-r*(max(gain)-min(gain))
                range_only += int(order and mean>0>=coarse)
                naive = all(d==0 or u>=d+2*r for _,u,d,_,_ in result["points"])
                omitted += int(naive and not order and mean>0)
    head = recorded("tvstop_cpu.json")["results"][0]
    check(digest(out)==head["digest"] and passed==sum(head["passed"]))
    return dict(all_cases=len(out)//2,accepted=passed,extra_over_range=range_only,
                unsafe_orders_if_zero_mass_adverse_ignored=omitted)


def malformed(api):
    check(api.invoke("crossing",6,2,1,2,8)==1)
    check(api.invoke("crossing",6,2,1,3,8)==0)
    check(api.invoke("crossing",0,0,0,1,1)==1)
    check(api.invoke("crossing",0,0,1,1,1)==0)
    count = 0
    for args in ((0,0,0,0,0),(0,0,0,0,1000001),(0,0,2,0,7),(0,1,0,0,7),(4,4,1,2,7),
                 (8,0,1,0,7),(0,8,1,0,7),(0,0,1,8,7),(BAD,BAD,1,0,BAD)):
        check(api.invoke("crossing",*args)==BAD)
        count += 1
    for args in ((1000001,0,0),(0,4000000001,0),(0,0,4*10**15+1),(1000000,4*10**9,1),(BAD,BAD,BAD)):
        check(api.invoke("debit",*args)==BAD)
        count += 1
    for a,b,ok,credit,fee in product([0,1,2,3,4,5,BAD],[0,1,2,3,4,5,BAD],[0,1,2,BAD],
                                      [0,1,2*10**15,2*10**15+1,BAD],[0,1,4*10**15,BAD]):
        good = a in (1,2,3) and b in (0,4,5) and ok==1 and fee<credit<=2*10**15
        check(api.invoke("stop_if",a,b,ok,credit,fee)==(b if good else a))
        count += 1
    for bad in (([],[],[],0),([1],[0],[PAY+1],0),([0],[0],[1],0),([1],[0],[1],2),
                ([1000001],[0],[1],0),([1],[],[1],0),([True],[0],[1],0),
                ([1],[0],[1],-1),([1],[0],[1],0.0),([1]*513,[0]*513,[1]*513,0)):
        check(api.choose(bad,3,0)==3)
        count += 1
    check(api.audit([1000000,0],[-PAY,PAY],[PAY,-PAY],500000)["action"]==1)
    check(api.audit([1000000,0],[-PAY,PAY],[PAY,-PAY],499999)["action"]==4)
    return count


def conditioning():
    # All vectors on a 4-outcome root. Condition on visiting the first two paths.
    cases = 0
    max_jump = 0
    for n in range(2,10):
        laws = [x for x in product(range(n+1),repeat=4) if sum(x)==n and x[0]+x[1]]
        for p,q in product(laws,repeat=2):
            rp,rq = sum(p[:2]),sum(q[:2])
            diff = abs(q[0]*rp-p[0]*rq)
            budget = sum(max(a-b,0) for a,b in zip(p,q,strict=True))
            check(diff<=min(rp,rq)*budget)
            if budget and diff==rp*rq:
                max_jump = max(max_jump,n/budget)
            cases += 1
    return dict(ordered_pairs=cases,largest_amplification=max_jump)


if __name__=="__main__":
    api = Guard(Path(sys.argv[1]))
    try:
        report = dict(gpu_match=network(),law=direct(api),negative_and_boundary=malformed(api),
                      reach=conditioning(),calls=api.calls)
        print(json.dumps(report,indent=2,sort_keys=True))
    finally:
        api.close()
