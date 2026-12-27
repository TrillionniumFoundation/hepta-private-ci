"""Select among six scores with fixed HIA accounting and verify the entire real-weight interval."""
from contextlib import closing
from fractions import Fraction as F
from itertools import product
import json
import os
from pathlib import Path
import random
import sys

from threadpoolctl import threadpool_limits

from calendar_barrier import panel,summary
from calendar_method import ANCHOR,mutate
from deferred_check import wire
from fremont_reference import recorded
from quarter_bare import mapped
from scale_audit import check
from settle_split_check import digest

PIN = "ce4a7de533bb962299a12ad882a25dda62fd6f7b44f7b0c38d8956f8147b1209"
BAD = 2**64-1
W = 1024


class Ranking:
    def __init__(self,folder):
        self.fds = []
        self.fn = mapped(folder,PIN,"dual",self.fds)["prefer"]
        self.calls,self.bad = 0,0

    def close(self):
        while self.fds:
            os.close(self.fds.pop())

    def prefer(self,l,h,x,z,g):
        check(all(type(v)==int and 0<=v<=BAD for v in (l,h,x,z,g)))
        actual = self.fn(l,h,x,z,g)
        if max(l,x)>30000000000 or max(h,z)>1000000 or g>65535:
            ref = BAD
            self.bad += 1
        else:
            ref = int(F(l-x)+F(g,256)*(h-z)>0)
        check(actual==ref)
        self.calls += 1
        return actual

    def select(self,rows,n,g=W):
        check(len(rows)==6 and n<=1000000)
        best = 0
        for j,(loss,hit) in enumerate(rows[1:],1):
            old,prior = rows[best]
            q = self.prefer(old,n-prior,loss,n-hit,g)
            check(q in (0,1))
            if q:
                best = j
        check(best==min(range(len(rows)),key=lambda i:rows[i][0]-F(g,256)*rows[i][1]))
        return best


def probe(api):
    x = [0,1,30000000000,30000000001,BAD]
    z = [0,1,1000000,1000001,BAD]
    for row in product(x,z,x,z,[0,1,255,256,1024,65535,65536,BAD]):
        api.prefer(*row)
    rng = random.Random(80413)
    for _ in range(12000):
        v = rng.randrange(30000000001)
        m = rng.randrange(1000001)
        g = rng.randrange(65536)
        k = rng.randrange(-6,7)
        p = max(0,min(1000000,m+k))
        w = max(0,min(30000000000,v+((m-p)*g)//256+rng.randrange(-1,2)))
        api.prefer(v,m,w,p,g)
    return dict(total=api.calls,rejected=api.bad)


def interval(all_rows,seq):
    low,high,strict_low,strict_high = F(),None,False,False
    for rows,i in zip(all_rows,seq,strict=True):
        loss,hits = rows[i]
        for j,(l,h) in enumerate(rows):
            # For earlier rivals ties lose, so inequalities at these endpoints are strict.
            if h==hits:
                check(loss<l or (loss==l and j>=i))
                continue
            c = F(loss-l,hits-h)
            if hits>h and c>=low:
                strict_low = (strict_low and c==low) or j<i
                low = c
            if hits<h and (high is None or c<=high):
                strict_high = (strict_high and c==high) or j<i
                high = c
    check(high is not None and low<high)
    return low,high,strict_low,strict_high


def verify(api,original,trial):
    test = probe(api)
    baseline = recorded("calendar_graph2025.json")
    bar = recorded("calendar_barrier.json")
    routes = {k:ANCHOR for k in (0,1,2,4,8,16,20,32)}
    report = []
    past = []
    digits = []
    for year in range(2020,2026):
        r = recorded(f"calendar_release{year}.json")
        n = sum(x["hours"] for x in r["sites"].values())
        required = {c for old in routes.values() for c in mutate(old)} if year<2025 else set(routes.values())
        facts,_,sha = panel(year,required,original,trial)
        info = {}
        for k,code in routes.items():
            v = summary(facts[code])
            info[k] = [*v[:2],None]
            if year==2025:
                continue
            menu = mutate(code)
            rows = [summary(facts[t])[:2] for t in menu]
            choice = api.select(rows,n,k*256)
            routes[k] = menu[choice]
            info[k][2] = choice
            if k==4:
                past.append(rows)
                digits.append(choice)
        report.append(dict(year=year,n=n,fingerprint=sha,record=info))
    for k in routes:
        code = "".join(str(t["record"][k][2]) for t in report[:-1])
        pair = [sum(t["record"][k][i] for t in report[1:]) for i in (0,1)]
        check([code,*pair]==bar["grid"][str(k)][:3])
    check(digits==baseline["best"]["fixed_controls"][2])
    low,high,sl,sh = interval(past,digits)
    left = max(0,-(-low*256//1)+int(sl and (low*256).denominator==1))
    right = min(65535,high*256//1-int(sh and (high*256).denominator==1))
    check(left<=W<=right)
    for g in sorted({x for x in (0,left-1,left,W,right,right+1,65535) if 0<=x<=65535}):
        same = all(api.select(row,t["n"],g)==i for row,i,t in zip(past,digits,report[:-1],strict=True))
        check(same==(left<=g<=right))
    return dict(probe=test,ledger=report,weight=4,steps=digits,lookup=digest(wire(past)),
                limits=[str(low),str(high)],open_boundaries=[sl,sh],fixed_point=[left,right],
                calls=api.calls,development=True)


if __name__=="__main__":
    with closing(Ranking(Path(sys.argv[1]))) as api,threadpool_limits(limits=1):
        print(json.dumps(verify(api,*map(Path,sys.argv[2:])),sort_keys=True,indent=2))
