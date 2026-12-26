"""Exact count deletion for task-wise selection among four feature blocks."""
from fractions import Fraction as F
from hashlib import sha256
import json
from pathlib import Path
import sys

import numpy as np

from grow_trial import dump
from roles_input import columns,features,matrix,MODULES
from teachers import HERE,require,prefix
from tele_data import archive,partition,TOPICS
from workflow_fit import PILOTS,AMOUNTS
from workflow_check import LOCK

PLAN="5a24c37016d068166e9c993d186e2d4c2cf3e21159005ed5eb29c8a7b09f2ef3"
MODES=("flat",*MODULES,"all")


def stats(a,y):
    require(len(a)==len(y)>0 and ((y>=0)&(y<14)).all() and ((a==0)|(a==1)).all(),"training")
    # dot products count binary rows. All intermediate integers fit in binary64.
    x=a.astype(float)
    return (x.T@x).astype(np.int64),(x.T@np.eye(14)[y]).astype(np.int64)


def subtract(full,part):
    g,h=tuple(a-b for a,b in zip(full,part,strict=True))
    require(g.min()>=0 and h.min()>=0 and (np.diag(g)==h.sum(1)).all() and g[64,64]>0,"deletion")
    return g,h


def solve(gh,k):
    g,h=gh
    idx=columns(k)
    a=g[np.ix_(idx,idx)]+4*np.eye(len(idx))
    b=h[idx]
    w=np.linalg.solve(a,b)
    require(np.isfinite(w).all() and np.max(np.abs(a@w-b))<1e-7,"solve")
    q=np.rint(w*prefix.Q).astype(np.int64)
    require(np.max(np.abs(q))<=8*prefix.Q,"range")
    return q


def predict(x,k,head):
    logits=x[:,columns(k)]@head
    require(logits.shape==(len(x),14) and np.max(np.abs(logits))<2**60,"scores")
    return logits.argmax(1)


def choose(x,y,task,gh):
    keys=sorted(set(task))
    require(len(keys)>=2 and x.shape==(len(y),321) and len(task)==len(y),"tasks")
    ids=np.array(task)
    proposal=np.full((len(x),4),-1,np.int64)
    supports=[[],[]]
    check_g=np.zeros_like(gh[0])
    check_h=np.zeros_like(gh[1])
    for u in keys:
        take=np.where(ids==u)[0]
        a,b=x[take],y[take]
        part=stats(a,b)
        check_g+=part[0]
        check_h+=part[1]
        reduced=subtract(gh,part)
        for j,k in enumerate(MODULES):
            proposal[take,j]=predict(a,k,solve(reduced,k))
        for role in (0,1):
            sub=take[a[:,0]==role]
            if len(sub):
                supports[role].append(sub)
    require((proposal>=0).all() and (gh[0]==check_g).all() and (gh[1]==check_h).all(),"reassembly")
    summary=[]
    winner=[]
    for sets in supports:
        require(len(sets)>0,"support")
        scores={k:sum(F(int((proposal[t,j]==y[t]).sum()),len(t)) for t in sets)/len(sets)
                for j,k in enumerate(MODULES)}
        winner.append(max(MODULES,key=lambda k:scores[k]))
        summary.append(dict(tasks=len(sets),n=sum(map(len,sets)),scores=scores))
    return "".join(winner),summary


def digest(head):
    return sha256(head.astype("<i8").tobytes()).hexdigest()


def fit(rows,bank,expected):
    require(len({r.sample for r in rows})==len(rows) and all(r.success for r in rows),"labels")
    x=matrix(rows,bank)
    y=np.array([r.y for r in rows],np.int64)
    task=[r.source for r in rows]
    n=len(set(task))
    gh=stats(x,y)
    route,scores=choose(x,y,task,gh)
    heads={k:solve(gh,k) for k in MODES}
    verified={k:digest(w) for k,w in heads.items()}
    require(verified["flat"]==expected["student"]["flat"] and len(rows)==expected["n"]
            and int((y>0).sum())==expected["tools"],"frozen reference")
    profile=dict(tasks=n,rows=len(rows),selection=scores,route=route,heads=verified,
                 search=4*n,refit_required=len(set(route)),study_refits=len(MODES),
                 retained_weights=len(set(route))*129*14,per_row_weights=129*14)
    return (heads,route),profile


def run(tele):
    raw=(HERE/"workflow_lock.json").read_bytes()
    require(sha256(raw).hexdigest()==LOCK and sha256((HERE/"ROLES_PLAN.md").read_bytes()).hexdigest()==PLAN,
            "pins")
    old=json.loads(raw)["profiles"]
    ordinary=archive(tele)
    obs=features(tele,"ordinary")
    journal,models={},{}
    for topic in TOPICS:
        s=partition(ordinary,topic)
        for pilot in PILOTS:
            tag=topic+"_"+pilot
            rows=s.collect(pilot,0,True)
            require(all(r.teacher==pilot and r.source in s.blocks[0] for r in rows),"training scope")
            for size in AMOUNTS:
                part=rows[:128] if size=="128" else rows
                model,report=fit(part,obs,old[tag]["runs"][size])
                models[topic,pilot,size]=model
                journal[tag+"_"+size]=report
    code={k:sha256((HERE/k).read_bytes()).hexdigest() for k in
          ("roles_input.py","roles_fit.py","roles_eval.py","tele_data.py","workflow_eval.py",
           "workflow_check.py","workflow_fit.py","bridge.py","teachers.py","grow_trial.py","../prefix.py")}
    return models,ordinary,obs,dump(dict(records=journal,code=code,plan=PLAN,source=LOCK))


if __name__=="__main__":
    source,out=map(Path,sys.argv[1:])
    *_,record=run(source)
    with out.open("xb") as f:
        f.write(record)
