"""Independent cutoff proof. Exhaust all assignments in the necessary interval of residual risk."""
from bisect import bisect_left,bisect_right
from hashlib import sha256
from pathlib import Path
import json
import struct
import sys

from ..student_teacher_adaptive import verify as v

R,K,W,S,G,PRICE,M=v.R,v.K,v.W,v.S,v.G,v.PRICE,v.M
check=v.check
UNIT=G*PRICE
BUDGET=G*v.LIM
HERE=Path(__file__).parent


def costs(menus,gates,weights,price,fee):
    threshold=price*BUDGET-fee*UNIT
    rows=[]
    for j,menu in enumerate(menus):
        q={u:(weights[j]*gates[u][0],pair[1]) for u,pair in menu.items()}
        best=max(UNIT*y-price*x for x,y in q.values())
        threshold+=best
        rows.append([(best-UNIT*y+price*x,x,y,u) for u,(x,y) in q.items()])
    return threshold,rows


def halves(table,order,limit):
    def visit(n,risk,score,rest,parts):
        if n==len(order):
            yield risk,score,parts
            return
        row=table[order[n]]
        for cost,p,y,z in row:
            if cost>rest:
                continue
            yield from visit(n+1,risk+p,score+y,rest-cost,parts+(z,))
    return visit(0,0,0,limit,())


def alternatives(rows,price,margin,goal):
    check(price>0 and margin>=0)
    data=[[rec for rec in row if rec[0]<=margin] for row in rows]
    check(all(data))
    order=sorted(range(len(data)),key=lambda j:len(data),reverse=True)
    first,second=order[::2],order[1::2]
    right=sorted(halves(data,second,margin))
    values=[x[0] for x in right]
    left_count=0
    partial=0
    rules={}
    for x,y,start in halves(data,first,margin):
        left_count+=1
        # Every surviving policy has total risk >= alpha - (U-B)/price.
        lo=bisect_left(values,BUDGET-margin//price-x)
        hi=bisect_right(values,BUDGET-x)
        partial+=hi-lo
        for i in range(lo,hi):
            w,z,end=right[i]
            if y+z>=goal:
                chain=tuple(val for _,val in sorted(zip(first+second,start+end,strict=True)))
                check(chain not in rules)
                rules[chain]=(x+w,y+z)
    return rules,dict(left=left_count,right=len(right),pairs=partial,candidates=len(rules),
                      sizes=list(map(len,data)))


def certificate(source,outcome,table,possible,rows,totals):
    support={j:v.r.gate(totals,j) for j in possible}
    support[v.NO]=[[0,0]]*4
    support[v.NOW]=[[G,G]]*4
    rates={h:v.r.adverse(p,v.r.MAIN) if h!=v.NO else [0,0] for h,p in support.items()}
    menu,fees=v.menus(table,rows,support)
    cuts={key:v.check_cut(table,rows[2:],possible,key,rec) for key,rec in source["cuts"].items()}
    bounds=v.audit_upper(menu,fees,cuts,source["details"],rates)
    result=outcome["best"]
    rule=tuple(result["rule"])
    m=len(rule)
    target=outcome["target"]
    check(1<=m<=16 and all(h<target for j,h in enumerate(bounds,1) if j!=m))
    prices=source["details"][str(m)]["certificate"]["weights"]
    (key,price),=prices.items()
    check(price>0)
    high,options=costs(menu[:m],rates,cuts[key],price,fees[m-1][0])
    check(-((-high)//UNIT)==bounds[m-1])
    # The second gate was used to make the certificate smaller. Its dual prices
    # can be arbitrary nonnegative integers. Do not reuse the fitter's search logic.
    exposed=[x[-1] for x in options[1] if x[0]<=high-target*UNIT]
    local_prices={z["gate"]:z["price"] for z in outcome["search"]}
    competitors={}
    stats={}
    for gate in exposed:
        p=local_prices[gate]
        check(type(p) is int and p>=0)
        fixed=list(menu[:m])
        fixed[1]={gate:fixed[1][gate]}
        top,rows_kept=costs(fixed,rates,cuts[key],p,fees[m-1][0])
        if top<target*UNIT:
            stats[gate]=dict(local_upper=-((-top)//UNIT))
            continue
        subset,summary=alternatives(rows_kept,p,top-target*UNIT,target+fees[m-1][0])
        check(not set(subset).intersection(competitors))
        competitors.update(subset)
        stats[gate]=dict(local_upper=-((-top)//UNIT),**summary)
    check(rule in competitors)
    def value(record):
        return [sum(menu[j][u][z] for j,u in enumerate(record))-fees[m-1][1-z] for z in range(2)]
    check(value(rule)==result["resource"] and value(rule)[0]>=target)
    check(sum(menu[j][u][2] for j,u in enumerate(rule))>=60*G)
    print("branches",len(stats),"admissible",len(competitors),file=sys.stderr,flush=True)
    cols=[v.v.columns(row,W,False) for row in rows[2:]]
    lost=S-min(map(sum,rows[2:]))
    def risk(path):
        return v.conditional(table,cols,possible,lost,[rates[u] for u in path],v.r.MAIN)[0]
    selected=risk(rule)
    check(selected[1]<=v.LIM and selected==result["adversary"]["interval"])
    rejected=[]
    for alternative,(cut,score) in competitors.items():
        if alternative==rule:
            continue
        gap=sum(menu[i][u][0]-menu[i][w][1]
                for i,(u,w) in enumerate(zip(rule,alternative,strict=True)) if u!=w)
        if gap>0:
            rejected.append(dict(rule=alternative,paired_lower=gap))
            continue
        infeasible=risk(alternative)
        check(infeasible[0]>v.LIM)
        rejected.append(dict(rule=alternative,risk=infeasible))
    lifetime=json.loads((v.r.HERE/"audit.json").read_bytes())["durations"][str(v.r.MAIN)]
    check(lifetime[1]<=8*G and lifetime==outcome["sensitivity"][str(v.r.MAIN)]["duration"])
    repeated={name:v.repeated(table,possible,row,rule)
              for name,row in zip(("independent","sizes"),totals[2:],strict=True)}
    return dict(rule=rule,resource=value(rule),target=target,price=price,upper=bounds,enumeration=stats,
                rejected=rejected,risk=selected,lifetime=lifetime,grid=G,repeated=repeated)


def run(raw,packet):
    current=json.loads((HERE/"selection.json").read_bytes())
    check(current["proof"] and current["grid"]==G)
    check(all(sha256((HERE/key).read_bytes()).hexdigest()==h for key,h in current["files"].items()))
    source=json.loads((v.HERE/"selection.json").read_bytes())
    check(all(sha256((v.HERE/key).read_bytes()).hexdigest()==h for key,h in source["files"].items()))
    control=json.loads((v.HERE/"../student_teacher_duo/selection.json").read_bytes())
    check(sha256(packet).hexdigest()==control["packet"]["digest"])
    moves=list(struct.unpack_from("<"+"h"*v.v.KEYS,packet))
    policy=packet[2*v.v.KEYS:]
    check(max(moves)==R and min(moves)>=-R and policy[K]==1)
    totals=v.r.masses(raw,moves)
    rows=[[x*S//v.v.DEN for x in count] for count in totals]
    check(rows[2:]==v.v.read_laws(raw,moves))
    result=certificate(source,current,policy,set(moves),rows,totals)
    return dict(selection=sha256((HERE/"selection.json").read_bytes()).hexdigest(),**result)


if __name__=="__main__":
    print(json.dumps(run(*(Path(v).read_bytes() for v in sys.argv[1:3])),sort_keys=True,indent=2))
