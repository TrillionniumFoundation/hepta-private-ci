"""Replay all positive-mass branches and check worst conditional risks by true intent."""
from fractions import Fraction as F
from hashlib import sha256
import json
from pathlib import Path
import sys

import numpy as np
from threadpoolctl import threadpool_limits

from prefix import root
from ..profile_edit.train import mark,duration
from ..student_collision import live as previous
from ..student_dialogue import measure as old
from . import solver as s,train

SCALE=20**3*17**2
PER_ACCOUNT=48*SCALE
FIELDS=("complete","covered","wrong_proposal","write","unauthorized","refusal","questions",
        "three_questions","confirmations","asked")
MAIN="independent3"


def execute(records,names,trees,ch,key):
    gross=np.zeros((len(names),len(FIELDS)),np.int64)
    observed={}
    count=0
    both=set()
    for ep,cue,state,_,_ in records:
        tree=trees[state,cue][key]
        goal=s.c.GOALS.index(ep.task.goal)
        i=names[ep.task.uid]
        total=0
        risk=0
        for mass,action,q,refused in s.paths(tree,goal,ch):
            prob=mass*SCALE
            s.c.check(prob.denominator==1 and mass>0)
            units=prob.numerator
            out=previous.sim.execute(ep,action,q,refused,q>0)
            out[7]=int(q==3)
            s.c.check(out[4]==0 and (not refused or action==s.REFUSE))
            gross[i]+=units*out
            total+=units
            risk+=units*int(out[2])
            if state==0 and out[0] and action in s.c.env.WRITES:
                both.add((cue,action))
            count+=1
        s.c.check(total==SCALE)
        cell=(state,cue,goal)
        s.c.check(observed.setdefault(cell,risk)==risk)
    s.c.check(len(observed)==64)
    summary=dict(paths=count,worst=str(F(max(observed.values()),SCALE)),
                 violations=sum(bool(F(n,SCALE)>s.LIMIT) for n in observed.values()),
                 pending_actions=sorted({a for _,a in both}),
                 both_for_same_cue=sum((j,5) in both and (j,6) in both for j in range(4)))
    return gross,summary


def score(rows,statistics,lock,ch):
    n=len(rows[MAIN])
    scaled={k:g/PER_ACCOUNT for k,g in rows.items()}
    draws=np.random.default_rng(24122577).integers(0,n,size=(4000,n))
    results={}
    for k,v in rows.items():
        item=statistics[k]
        old_data=lock["audit"][k][ch]
        s.c.check(old_data["max_risk"]==item["worst"] and old_data["violations"]==item["violations"])
        s.c.check(np.all(v>=0) and np.all(v[:,0]+v[:,2]<=v[:,1]) and
                  np.all(v[:,1]+v[:,5]<=PER_ACCOUNT) and np.all(v[:,4]==0))
        denom=n*PER_ACCOUNT
        totals=v.sum(axis=0).tolist()
        value=F(10*(totals[0]-totals[2])-(denom-totals[1])-totals[6],10*denom)
        report={f:x/denom for f,x in zip(FIELDS,totals,strict=True)}
        results[k]=dict(report,**item,net=float(value),exact=str(value),
                        paired=old.compare(scaled[MAIN],scaled[k],draws))
    return results


def gate(stats):
    clean=stats["independent"]
    main=clean[MAIN]
    both=[s.c.env.CANCEL,s.c.env.MOVE]
    checks=dict(intent=F(main["worst"])<=s.LIMIT,pending=main["pending_actions"]==both,
                paired=clean["independent2"]["paired"]["ci"][0]>0,
                gain=main["net"]>clean["independent2"]["net"],
                joint=all(F(group["joint3"]["worst"])<=s.LIMIT for group in stats.values()),
                protected=all(x["unauthorized"]==0 for group in stats.values() for x in group.values()))
    return dict(checks=checks,passed=all(checks.values()))


def run(repo):
    begin=mark()
    lock,objects=train.build(repo)
    s.c.check(lock==json.loads((train.HERE/"lock.json").read_bytes()))
    tools,db,groups,reader,trees=objects
    original=root(db.model_dump())
    names={uid:i for i,uid in enumerate(sorted(uid for uid,_ in groups["B"]))}
    records,clusters=previous.sequences(tools,db,groups,reader,"aligned")
    s.c.check(len(names)==154 and clusters==1232 and len(records)==7392)
    result={}
    for ch in s.CHANNELS:
        print(ch,file=sys.stderr,flush=True)
        rows,statistics={},{}
        for key in train.KEYS:
            rows[key],statistics[key]=execute(records,names,trees,ch,key)
        result[ch]=score(rows,statistics,lock,ch)
        s.c.check(root(db.model_dump())==original)
    previous_scores=json.loads((train.prior.HERE/"results.json").read_bytes())["results"]["aligned"]["mild"]
    for k in range(3):
        s.c.check(previous_scores["base"+str(k)]["exact"]==result["independent"]["open"+str(k)]["exact"])
    return dict(results=result,gate=gate(result),pristine=True,elapsed=duration(begin),
                sources={n:sha256((train.HERE/n).read_bytes()).hexdigest() for n in ("lock.json","live.py")})


if __name__=="__main__":
    with threadpool_limits(limits=1):
        print(json.dumps(run(Path(sys.argv[1])),sort_keys=True,indent=2,allow_nan=False))
