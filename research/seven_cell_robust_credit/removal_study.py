"""Slow, uncompressed leave-one-out audit and independent cash calculations."""
from collections import Counter
from itertools import product
import json
from pathlib import Path
from random import Random
import sys

from episode_fit import GROUPS
from priced_transfer import streams
from removal import BAD,B,CREDIT,MODES,ROBUST,SAFE,Balance,Gates,Sensitivity
from sense_prepare import HERE,check,digest
from tandem import Core,KEYS


def optimum(m,n,z,p):
    return max(m+z+p,m+n+z+p)-max(0,p)


def recompute(records):
    bins = Counter()
    for m,d,e in records:
        bins["m"] += m
        bins[(d>0)-(d<0)] += e
    u,n,z,p = bins["m"],bins[-1],bins[0],bins[1]
    value = optimum(u,n,z,p)
    worst = value
    up = p
    down = n
    for m,d,e in records:
        nn = n-e*(d<0)
        pp = p-e*(d>0)
        alt = optimum(u-m,nn,z-e*(d==0),pp)
        worst = min(worst,alt)
        up = min(up,pp)
        down = max(down,nn)
    return value,worst,n,down,p,up


def walk(core,gates,episodes):
    account = Balance(core,gates)
    bags = {key:[] for key in KEYS}
    values = {key:recompute([]) for key in KEYS}
    ledgers = dict.fromkeys(MODES,CREDIT)
    reports = {name:Counter() for name in MODES}
    lowest = dict.fromkeys(MODES,0)
    removed = 0
    for g in episodes:
        a = int(g[0]>0)
        wants = account.start(a)
        v,w = (values[a,1,c] for c in (0,1))
        total = v[0]+w[0]
        bound = min(v[1]+w[0],v[0]+w[1])
        b,c = int(g[1]>0),int(g[2]>0)
        _,_,n,down,p,up = values[a,b,c]
        plans = account.advance(wants,a,g[1],g[2])
        observed = account.finish(plans,g)
        for name in MODES:
            start = ledgers[name]
            robust = name in ROBUST
            safe = name in SAFE
            a1 = (bound if robust else total)>0
            allow = not safe or start>=2176
            check(wants[name]==int(a1 and allow),"first-stage optimality")
            u = b*int(a1 and allow)
            mid = start+u*g[2]
            a2 = ((down if robust else n)>=0) if u else ((up if robust else p)>0)
            q = int(a2 and (not safe or mid>=1088))
            check(plans[name]==(u,q,mid),"second-stage optimality")
            v2 = u if g[-2]==0 else (max(u,q) if g[-2]>0 else min(u,q))
            end = mid+v2*g[-1]
            check(observed[name]==(u,v2,end-start) and account.cash[name]==end,"returns")
            ledgers[name] = end
            lowest[name] = min(lowest[name],mid-CREDIT,end-CREDIT)
            reports[name].update(net=end-start,first=mid-start,initial=u,next=v2,changes=u+(u!=v2),
                                 blocked1=int(a1 and not allow),blocked2=int(a2 and not q),
                                 both=int(u and not v2))
        bucket = bags[a,b,c]
        bucket.append((g[2],g[-2],g[-1]))
        values[a,b,c] = recompute(bucket)
        removed += len(bucket)
    for name,r in reports.items():
        r["low"] = lowest[name]
        r["exhausted"] = int(ledgers[name]<1088)
    return reports,removed


def probes(gates):
    rng = Random(518)
    count = 0
    expanded = 0
    for block in range(80):
        raw = []
        sensitivity = Sensitivity()
        sums = [0]*4
        for j in range(1,65):
            m = rng.choice([-1088,960,0,rng.randint(-1088,960)])
            d = rng.choice([-1,0,1])
            e = rng.choice([-1088,960,0,rng.randint(-1088,960)])
            raw.append((m,d,e))
            sums[0] += m
            sums[2+d] += e
            sensitivity.update(m,d,e)
            value,worst,n,down,p,up = recompute(raw)
            check(sensitivity.threshold(sums)==value-worst,"removal")
            check(down-n==sensitivity.down and p-up==sensitivity.up,"second threshold")
            expanded += j
            count += 1
    edges = 0
    for cash,m,hold,tail,d,e in product((1087,1088,2175,2176),(-1088,960),(0,1),(0,1),(-1,0,1),(-1088,960)):
        offer = gates.first(4*B+1,4*B,0,cash)
        check(offer==int(cash>=2176),"first reserve")
        u = offer*hold
        amount = cash+u*m
        q = gates.next(u,B-1,B+tail,0,0,amount)
        check(q in (0,1),"admitted")
        v = q if (q-u)*d>0 else u
        check(amount+e*v>=0,"second reserve")
        edges += 1
    invalid = (gates.first(0,8*B+1,0,0),gates.first(4*B,4*B,1921,CREDIT),
               gates.next(1,B,B,0,0,1087),gates.next(0,B,B,1089,0,1088),
               gates.next(0,B,B,0,961,1088),gates.next(2,B,B,0,0,CREDIT))
    check(all(v==BAD for v in invalid),"invalid")
    return dict(histories=count,removals=expanded,prices=edges,refused=len(invalid))


def run(core,gates,repo):
    old = json.loads((HERE/"tandem_study.json").read_bytes())["groups"]
    totals = {k:Counter() for k in MODES}
    groups = {}
    removals = 0
    for mode in GROUPS:
        files = {}
        for oid,rows in streams(mode,repo):
            scores,count = walk(core,gates,rows)
            removals += count
            ref = old[mode]["files"][oid]
            check(scores["joint"]["net"]==ref["joint"] and scores["joint"]["first"]==ref["joint_first"],
                  "historical behavior")
            files[oid] = scores
            for k,v in scores.items():
                low = min(v["low"],totals[k]["low"])
                totals[k].update(v)
                totals[k]["low"] = low
        groups[mode] = files
    return dict(totals=totals,groups=groups,removals=removals,checks=probes(gates),code={k:digest(HERE/k)
        for k in ("tandem_study.json","removal.py","removal_study.py","removal_kernel.json")})


if __name__=="__main__":
    core,gates = Core(Path(sys.argv[1])),Gates(Path(sys.argv[2]))
    try:
        print(json.dumps(run(core,gates,Path(sys.argv[3])),sort_keys=True,indent=2))
    finally:
        core.close()
        gates.close()
