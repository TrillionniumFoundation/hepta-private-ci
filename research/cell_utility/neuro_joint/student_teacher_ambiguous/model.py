"""Stationary payoffs, charged verification and conditional stress for all action sets."""
from fractions import Fraction as Q
import json

from . import gates as a
from ..student_teacher_margin import solve as margin

b,f,check,G,t,HERE=a.b,a.f,a.check,a.G,a.t,a.HERE
M,N=b.M,b.N
H,O,I,Z=f.KINDS
ZERO=a.ZERO


def setup(raw,base,packet):
    current=json.loads((margin.prior.HERE/"selection.json").read_bytes())
    audit=json.loads((margin.prior.HERE/"audit.json").read_bytes())
    check(current["proof"] and current["files"]==margin.prior.identity())
    check(audit["selection"]==t.metadata((margin.prior.HERE/"selection.json").read_bytes())["digest"])
    scenario,policy,laws,traces,thresholds=f.begin(raw,base,packet)
    old=[a.legacy(u) for u in current["best"]["rule"]]
    return dict(scenario=scenario,policy=policy,laws=laws,traces=traces,thresholds=thresholds,
                previous=old,reference=current["best"])


def products(row,trace,cap):
    tail=f.f.l.survival(f.f.l.backward(row,cap,N-1),b.a.EPS)
    values=[]
    for tick in range(1,M+1):
        first=b.hit(trace,tick)
        pilot=f.measure(trace,tail,tick,0)["initial"]
        active=[f.product(first,f.span(f.f.l.total(tail,N-tick-j))) for j in range(3)]
        values.append(dict(first=first,pilot=pilot,active=active))
    return values


def contribution(record,gate,flow):
    verify=gate.mode>=a.ONCE
    early=f.product(record["active"][int(verify)],flow.early)
    late=f.product(record["active"][2],flow.late)
    initial=record["first"] if verify else ZERO
    repeat=f.product(record["first"],flow.ambiguous)
    return dict(primary=initial,repeat=repeat,early=early,late=late,
                declare=f.product(record["first"],f.add(flow.early,flow.late)))


def reward(record,gate,flow,side,fee):
    # Each nonnegative product is rounded outward separately. Keep exactly the same
    # arithmetic as contribution() while avoiding temporary dicts in long menus.
    def part(x,y):
        return (x[side]*y[side]+(G-1)*side)//G
    second=gate.mode>=a.TWICE
    verify=gate.mode>=a.ONCE
    early=part(record["active"][int(verify)],flow.early)
    late=part(record["active"][2],flow.late) if second else 0
    if not fee:
        return early+late
    initial=record["first"][side] if verify else 0
    repeat=part(record["first"],flow.ambiguous) if second else 0
    return early+late+initial+repeat


def menus(tape,catalog):
    rows=[]
    for j in range(M):
        menu={}
        for gate,(_,stats) in catalog.items():
            if not a.limit(gate,j+1):
                continue
            menu[gate]=[reward(tape[H][j],gate,stats[0],side,False)-
                        reward(tape[I][j],gate,stats[2],1-side,True) for side in (0,1)]
        rows.append(menu)
    return rows


def prepare(model,q,cap):
    records={name:products(model["laws"][name]["row"],trace,cap) for name,trace in model["traces"].items()}
    catalog=a.catalog(model["laws"],model["thresholds"],q)
    return dict(tape=records,actions=menus(records,catalog),fees=[r["pilot"] for r in records[I]],
                catalog=catalog,gates={z:row[0] for z,row in catalog.items()},delta=q,cap=cap)


def account(info,rule):
    records=info["tape"]
    check(1<=len(rule)<=M and all(a.limit(z,j+1) for j,z in enumerate(rule)))
    output={}
    for i,name in enumerate(f.KINDS):
        tags={}
        for j,gate in enumerate(rule):
            data=records[name][j]
            flow=a.replay_rate(gate,info["catalog"],info["delta"])[1][i]
            values=contribution(data,gate,flow)
            for key,measure in values.items():
                tags[key]=f.add(tags.get(key,ZERO),measure)
        tags["active"]=f.add(tags["early"],tags["late"])
        tags["pilot"]=records[name][len(rule)-1]["pilot"]
        tags["sent"]=f.add(f.add(tags["active"],tags["pilot"]),f.add(tags["primary"],tags["repeat"]))
        output[name]=tags
    return output


def risk(fn,model,info,rule):
    q=info["delta"]
    values=[a.replay_rate(gate,info["catalog"],q)[0] for gate in rule]
    result,_=b.a.solve(fn,model["policy"],model["scenario"],model["thresholds"],values,q)
    return result


def score(fn,model,info,rule):
    solved=risk(fn,model,info,rule)
    records=account(info,rule)
    value=f.resource(records)
    if all(gate in info["catalog"] for gate in rule):
        calc=[sum(info["actions"][j][gate][k] for j,gate in enumerate(rule))-
              info["fees"][len(rule)-1][1-k] for k in (0,1)]
        check(value==calc)
    feasible=solved["interval"][1]<=b.LIMIT and records[O]["active"][0]>=60*G
    return dict(rule=rule,adversary=solved,laws=records,resource=value,feasible=feasible)
