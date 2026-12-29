"""Exact paired metrics on supplied (eight-bit prefix, next-success) observations. No data fetching."""
from fractions import Fraction as F
from math import comb

Q=2**24

REF=("parent","guard","four","jeffreys","sma4","laplace","ewma","constant90")
ARMS=("four_half","jeffreys_half")
SCALES=("0.1B","0.5B","1B")
CELLS=((5,"fp32"),(5,"q24"),(1,"fp32"),(1,"q24"))


def need(x,tag):
    if not x:
        raise ValueError(tag)


def split(p,c):
    a,b=p.as_integer_ratio()
    return 2*a < b if c==1 else 6*a<=5*b


def sign(w,l):
    n=w+l
    return F(sum(comb(n,k) for k in range(w,n+1)),1<<n)


def holm(p):
    level=F(0)
    adjusted={}
    for i,k in enumerate(sorted(p,key=p.get)):
        level=max(level,min(F(1),(len(p)-i)*p[k]))
        adjusted[k]=level
    return adjusted


def avg(xs):
    return sum(xs,F())/len(xs)


def contrast(base,changed):
    delta=[x-y for x,y in zip(base,changed,strict=True)]
    m=len(delta)
    wins=sum(d>0 for d in delta)
    losses=sum(d<0 for d in delta)
    lower=(sum(delta)-max(delta))/(m-1) if m>1 else None
    upper=(sum(delta)-min(delta))/(m-1) if m>1 else None
    robust=lower is not None and lower>0
    test=sign(wins,losses)
    item=dict(delta=float(avg(delta)),delta_exact=str(avg(delta)),wins=wins,losses=losses,ties=m-wins-losses,
            loo=[float(lower),float(upper)] if m>1 else None,loo_positive=robust,p=float(test),p_exact=str(test))
    return item,avg(delta),robust,test


def coverage(data):
    m=len(data)
    n=sum(map(len,data.values()))
    good=sum(y for rows in data.values() for _,y in rows)
    bad=n-good
    fails=sum(any(y==0 for _,y in rows) for rows in data.values())
    return dict(enrolled=48,observed=m,targets=n,failures=bad,successes=good,
                repos_with_failures=fails,sufficient=m>=24 and n>=240 and min(good,bad)>=20 and fails>=6)


def one_cell(data,cols,original,cost):
    means={}
    bills={}
    rows={}
    for k in [*cols,"always","never"]:
        count={"tp":0,"tn":0,"fp":0,"fn":0,"alarm_flips":0,"new_misses":0,"rescued":0,
               "cross_new_misses":0,"projections":0 if k in ARMS else None}
        brier=[]
        charges=[]
        totals=F()
        n=0
        se=0
        for r,series in data.items():
            sq=F()
            bill=0
            for i,y in series:
                if k in cols:
                    v=cols[k][i]
                    sq+=(F(v)-y)**2
                    alert=split(v,cost)
                else:
                    alert=k=="always"
                before=split(cols["parent"][i],cost)
                base32=split(original[i],cost)
                count["alarm_flips"]+=int(before!=alert)
                count["new_misses"]+=int(before and not alert and y==0)
                count["rescued"]+=int(not before and alert and y==0)
                count["cross_new_misses"]+=int(base32 and not alert and y==0)
                if k in ARMS:
                    count["projections"]+=int(cols["raw_"+k][i]!=v)
                    need(before==alert,"alarm changed")
                outcome=("fp" if alert else "tn") if y else ("tp" if alert else "fn")
                count[outcome]+=1
                bill+=(1 if y and alert else cost if not y and not alert else 0)
                n+=1
            brier.append(sq/len(series))
            charges.append(F(bill,len(series)))
            totals+=sq
            se+=bill
        count.update(brier=float(avg(brier)) if k in cols else None,brier_micro=float(totals/n) if k in cols else None,
                     fee=float(avg(charges)),fee_micro=se/n)
        for dest,num,other in [("fnr","fn","tp"),("fpr","fp","tn")]:
            d=count[num]+count[other]
            count[dest]=count[num]/d if d else None
        need(sum(count[x] for x in ("tp","tn","fp","fn"))==n,"confusion")
        if k in cols:
            means[k]=brier
        bills[k]=avg(charges)
        rows[k]=count
    return means,bills,rows


def report(data,grid):
    for stream in data.values():
        need(1<=len(stream)<=24 and all(type(i) is int and 0<=i<256 and type(y) is int
                   and y in (0,1) for i,y in stream),"paired stream")
    need(len(data)<=48,"enrollment")
    cover=coverage(data)
    result=dict(coverage=cover,authority="DENY_ALL",summaries={},cells={})
    if not data:
        result["summaries"]={size+"_"+arm:dict(transfer="insufficient",historical=None,margin=None)
                             for size in SCALES for arm in ARMS}
        return result
    tests={}
    for size in SCALES:
        flags={k:dict(historical=True,margin=True,guard=True,cross_safe=True,
                      every_brier=True,every_loo=True,both_costs=True,static_costs=True) for k in ARMS}
        for cost,kind in CELLS:
            cols=grid[size,cost,kind]
            basis=grid[size,cost,"fp32"]["parent"]
            means,bills,summary=one_cell(data,cols,basis,cost)
            contrasts={a:{} for a in ARMS}
            for a in ARMS:
                key=size+"_"+a
                flags[a]["cross_safe"] &= not summary[a]["cross_new_misses"]
                flags[a]["both_costs"] &= bills[a]<=min(bills[k] for k in REF)
                flags[a]["static_costs"] &= bills[a]<=min(bills["never"],bills["always"])
                for b in REF:
                    row,diff,robust,p=contrast(means[b],means[a])
                    row["fee_delta"]=float(bills[b]-bills[a])
                    row["fee_no_worse"]=bills[b]>=bills[a]
                    contrasts[a][b]=row
                    tests[key]=max(p,tests.get(key,F()))
                    flags[a]["every_brier"] &= diff>0
                    flags[a]["every_loo"] &= robust
                    if b=="parent":
                        flags[a]["historical"] &= diff>0 and not summary[a]["new_misses"] and summary[a]["fn"]<=summary[b]["fn"]
                        flags[a]["margin"] &= diff>F(1,100)
                    if b=="guard":
                        flags[a]["guard"] &= diff>0
            result["cells"][f"{size}_{cost}_{kind}"]=dict(metrics=summary,comparisons=contrasts)
        for a in ARMS:
            flags[a]["margin"] &= flags[a]["historical"]
            result["summaries"][size+"_"+a]=flags[a]
    adjusted=holm(tests)
    for k,v in result["summaries"].items():
        qualified=all(v[f] for f in ("historical","cross_safe","every_brier","every_loo","both_costs"))
        v.update(intersection_p=float(tests[k]),holm_p=float(adjusted[k]),holm_exact=str(adjusted[k]),
                 holm_pass=adjusted[k]<=F(1,20),coverage_pass=cover["sufficient"])
        v["transfer"]="insufficient" if not cover["sufficient"] else (
            "pass" if qualified and adjusted[k]<=F(1,20) else "fail")
        v["formal_history"]=("pass" if v["historical"] else "fail") if cover["sufficient"] else "insufficient"
        v["formal_margin"]=("pass" if v["margin"] else "fail") if cover["sufficient"] else "insufficient"
    return result
