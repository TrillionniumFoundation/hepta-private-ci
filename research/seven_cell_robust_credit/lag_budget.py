"""Post-hoc exact price thresholds and piecewise-constant continuous relaxations."""
from fractions import Fraction as F
import json
from pathlib import Path
import sys

from event_data import fixed,Q
from lag_audit import research
from replay import HERE,digest,read,same

K=(1,2,3,4,6,8,"T")


def intervals(row):
    d,e,D,r,_=row
    n=len(d)//2
    a=b=c=margin=0
    prefix=[(a,b,c)]
    for i in range(len(d)):
        x=(e[i]-d[i])*D
        a+=x*x
        b-=x*r[i]
        c+=r[i]*r[i]
        margin+=D*max(abs(r[i]),abs(r[i]+x))
        if i%2:
            prefix.append((a,b,c))
    def segment(l,h):
        a,b,c=(x-y for x,y in zip(prefix[h],prefix[l],strict=True))
        if b<=0 or not a:
            return F(c),0
        if b>=a:
            return F(c-2*b+a),4096
        return F(a*c-b*b,a),fixed(4096*b,a)
    def actual(segments):
        start=value=0
        for end,u in segments:
            if not 0<=u<=4096 or not start<end<=n:
                raise ValueError("segment")
            for i in range(2*start,2*end):
                p=fixed((4096-u)*d[i]+u*e[i],4096)
                value+=(r[i]+D*(p-d[i]))**2
            start=end
        same(start,n,"full interval")
        return value
    # F(k,h) from every final segment [l,h). Empty prefix is permitted
    # for every positive k, i.e. at most k nonempty segments.
    table=[[None]*(n+1) for _ in range(9)]
    for line in table:
        line[0]=(F(),[])
    independent=[]
    free=0
    for h in range(1,n+1):
        costs=[segment(l,h) for l in range(h)]
        val,idx=costs[-1]
        free+=val
        independent.append((h,idx))
        for k in range(1,9):
            previous=table[k-1]
            value,l=min((previous[l][0]+cost[0],l) for l,cost in enumerate(costs)
                        if previous[l] is not None)
            table[k][h]=(value,previous[l][1]+[(h,costs[l][1])])
    last=None
    for k in K:
        best,steps=(free,independent) if k=="T" else table[k][n]
        feasible=actual(steps)
        if last is not None:
            if best>last[0]:
                raise ValueError("monotonicity")
            if feasible>=last[1]:
                feasible,steps=last[1:]
        last=(best,feasible,steps)
        low=max(F(),best-margin)
        if low>feasible:
            raise ValueError("bounds")
        yield str(k),low,feasible,steps


def run(*paths):
    _,records,_,old=research(*paths)
    grid=read("lag_grid_cpu.json")
    outcomes={}
    for (key,src),row in zip(old["sources"].items(),records,strict=True):
        cost=src["scores"]
        n=src["rows"]
        fee=F(cost["adaptive"]["calls"],200*n)
        scale=F(grid["sources"][key]["scale"])
        ref=cost["endpoint"]
        goal=F(ref["bill"])
        strong=min(F(cost[k]["bill"]) for k in ("direct","event"))
        option=grid["sources"][key]["original"]
        opt=F(option["paid"])
        gain=F(ref["loss"])-F(option["free"])
        price=gain*n/(cost["adaptive"]["calls"]-ref["calls"])
        same(price>F(1,200),opt<goal,"threshold")
        results={}
        norm=1/(4*scale*n*(row[2]*Q)**2)
        for k,lo,hi,steps in intervals(row):
            lower,upper=lo*norm+fee,hi*norm+fee
            if k=="1":
                if not lower<=opt<=upper:
                    raise ValueError("finite grid vs interval")
                lower=upper=opt
                steps=[(n,option["grid"])]
            if k!="1" and upper>opt:
                upper=opt
                steps=[(n,option["grid"])]
            def identify(x):
                return "yes" if upper<x else "no" if lower>=x else "open"
            results[k]=dict(endpoint=identify(goal),strong=identify(strong),steps=steps,
                            low=float(lower-goal),high=float(upper-goal))
        outcomes[key]=dict(critical=str(price),intervals=results,endpoint_switch=strong<goal)
    limits=sorted((F(v["critical"]) for v in outcomes.values()),reverse=True)
    def counts(label):
        return {str(k):{c:sum(s["intervals"][str(k)][label]==c for s in outcomes.values())
                        for c in ("yes","no","open")} for k in K}
    return dict(needed_below=str(limits[15]),factor=float(F(1,200)/limits[15]),
                endpoint=counts("endpoint"),strong=counts("strong"),sources=outcomes,
                pins={p:digest(HERE/p) for p in ("lag_budget.py","LAG_BUDGET_PLAN.md","lag_grid_cpu.json",
                    "lag_score.json","lag_audit.py")})


if __name__=="__main__":
    print(json.dumps(run(*(Path(p).resolve() for p in sys.argv[1:])),sort_keys=True,separators=(",",":")))
