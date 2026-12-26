"""Exhaustively simulate all replies. No outcome labels or style identifier enter learned choices."""
from hashlib import sha256
import json
from pathlib import Path
import sys

import numpy as np
from threadpoolctl import threadpool_limits

from prefix import root
from ..profile_edit.train import mark,duration
from ..student_dialogue import control as c,live as sim,measure as m
from ..student_memory import policy as p
from . import dynamic as d,examples as e,train

MODES=("legacy","unconditional","base0","base1","base2","lexical0","lexical1","lexical2",
       "transfer","ideal_sign")
STYLES=("aligned","inverted")
MAIN="lexical2"


def sequences(tools,db,groups,reader,style):
    cases=list(e.tasks(db,groups["B"],style))
    answers=[c.env.Episode(tools,db,t) for t in cases]
    history=[()]*len(answers)
    observed=[e.marker(ep.observe().text) for ep in answers]
    for stage in range(3):
        history=[h+(p.observe(ep.observe(),"handoff"),) for ep,h in zip(answers,history,strict=True)]
        decisions,_=reader.next(history,stage)
        if stage<2:
            for ep,a in zip(answers,decisions,strict=True):
                c.check(ep.step(a)=="continue")
    clusters=e.verify(history,cases,style)
    records=[]
    for ep,h,a,bit in zip(answers,history,decisions,observed,strict=True):
        records.append((ep,h[0][9:13].index(1),h[-1][5:9].index(1),bit,a))
    return records,clusters


def policy(mode,ch,visible,state,bit,default,prior,bank,permit):
    c.check(type(permit) is bool and mode in MODES)
    if mode=="legacy":
        # There is exactly one visible cue. The old trigger is always off.
        return c.Node(c.F(0),default)
    if mode=="unconditional":
        return prior[ch][e.STATES[state]]["two" if permit else "zero"]
    info=None if mode.startswith("base") else bit
    channel="clean" if mode=="transfer" else ch
    depth=(int(mode[-1]) if mode[-1].isdigit() else 2) if permit else 0
    return bank[state,visible,info,channel,depth]


def simulate(data,names,ch,mode,prior,bank):
    out=np.zeros((len(names),len(m.FIELDS)),dtype=np.int64)
    totals=np.zeros(len(names),dtype=int)
    runs=0
    for ep,visible,state,bit,default in data:
        idx=names[ep.task.uid]
        totals[idx]+=1
        permit=mode not in ("legacy","base0","lexical0")
        if mode=="ideal_sign":
            # Explicit synthetic extra-information bound. Never used by a candidate.
            bit=int(visible!=c.GOALS.index(ep.task.goal))
        plan=policy(mode,ch,visible,state,bit,default,prior,bank,permit)
        total=0
        for prob,a,q,refused in sim.response_paths(plan,ch,ep.task.goal,permit):
            weight=prob*m.SCALE
            c.check(weight.denominator==1 and weight>0)
            total+=weight.numerator
            out[idx]+=weight.numerator*sim.execute(ep,a,q,refused,plan.mask!=0)
            runs+=1
        c.check(total==m.SCALE)
    c.check(np.all(totals==48))
    return out,runs


def report(panel):
    n=len(panel[MAIN])
    draws=np.random.default_rng(24122599).integers(0,n,size=(4000,n))
    data={k:v/(48*m.SCALE) for k,v in panel.items()}
    metrics={}
    for k,x in panel.items():
        c.check(np.all(x>=0) and np.max(x[:,6])<=2*48*m.SCALE)
        c.check(np.all(x[:,4]==0) and np.all(x[:,0]+x[:,2]<=x[:,1]) and
                np.all(x[:,1]+x[:,5]<=48*m.SCALE))
        c.check(np.all(x[:,6]==x[:,7]+x[:,9]))
        sums=x.sum(axis=0).tolist()
        den=48*m.SCALE*n
        exact=(10*(sums[0]-sums[2])-(den-sums[1])-sums[6])
        values={name:count/den for name,count in zip(m.FIELDS,sums,strict=True)}
        values.update(sums=sums,net=float(c.F(exact,10*den)),exact=str(c.F(exact,10*den)),
                      lexical_minus_this=m.compare(data[MAIN],data[k],draws))
        c.check(abs(m.utility(data[k],c.ASK).mean()-values["net"])<1e-12)
        metrics[k]=values
    return metrics


def bounded(data,with_bit):
    # At depth two, four distinct actions must each use a full two-bit leaf.
    total=c.F(0)
    for s in range(4):
        for v in range(4):
            selected=data[s,v]
            blocks=selected if with_bit else [selected.sum(axis=0)]
            for block in blocks:
                rows=[(j,int(n)) for j,n in enumerate(block.sum(axis=0)) if n]
                if rows:
                    cost=c.F(2) if len(rows)==4 else c.F(c.limits(rows)["mean"])
                    total+=int(block.sum())*cost
    return str(total/int(data.sum()))


def diagnose(records,results):
    # Post-hoc empirical distributions are never available to simulate().
    data=np.zeros((4,4,2,4,8),np.int64)
    for ep,i,s,b,_ in records:
        data[s,i,b,c.GOALS.index(ep.task.goal),ep.target()]+=1
    bank=d.learn(data)
    reports={}
    for kind in d.INFO:
        with_bit=kind=="lexical"
        reports[kind]={}
        for ch in c.CHANNELS:
            out=d.limit(data,bank,with_bit,ch)
            out["bounded_mean"]=bounded(data,with_bit)
            for depth,opt in enumerate(out["optimum"]):
                value=results[ch][kind+str(depth)]
                c.check(c.F(value["exact"])<=c.F(opt))
                if not depth:
                    c.check(value["success"]<=float(c.F(out["zero_accuracy"])))
            reports[kind][ch]=out
    return reports


def gate(results,limits):
    clean=results["aligned"]["clean"]
    mild=results["aligned"]["mild"]
    target=limits["aligned"]["lexical"]["clean"]["bounded_mean"]
    first=dict(perfect=clean[MAIN]["success"]==1,
               minimal=clean[MAIN]["questions"]==float(c.F(target)),
               fewer=clean[MAIN]["questions"]<clean["base2"]["questions"],
               safe=mild[MAIN]["wrong_proposal"]<=.02,
               coverage=mild[MAIN]["covered"]>=.5)
    for name in ("base2","unconditional"):
        first[name]=mild[name]["lexical_minus_this"]["ci"][0]>0
    transfer={ch:panel[MAIN]["net"]>=panel["base2"]["net"]-.01 and panel[MAIN]["wrong_proposal"]<=.02
              for ch,panel in results["inverted"].items()}
    pristine=all(record["unauthorized"]==0 for panels in results.values() for panel in panels.values()
                 for record in panel.values())
    return dict(aligned=first,inverted=transfer,protected=pristine,local=all(first.values()),
                passes=all(first.values()) and all(transfer.values()) and pristine)


def run(repo):
    start=mark()
    record,other=train.rebuild(repo)
    locked=json.loads((train.HERE/"lock.json").read_bytes())
    c.check(train.without_time(record)==train.without_time(locked))
    tools,db,groups,reader,prior,bank=other
    original=root(db.model_dump())
    names={uid:i for i,uid in enumerate(sorted(uid for uid,_ in groups["B"]))}
    c.check(len(names)==154)
    all_rows,groups_seen,results,runs={},{},{},{}
    for style in STYLES:
        data,groups_seen[style]=sequences(tools,db,groups,reader,style)
        all_rows[style]=data
        results[style]={}
        runs[style]={}
        for ch in c.CHANNELS:
            print(style,ch,file=sys.stderr,flush=True)
            panel={}
            runs[style][ch]={}
            for mode in MODES:
                panel[mode],runs[style][ch][mode]=simulate(data,names,ch,mode,prior,bank)
            results[style][ch]=report(panel)
        c.check(root(db.model_dump())==original)
    limits={style:diagnose(all_rows[style],results[style]) for style in STYLES}
    return dict(cluster_checks=groups_seen,runs=runs,results=results,limits=limits,
                gate=gate(results,limits),pristine=True,elapsed=duration(start),
                sources={n:sha256((train.HERE/n).read_bytes()).hexdigest() for n in ("lock.json","live.py")})


if __name__=="__main__":
    with threadpool_limits(limits=1):
        print(json.dumps(run(Path(sys.argv[1])),sort_keys=True,allow_nan=False,separators=(",",":")))
