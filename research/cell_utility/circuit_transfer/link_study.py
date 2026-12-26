"""Run separated training histories. Judge sees sealed answers after the last batch."""
from collections import Counter
from fractions import Fraction as Q
from hashlib import sha256
from itertools import product
import json
from pathlib import Path
import sys

from flex_data import routes
from flight_env import Environment,Judge,split
from grow_trial import dump
from link_state import Cell,MODES,STEP,STEPS,SIZE,exchange
from paid_policy import CABINS,Policy,better,check,rank
from paid_study import FIELDS,HERE,calibrate,fingerprint,query,run,score

PLAN="4aa494b06193554bfdb884bdde18631ebc53aa4bc66d311d60d88140bfdf87ea"
BASE=("always","cut",*MODES[:6])
DAYS=tuple(range(3,14,2))
N=STEP*STEPS
EXTRA=("bytes","pulls","switches","up","down","changed_batches","idle_pulls","estimated",
       "realized","actual_queries","improved","avoided","lost","draws")
TARIFF=65536


def groups(env,folder):
    check(sha256((HERE/"LINK_PLAN.md").read_bytes()).hexdigest()==PLAN,"plan")
    _,exposed=routes(folder)
    train,held=split(env.airports,exposed)
    def cases(pairs):
        items=[(*d,t,c,n) for p in pairs for d,t,c,n in product((p,p[::-1]),DAYS,CABINS,(2,3))]
        check(len(set(items))==72*len(pairs),"requests")
        return sorted(items,key=rank)
    calibration,panels=cases(train),[cases(held[j::4]) for j in range(4)]
    check(all(len(x)==N for x in panels) and len(calibration)==2*N,"folds")
    return calibration,panels


def evidence(cell,rows,judge):
    effects=Counter()
    gains=[0]*STEPS
    changed=set()
    credited=iter(cell.events)
    for j,(q,p,chosen,probe,delivered,observed,answer) in enumerate(rows):
        if p is None:
            continue
        t,delta,bonus=next(credited)
        check(t==j//STEP and delta in (-1,0,1),"batch")
        second=judge.solve(query(q,1))[1] if delta else None
        if delta:
            check(bool(chosen)==(delta>0),"action direction")
            changed.add(t)
            effects["draws"]+=1
            actual=better(p,second)
            r=5*int(actual)-1
            gains[t]+=delta*r
            check(bonus==delta*r*(1 if chosen else 8*int(probe)),"inverse probability")
            key="up" if chosen else "down"
            effects[key]+=1
            # The local policy and the linked rule use the same draw on an
            # otherwise skipped alternative. A probe in either case cancels
            # the immediate difference in deliveries and service charges.
            if rank(q,cell.seed)[0]>=32:
                effects["actual_queries"]+=delta
                effects["improved" if chosen else "lost"]+=int(actual)
                effects["avoided"]+=int(not chosen)
        else:
            check(not bonus,"unaffected")
    check(next(credited,None) is None and len(cell.trace)==STEPS,"event coverage")
    effects.update(dict(pulls=cell.pulls,bytes=cell.pulls*SIZE,switches=cell.swaps,
                        changed_batches=len(changed),idle_pulls=sum(len(s) for t,(s,_) in
                            enumerate(cell.trace) if t not in changed),
                        estimated=sum(x[1] for x in cell.trace),realized=sum(gains)))
    return dict(**{k:effects[k] for k in EXTRA},wire=cell.digest.hexdigest(),
                trace=[(list(group),estimate,true) for (group,estimate),true in
                       zip(cell.trace,gains,strict=True)])


def net(row):
    return Q(row["fifths"],5)-Q(row["bytes"],TARIFF)


def collect(parts):
    for d in parts:
        d["net"]=str(net(d))
    total={k:sum(d[k] for d in parts) for k in (*FIELDS,*EXTRA)}
    total["net"]=str(net(total))
    check(net(total)==sum(net(d) for d in parts),"net")
    return dict(total=total,parts=parts)


def fixed(folder,env,panels,parameters,kind):
    paths=[run(env,qs,Policy(kind,parameters,0)) for qs in panels]
    judge=Judge(folder)
    parts=[]
    for qs,w in zip(panels,paths,strict=True):
        d=score(judge,qs,w,kind)
        d.update({k:0 for k in EXTRA})
        parts.append(d)
    return collect(parts)


def adaptive(folder,env,panels,kind,seed):
    cells=[Cell(i,kind,seed) for i in range(4)]
    paths=[[] for _ in cells]
    cost=0
    for t in range(STEPS):
        cost+=exchange(cells)
        for j,cell in enumerate(cells):
            block=panels[j][STEP*t:STEP*(t+1)]
            path,_=run(env,block,cell)
            paths[j].extend(path)
    frozen=[(tuple(v),fingerprint(v)) for v in paths]
    judge=Judge(folder)
    parts=[]
    for c,qs,w in zip(cells,panels,frozen,strict=True):
        d=score(judge,qs,w,"serve")
        d.update(evidence(c,w[0],judge))
        check(sum(c.seen)==d["feedback"] and sum(c.wins)==d["served_hits"],"observed only")
        parts.append(d)
        c.clear()
    r=collect(parts)
    check(r["total"]["bytes"]==cost,"transmission")
    return r


def evaluate(results):
    def margin(view):
        values={k:net(view(results[k])) for k in BASE}
        best=max(values,key=values.get)
        v=net(view(results["choose"]))
        return dict(rival=best,delta=str(v-values[best]),vs_local=str(v-values["local"]),
                    vs_all=str(v-values["all"]))
    total=margin(lambda z:z["total"])
    parts=[margin(lambda z:z["parts"][j]) for j in range(4)]
    return dict(total=total,parts=parts,passed=all(Q(x["delta"])>0 for x in [total,*parts]))


def main(folder,out):
    out.mkdir()
    def save(name,data):
        raw=dump(data)
        with (out/name).open("xb") as f:
            f.write(raw)
        return sha256(raw).hexdigest()
    env=Environment(folder)
    train,panels=groups(env,folder)
    cal=calibrate(folder,env,train)
    costs=Counter()
    files={}
    gates={}
    for order in ("forward","reverse"):
        cohort=panels if order=="forward" else [q[::-1] for q in panels]
        for seed in range(2):
            tag=order+"_"+str(seed)
            outcome={}
            for kind in ("always","cut",*MODES):
                r=(adaptive(folder,env,cohort,kind,seed) if kind in MODES else
                   fixed(folder,env,cohort,cal["parameters"],kind))
                outcome[kind]=r
                row=r["total"]
                costs.update({k:row[k] for k in ("n","calls","reference","bytes","pulls","draws")})
                print(tag,kind,row["ok"],row["calls"],row["net"],flush=True)
            gates[tag]=evaluate(outcome)
            for suffix,names in (("regular",("always","cut",*MODES[:4])),("other",MODES[4:])):
                name="link_"+tag+"_"+suffix+".json"
                files[name]=save(name,{k:outcome[k] for k in names})
    env.unchanged()
    check(env.calls==[0,cal["source"]["calls"]+costs["calls"]],"environment")
    pins={s:sha256((HERE/s).read_bytes()).hexdigest() for s in (
        "link_study.py","link_state.py","flight_env.py","paid_policy.py","paid_study.py","flex_data.py")}
    save("link_result.json",dict(code=pins,plan=PLAN,calibration=cal,cohort=fingerprint(panels),
                                gates=gates,files=files,costs=dict(costs),simulator_calls=env.calls[1]))


if __name__=="__main__":
    main(*map(Path,sys.argv[1:]))
