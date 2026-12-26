"""Exact menu capacities for same-route reuse across two years. No C-based selection."""
from collections import Counter,defaultdict
from itertools import product
import json
import sys

from share_core import HERE,W,digest,encode,require

BASE="latest"
PRIMARY=("latest","level","motion")
CAPPED=PRIMARY+("boost","extra","coarse")
FULL=CAPPED+("direct",)
CITIES=("Chengdu","Guangzhou","Shanghai","Shenyang")
STAGES=("b","c")


def options(names):
    yield from ((method,12,method) for method in names)
    for a,b in product(names,repeat=2):
        if a!=b:
            yield from ((a,m,b) for m in range(1,12))


def table(data,city,names):
    totals={}
    for stage in STAGES:
        ref=data[stage][BASE][city]
        n=sum(v[2] for v in ref)
        for name in names:
            series=data[stage][name][city]
            require(all(a[2:]==b[2:] for a,b in zip(ref,series,strict=True)),"task coverage")
            prefix=[(0,0)]
            for a,b in zip(series,ref,strict=True):
                x,y=prefix[-1]
                prefix.append((x+a[0]-b[0],y+a[1]-b[1]))
            totals[stage,name]=prefix,n
    def price(arm,m,after,stage):
        x,n=totals[stage,arm]
        y,_=totals[stage,after]
        r,s=(x[m][j]+y[12][j]-y[m][j] for j in range(2))
        return (r,s,int(r<0 and s<0),int(r<=3 and 500*s<=n*W*W))
    result={}
    for a,m,b in options(names):
        result[a,m,b]=tuple(price(a,m,b,z) for z in STAGES)
    require(len(result)==len(names)+11*len(names)*(len(names)-1),"rule count")
    return result


def evaluate(cases):
    def combine(arms):
        dr,ds,w,v=map(sum,zip(*arms,strict=True))
        return dict(reads=dr,squared=ds,strict=w,floors=v==4,passes=w>=3 and v==4 and dr<0 and ds<0)
    return {stage:combine(arms) for stage,arms in zip(STAGES,zip(*cases,strict=True),strict=True)}


def detail(choices,mat):
    items=[t[k] for t,k in zip(mat,choices,strict=True)]
    return dict(routes=dict(zip(CITIES,choices,strict=True)),sum_switches=sum(a!=b for a,m,b in choices),
                per_city=items,years=evaluate(items))


def strict_bound(mat):
    # Ignore total signs temporarily. Minimize switches over the four strictness patterns per city.
    groups=[]
    for t in mat:
        bins=defaultdict(list)
        for k,(b,c) in t.items():
            if b[3] and c[3]:
                bins[b[2],c[2]].append(k)
        groups.append({k:sorted(v,key=lambda r:(r[0]!=r[2],t[r][0][:2],t[r][1][:2],r))
                       for k,v in bins.items()})
    conditions=[]
    for pattern in product(*groups):
        if min(map(sum,zip(*pattern,strict=True)))<3:
            continue
        valid=[g[p] for g,p in zip(groups,pattern,strict=True)]
        first=[q[0] for q in valid]
        conditions.append((sum(a!=b for a,m,b in first),first,valid))
    if not conditions:
        return dict(relaxed=None,feasible=False)
    lower=min(v[0] for v in conditions)
    for cost,first,_ in conditions:
        if cost==lower:
            result=detail(first,mat)
            if all(r["passes"] for r in result["years"].values()):
                return dict(relaxed=lower,feasible=True,minimum=cost,witness=result)
    # Retain the full integer constraints when a minimum pattern needs another witness.
    for limit in range(lower,5):
        for cost,first,valid in conditions:
            if cost>limit:
                continue
            def search(i,spent,plan):
                if i==4:
                    if spent==limit:
                        result=detail(plan,mat)
                        if all(r["passes"] for r in result["years"].values()):
                            return result
                    return None
                tail=sum(a!=b for a,m,b in first[i+1:])
                for k in valid[i]:
                    total=spent+int(k[0]!=k[2])
                    if total+tail>limit:
                        break
                    found=search(i+1,total,plan+[k])
                    if found:
                        return found
            hit=search(0,0,[])
            if hit:
                return dict(relaxed=lower,feasible=True,minimum=limit,witness=hit)
    return dict(relaxed=lower,feasible=False)


def assess(data,names):
    mat=[table(data,k,names) for k in CITIES]
    static=[(name,12,name) for name in names]
    def static_count():
        wins=Counter()
        for plan in product(static,repeat=4):
            scores=evaluate([t[k] for t,k in zip(mat,plan,strict=True)])
            wins["b"]+=int(scores["b"]["passes"])
            wins["c"]+=int(scores["c"]["passes"])
            wins["both"]+=int(all(s["passes"] for s in scores.values()))
        return dict(wins,total=len(names)**4)
    def plan(allowed):
        # B-only diagnostic. Break ties by Q48, switches, and lexicographic identity.
        picked=[min(allowed,key=lambda k:(t[k][0][:2],k[0]!=k[2],k)) for t in mat]
        return detail(picked,mat)
    lower={stage:[min(t[k][j][0] for k in static) for t in mat] for j,stage in enumerate(STAGES)}
    return dict(methods=names,static_min_delta=lower,static=static_count(),rules_per_city=len(mat[0]),
                b_static=plan(static),b_calendar=plan(list(mat[0])),joint_calendar=strict_bound(mat))


def check_small(data,names):
    full=[table(data,k,names) for k in CITIES]
    pools=[(k,12,k) for k in names]+[(names[0],6,names[-1]),(names[-1],6,names[0])]
    reduced=[{k:t[k] for k in pools} for t in full]
    candidate=strict_bound(reduced)
    costs=[]
    for keys in product(pools,repeat=4):
        x=detail(keys,reduced)
        if all(v["passes"] for v in x["years"].values()):
            costs.append(x["sum_switches"])
    require(candidate.get("minimum")==min(costs,default=None),"small exhaustive check")
    return len(pools)**4


def study(file):
    data=json.loads(file.read_bytes())
    return dict(source=digest(file),small_checks=sum(check_small(data,n) for n in (PRIMARY,CAPPED,FULL)),
                groups={k:assess(data,n) for k,n in (("primary",PRIMARY),("capped",CAPPED),("all",FULL))})


if __name__=="__main__":
    sys.stdout.buffer.write(encode(study(HERE/"receipt_months.json")))
