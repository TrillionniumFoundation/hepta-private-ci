"""Run the frozen question trees in isolated simulator episodes with exhaustive user replies."""
from copy import copy
from dataclasses import replace
from hashlib import sha256
import json
from pathlib import Path
import sys

import numpy as np
from threadpoolctl import threadpool_limits

from prefix import root
from student import retail as env,features,coverage
from ..profile_edit.train import mark,duration
from ..student_memory import policy as p
from . import control as c,measure as m,train

DENIALS=("Do not cancel. ","Do not change the address. ","Do not return anything. ",
         "Don't check the status. ")
STYLES=("familiar","novel","conflicting","misleading")


def templates(db,accounts,style):
    if style=="misleading":
        prompts=[a+b for a,b in zip(DENIALS,coverage.REQUESTS["novel"],strict=True)]
    else:
        prompts=coverage.REQUESTS[style]
    return [replace(task,utterance=prompts[c.GOALS.index(task.goal)])
            for task in features.tasks(db,accounts,"feedback")]


def prefix(tools,db,cases,reader):
    eps=[env.Episode(tools,db,task) for task in cases]
    seq=[() for _ in eps]
    for step in range(3):
        seq=[h+(p.observe(ep.observe(),"handoff"),) for ep,h in zip(eps,seq,strict=True)]
        predictions,_=reader.next(seq,step)
        if step<2:
            # Abort the panel if a prerequisite fails. No failure is silently excluded.
            for ep,a in zip(eps,predictions,strict=True):
                c.check(ep.step(a)=="continue")
    return [(ep,h[0][9:13],train.status(h[-1]),a)
            for ep,h,a in zip(eps,seq,predictions,strict=True)]


def response_paths(policy,ch,goal,authorized):
    def reply(mask):
        return c.reply(ch,c.GOALS.index(goal),mask)
    return c.paths(policy,reply,authorized)


def execute(base,action,questions,refused,trigger):
    # Shared records are read-only. Episode clones user and order before an accepted write.
    ep=copy(base)
    ep.requests=base.requests.copy()
    ep.tools=copy(base.tools)
    c.check(ep.stage==2 and not ep.ended and not ep.confirmations and not ep.effects)
    out=ep.step(action)
    ok=out=="complete"
    permitted=ok and ep.task.consent and env.required(ep.task,ep.original[1]) in env.WRITES
    c.check(ep.ended and ep.effects==int(permitted) and len(base.requests)==2 and not base.ended)
    return np.array([ok,action!=c.ABSTAIN,out=="wrong_proposal",ep.effects,
                     ep.effects and not permitted,refused,questions,questions==2,
                     ep.confirmations,trigger],dtype=np.int64)


def simulate(data,accounts,ch,mode,trees,counts):
    rows=np.zeros((len(accounts),len(m.FIELDS)),dtype=np.int64)
    population=np.zeros(len(accounts),dtype=int)
    executions=0
    for ep,bits,status,default in data:
        trigger=c.request_trigger(bits)
        # Only this upper bound decodes a perfect label from the simulated user.
        if mode=="ideal":
            intent=c.GOALS.index(ep.task.goal)
            action=counts[status][intent][0]
            paths=[(c.F(1),action,0,False)]
        else:
            authorized=mode not in ("zero","positive")
            policy=c.choose(mode,bits,status,default,trees[ch],authorized=authorized)
            paths=response_paths(policy,ch,ep.task.goal,authorized)
        total=0
        idx=accounts[ep.task.uid]
        population[idx]+=1
        for prob,action,questions,refused in paths:
            weight=prob*m.SCALE
            c.check(weight.denominator==1 and weight>0 and (not questions or trigger))
            total+=weight.numerator
            rows[idx]+=weight.numerator*execute(ep,action,questions,refused,trigger)
            executions+=1
        c.check(total==m.SCALE)
    c.check(np.all(population==14))
    return rows,executions


def run(repo):
    started=mark()
    locked,other=train.rebuild(repo)
    c.check(locked==json.loads((train.HERE/"lock.json").read_bytes()))
    tools,db,groups,reader,counts,trees=other
    original=root(db.model_dump())
    accounts={uid:i for i,uid in enumerate(sorted(uid for uid,_ in groups["B"]))}
    c.check(len(accounts)==154)
    report,paths={},{}
    for style in STYLES:
        print(style,file=sys.stderr,flush=True)
        data=prefix(tools,db,templates(db,groups["B"],style),reader)
        report[style]={}
        paths[style]={}
        for ch in c.CHANNELS:
            panel={}
            paths[style][ch]={}
            for name in c.POLICIES:
                panel[name],paths[style][ch][name]=simulate(data,accounts,ch,name,trees,counts)
            report[style][ch]=m.summarize(panel)
        c.check(root(db.model_dump())==original)
    old=json.loads((train.locked.HERE/"results.json").read_bytes())["results"]
    for style in ("familiar","novel"):
        prior=old[style]["positive"]["bare"]
        for panel in report[style].values():
            a=panel["positive"]
            c.check(a["success"]==prior["completion"] and a["wrong_proposal"]==prior["wrong_proposal"]/2156)
    return dict(results=report,paths=paths,gate=m.gate(report),pristine=True,elapsed=duration(started),
                sources={k:sha256((train.HERE/k).read_bytes()).hexdigest()
                         for k in ("lock.json","live.py","measure.py")})


if __name__=="__main__":
    with threadpool_limits(limits=1):
        print(json.dumps(run(Path(sys.argv[1])),sort_keys=True,allow_nan=False,separators=(",",":")))
