"""Outward intervals for the stationary objective and all admissible actions."""
from fractions import Fraction as Q
from pathlib import Path
import json

from . import risk as a

f,t,check,HERE=a.f,a.t,a.check,a.HERE
M,N,G,S,K=a.M,a.N,a.G,a.S,a.K
NOW,NO=-2*K-1,2*K+1
Q0=f.a.MAIN
ZERO=[0,0]
FULL=[G,G]
H,O,I,Z=f.KINDS
CAP=550
LIMIT=G//20


def difference(x,y):
    return [x[0]-y[1],x[1]-y[0]]


def hit(trace,tick):
    success,_,lost=trace
    eps=M*a.EPS
    check(1<=tick<=M)
    return f.span((max(Q(0),Q(success[tick],S)-eps),min(Q(1),Q(success[tick]+lost,S)+eps)))


def rates(thresholds,level):
    out={h:f.worst(v,level) for h,v in thresholds.items()}
    out.update({NOW:FULL,NO:ZERO})
    return out


def legal(step,h):
    return 1<=step<=M and ((step<M and NOW<h<NO) or h in (NOW,NO))


def observations(thresholds,laws,traces):
    base={}
    for name,dist in laws.items():
        survival=f.f.l.survival(f.f.l.backward(dist["row"],CAP,N-1),a.EPS)
        rows=[]
        for tick in range(1,M+1):
            first=hit(traces[name],tick)
            stay=[f.product(first,f.span(f.f.l.total(survival,N-tick-j))) for j in (0,1)]
            time=f.measure(traces[name],survival,tick,0)["initial"]
            rows.append(dict(first=first,stay=stay,pilot=time))
        base[name]=rows
    success={code:dict(gate) for code,gate in thresholds.items()}
    for code,rate in ((NOW,FULL),(NO,ZERO)):
        success[code]={name:rate for name in base}
    return dict(rows=base,gates=success)


def contribution(data,name,j,h):
    check(legal(j+1,h))
    values=data["rows"][name][j]
    rate=data["gates"][h][name]
    charge=h not in (NO,NOW)
    return dict(declare=f.product(values["first"],rate),verify=values["first"] if charge else ZERO,
                active=f.product(values["stay"][charge],rate))


def objective(data):
    output=[]
    for j in range(M):
        menu={}
        for code in data["gates"]:
            if not legal(j+1,code):
                continue
            gains=contribution(data,H,j,code)
            costs=contribution(data,I,j,code)
            menu[code]=difference(gains["active"],f.add(costs["verify"],costs["active"]))
        output.append(menu)
    return output


def account(data,policy):
    m=len(policy)
    check(1<=m<=M)
    out={}
    for name,rows in data["rows"].items():
        total=dict(active=ZERO,declare=ZERO,verify=ZERO)
        for j,h in enumerate(policy):
            record=contribution(data,name,j,h)
            for key,value in record.items():
                total[key]=f.add(total[key],value)
        total["pilot"]=rows[m-1]["pilot"]
        total["sent"]=f.add(total["pilot"],f.add(total["verify"],total["active"]))
        out[name]=total
    return out


def inputs(raw,base,packet):
    fixed=json.loads((f.HERE/"selection.json").read_bytes())
    check(fixed["files"]==f.identity() and fixed["main"]==Q0 and fixed["grid"]==G)
    old=fixed["results"][str(Q0)]
    check(old["threshold"]==CAP and old["duration"][1]<=8*G)
    scenario,table,laws,traces,thresholds=f.begin(raw,base,packet)
    check(len(thresholds)==fixed["thresholds"] and max(thresholds)==2*K)
    data=observations(thresholds,laws,traces)
    controls={}
    for key in ("direct","check"):
        row=old["methods"][key]["winner"]
        rule=[row["threshold"] if row["extra"] else NOW]*row["timeout"]
        reports=account(data,rule)
        for name,z in reports.items():
            for stat,bounds in z.items():
                expected=row["laws"][name][stat]
                check(expected[0]<=bounds[1] and expected[1]>=bounds[0])
        controls[key]=rule
    basecost=[record["pilot"] for record in data["rows"][I]]
    return dict(scenario=scenario,table=table,thresholds=thresholds,data=data,controls=controls,
                fees=basecost,actions=objective(data),gates=rates(thresholds,Q0),durations=fixed["sensitivity"])


def stress(kernel,model,rule,level):
    gates=rates(model["thresholds"],level)
    branch,_=a.solve(kernel,model["table"],model["scenario"],model["thresholds"],[gates[u] for u in rule],level)
    span=branch["interval"]
    duration=model["durations"][str(level)]["duration"]
    return dict(risk=span,duration=duration,delayed=branch["delayed"],
                pass_both=span[1]<=LIMIT and duration[1]<=8*G,
                violation=span[0]>LIMIT or duration[0]>8*G)


def hull(menu,rates):
    # Drop actions that no nonnegative scalar charge can expose. Used for LP search
    # only. The published upper bound checks the full original lists.
    order=sorted(menu,key=lambda u:(rates[u][0],-menu[u][1],u))
    frontier=[]
    for u in order:
        if frontier and (menu[u][1]<=menu[frontier[-1]][1] or rates[u][0]==rates[frontier[-1]][0]):
            continue
        while len(frontier)>1:
            p,q=frontier[-2:]
            left=(menu[q][1]-menu[p][1])*(rates[u][0]-rates[q][0])
            right=(menu[u][1]-menu[q][1])*(rates[q][0]-rates[p][0])
            if left>right:
                break
            frontier.pop()
        frontier.append(u)
    return frontier
