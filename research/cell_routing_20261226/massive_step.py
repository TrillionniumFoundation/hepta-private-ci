"""Keep approved intermediate actions, with distinct sponsors for each stage."""
from dataclasses import dataclass
from hashlib import sha256
import numpy as np
import sys

from massive_cell import (KEYS,N,SOURCES,demonstrations,features,linear,respond)
from massive_data import FRONT,dataset
from massive_panel import body,digest,require
from massive_prior import direct,external,fitted,matrix,panels,measure
from massive_graph import e5
from massive_score import buckets,metrics


@dataclass(frozen=True)
class Log:
    prefixes:np.ndarray
    actions:np.ndarray
    route:np.ndarray
    target:np.ndarray
    proposed:np.ndarray


def receipt(offer,correct,owner):
    # An external menu checker emits only two independent flags, not a target label.
    return bool(owner[offer]==owner[correct]),bool(offer==correct)


def records(task,bank):
    prefix = np.zeros(N,dtype=int)
    whole = np.zeros(N,dtype=int)
    route = np.full(N,-1,dtype=int)
    action = np.full(N,-1,dtype=int)
    cand = np.column_stack([bank[k].choices[:N,1] for k in KEYS])
    for i,r in enumerate(cand):
        for who,offer in zip(SOURCES,r,strict=True):
            step,complete = receipt(offer,task.action[i],task.owner)
            require(not complete or step,"illegal approval")
            if step:
                p = int(task.owner[offer])
                require(route[i] in (-1,p),"route conflict")
                route[i] = p
                prefix[i]|=who
            if complete:
                require(action[i] in (-1,offer),"intent conflict")
                action[i] = int(offer)
                whole[i]|=who
    baseline = demonstrations(task,bank)["center"]
    require(np.array_equal(whole,baseline.supporters) and np.array_equal(action,baseline.actions),
            "complete labels")
    return Log(prefix,whole,route,action,cand)


def sponsors(log,mask):
    require(0<=mask<8,"subset")
    p = np.flatnonzero(log.prefixes&mask)
    a = np.flatnonzero(log.actions&mask)
    require(set(a)<=set(p) and np.all(log.route[p]>=0) and np.all(log.target[a]>=0),"approvals")
    return p,a


def evidence_cost(task,log,mask):
    p,a = sponsors(log,mask)
    # Once there is a verified complete action its domain is known for that request.
    # For all failures, a domain decision is required only once per distinct tried domain.
    choices = task.owner[log.proposed[:,[j for j,b in enumerate(SOURCES) if b&mask]]]
    hits = (log.actions&mask)!=0
    tests = sum(len(set(row)) for row in choices[~hits])
    failed = sum(int(mask.bit_count()-int(t&mask).bit_count()) for t in log.actions)
    return dict(domains=len(p),leaves=len(a),distinct_services=len(set(log.route[p].tolist())),
                distinct_intents=len(set(log.target[a].tolist())),added=len(p)-len(a),
                failed=failed,posthoc_prefix_checks=tests,
                all_domain_checks=sum(len(set(row)) for row in choices))


def models(task,log,x,mask,prior=None):
    p,a = sponsors(log,mask)
    first = linear(x[a],log.route[a],18)
    extra = linear(x[p],log.route[p],18)
    y = log.target[a]
    leaf = (linear(x[a],y,60) if prior is None else direct(x[a],y,*prior))
    return leaf,first,extra


def decisions(task,model,query):
    leaf,first,extra = model
    scores = query@leaf
    return dict(global_leaf=respond(scores,task.owner),complete=respond(scores,task.owner,query@first),
                partial=respond(scores,task.owner,query@extra))


def old(task,bank,log):
    masks = buckets(task)
    out = {}
    for base,x in [("m",features(bank,"m")),("e",matrix(e5()))]:
        for mask in (5,7):
            spec = base+str(mask)
            fit = models(task,log,x,mask)
            out[spec] = {k:metrics(task,a,masks)["pooled"] for k,a in decisions(task,fit,x).items()}
    require([out["m5"][k]["new"][1] for k in ("global_leaf","complete","partial")]==[188,211,248],
            "neighbor replication")
    return out


def dev_winner(actions,truth):
    values = {k:int((a==truth).sum()) for k,a in actions.items()}
    return max(("global_leaf","complete","partial"),key=values.get),values


def difference(data,left,right):
    a = (left==data.y).reshape(-1,10)
    b = (right==data.y).reshape(-1,10)
    rows = []
    for (key,_),u,v in zip(data.description["selection"],a,b,strict=True):
        gained = sum(1<<int(i) for i in np.flatnonzero(u&~v))
        lost = sum(1<<int(i) for i in np.flatnonzero(v&~u))
        if gained or lost:
            rows.append([key,gained,lost])
    return rows


def evaluate():
    task,bank = dataset()
    log = records(task,bank)
    data = external(task)
    demo = demonstrations(task,bank)
    sets = panels(data,demo["center"])
    _,_,grid,_ = fitted(task,data,demo)
    prior = (data.p,"shift",*grid["shift"]["pick"])
    report = {}
    witnesses = {}
    for method,init in (("plain",None),("names",prior)):
        for mask in (1,2,4,5,7):
            mdl = models(task,log,data.x,mask,init)
            dev = decisions(task,mdl,data.x[N:FRONT])
            winner,totals = dev_winner(dev,task.action[N:FRONT])
            key = method+str(mask)
            pred = decisions(task,mdl,data.examples)
            scores = measure(task,data,sets,pred,"partial")
            delta = [scores["partial"]["score"][k][1]-scores["complete"]["score"][k][1]
                     for k in ("new","seen")]
            report[key] = dict(method=method,mask=mask,dev=totals,selected=winner,results=scores,
                               advantage=delta,passed=delta[0]>0 and delta[1]>=0)
            if mask==7:
                witnesses[method] = difference(data,pred["partial"],pred["complete"])
    all_x = data.x[:N]
    y = task.action[:N]
    leaf = linear(all_x,y,60)
    domain = linear(all_x,task.owner[y],18)
    actual = decisions(task,(leaf,domain,domain),data.examples)
    supervised = measure(task,data,sets,actual,"complete")["complete"]
    costs = {str(i):evidence_cost(task,log,i) for i in range(1,8)}
    out = dict(prior=grid["shift"]["pick"],cost=costs,first_panel=old(task,bank,log),
               second=report,full_labels=supervised,changes=digest(witnesses))
    return out,witnesses


if __name__=="__main__":
    from pathlib import Path
    paths = ["massive_step.json","massive_step_pairs.json"]
    for name,record in zip(paths,evaluate(),strict=True):
        data = body(record)+b"\n"
        (Path(sys.argv[1])/name).write_bytes(data)
        print(name,len(data),sha256(data).hexdigest())
