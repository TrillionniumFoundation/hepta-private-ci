"""Predeclared coupled temporal learner. Lock A/B choices before scoring C."""
from collections import Counter
from fractions import Fraction as F
import json
from pathlib import Path
import sys

import numpy as np

from coupled_inputs import NAMES, BASE, source
from coupled_int import DELAYS, Q, Step, feedback, heads, jacobian, residual, signal, update
from evaluate import require
from replay import HERE,digest,read,same
from swap import encode
from paid import write

ARMS=("full","local","broadcast","swapped","grid")
STEPS=(128,96,64,48,32,24,16)
GRID=((128,128),(512,512),(896,896),(128,896),(896,128),(384,768),(768,384))


def score(seq,x,w,lo):
    losses = []
    for j,d in enumerate(DELAYS):
        require(len(seq)-lo>d,"too short")
        losses.append(F(sum(residual(seq,x,w,j,t)**2 for t in range(lo,len(seq)-d)),
                        4*Q*Q*(len(seq)-d-lo)))
    return sum(losses)


def direct(seq,weights,lo):
    def lag(t):
        return [1.,*[seq[max(0,t-i)]/Q for i in range(4)]]
    models=[]
    losses=[]
    for j,d in enumerate(DELAYS):
        x = np.array([lag(t) for t in range(lo,len(seq)-d)])
        y = np.array([(seq[t+d]-seq[t])/Q for t in range(lo,len(seq)-d)])
        v = np.linalg.solve(x.T@x+np.diag([0]+[1/64]*4),x.T@y) if weights is None else np.array(weights[j])
        models.append(v.tolist())
        losses.append(float(np.mean((x@v-y)**2))/4)
    return models,sum(losses)


def select(seq,a,api):
    # seq ends before C, and proposal generation receives only train.
    train=seq[:a]
    xcache,wcache,ecache,bcache={},{},{},{}
    def train_model(m):
        if m not in xcache:
            xcache[m]=signal(train,m,api)
            wcache[m]=heads(train,xcache[m])
        return xcache[m],wcache[m]
    def loss(m):
        _,w=train_model(m)
        if m not in bcache:
            bcache[m]=score(seq,signal(seq,m,api),w,a)
        return bcache[m]
    def propose(m,arm,radius):
        x,w=train_model(m)
        k=(m,arm=="local")
        if k not in ecache:
            ecache[k]=jacobian(train,m,x,api,k[1])
        g=feedback(train,x,ecache[k],w,arm)
        return tuple(update(m,g,radius))
    ridge,_=direct(train,None,0)
    hold=score(seq,[(0,0)]*len(seq),[0,0],a)
    _,b=direct(seq,ridge,a)
    result=dict(ridge=ridge if b<float(hold) else None,parents=[])
    for parent in BASE:
        models={"initial":[parent,train_model(parent)[1]]}
        for arm in ARMS:
            path=[parent]
            if arm=="grid":
                path.extend((l,0,0,r) for l,r in GRID)
            else:
                for radius in STEPS:
                    path.append(propose(path[-1],arm,radius))
            index=min(range(8),key=lambda i:loss(path[i]))
            pick=path[index]
            kept=loss(pick)<hold
            models[arm]=dict(choice=index if kept else -1,matrix=pick,
                    head=train_model(pick)[1] if kept else [0,0],path=path)
        result["parents"].append(models)
    return result


def versions():
    return {k:digest(HERE/k) for k in ("coupled.py","coupled_int.py","coupled_inputs.py","coupled_inputs.json",
                                     "COUPLED_PLAN.md","coupled_q24.hepta","eligibility_sources.py","swap.py")}


def fit(root,library,dest):
    api=Step(library)
    boundary=api.validate()
    same(digest(HERE/"COUPLED_PLAN.md"),read("coupled_inputs.json")["plan"],"original plan")
    policies={}
    for name in NAMES:
        seq,meta=source(root,name)
        policies[name]=select(seq[:meta["b"]],meta["a"],api)
    write(dest,encode(policies))
    items = [p for row in policies.values() for p in row["parents"]]
    return dict(lock=digest(dest),scripts=versions(),elf=digest(library),native=api.calls,abi=boundary,
                parents=len(items),b_decisions={k:dict(Counter(t[k]["choice"] for t in items)) for k in ARMS},
                ridge_kept=sum(row["ridge"] is not None for row in policies.values()))


def compare(members):
    names=("hold","ridge","initial",*ARMS)
    rows={k:[m[k] for m in members] for k in names}
    out={}
    for k,values in rows.items():
        diffs=[u-v for u,v in zip(rows["full"],values,strict=True)]
        wins=sum(t<0 for t in diffs)
        out[k]=dict(loss=float(sum(values)/len(values)),full_delta=float(sum(diffs)/len(values)),
                    wins=wins,ties=sum(t==0 for t in diffs),worst=float(max(diffs)),
                    pass_rule=bool(sum(diffs)<0 and wins>=7 and max(diffs)<=F(1,100)))
    return out


def test(root,library,dest,lock):
    frozen=json.loads(lock.read_bytes())
    same(frozen["lock"],digest(dest),"frozen choices")
    same(frozen["scripts"],versions(),"protocol")
    same(frozen["elf"],digest(library),"binary")
    api=Step(library)
    models=json.loads(dest.read_bytes())
    out={}
    by_parent=[[],[]]
    targets=[0,0]
    for name in NAMES:
        seq,meta=source(root,name)
        b=meta["b"]
        targets=[n+len(seq)-b-d for d,n in zip(DELAYS,targets,strict=True)]
        hold=score(seq,[(0,0)]*len(seq),[0,0],b)
        ridge=models[name]["ridge"]
        control=hold if ridge is None else F(direct(seq,ridge,b)[1])
        out[name]=[]
        for i,item in enumerate(models[name]["parents"]):
            m,w=item["initial"]
            values=dict(hold=hold,ridge=control,initial=score(seq,signal(seq,m,api),w,b))
            for arm in ARMS:
                rule=item[arm]
                x=signal(seq,rule["matrix"],api)
                values[arm]=score(seq,x,rule["head"],b)
            by_parent[i].append(values)
            out[name].append({k:float(v) for k,v in values.items()})
    summary=[compare(group) for group in by_parent]
    return dict(rows=out,starts=summary,primary=summary[0]["grid"],lock=digest(lock),native=api.calls,
                delayed_targets=targets)


if __name__=="__main__":
    record={"fit":fit,"test":test}[sys.argv[1]](*map(Path,sys.argv[2:]))
    print(json.dumps(record,indent=2,sort_keys=True))
