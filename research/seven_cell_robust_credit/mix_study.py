"""Precommit B choices and evaluate delayed forecasting on the final suffix."""
from fractions import Fraction as F
import json
from pathlib import Path
import sys

from coupled_inputs import BASE
from coupled_int import Q, Step, DELAYS, W, signal, trunc
import eligibility_sources
from evaluate import require
import lineage
from mix_credit import K, MODES, RADII, Update, series
from paid import write
from replay import digest, HERE, read, same
from swap import encode


def versions():
    return {**lineage.pins(),**{k:digest(HERE/k) for k in (
        "mix_credit.py","mix_study.py","mix_credit.hepta","MIX_PLAN.md","mix_inputs.json")}}


def source(root,name):
    seq,meta=eligibility_sources.read(root,name)
    same(meta["sha256"],read("mix_inputs.json")[name],"raw file")
    require(meta["n"]>=40,"short source")
    return seq,meta


def raw(seq,first,item,api):
    bank=item["candidates"]
    out=[[[] for _ in seq[first:]] for _ in DELAYS]
    for slot in range(-1,K-1):
        m,w=bank[str(slot)]
        x=signal(seq,m,api) if slot>=0 else [(0,0)]*len(seq)
        for t in range(first,len(seq)):
            for j in range(2):
                out[j][t-first].append(seq[t]+trunc((x[t][j]-seq[t])*w[j],W))
    return out


def table(seq,first,item,api,update):
    forecasts=raw(seq,first,item,api)
    panel={}
    for radius in RADII:
        cost=[F(0)]*(K+len(MODES))
        detail=[]
        for j,d in enumerate(DELAYS):
            values,individual,audit,_=series(seq[first:],forecasts[j],d,radius,update)
            cost=[p+q for p,q in zip(cost,values+individual,strict=True)]
            detail.append(audit)
        panel[radius]=cost,detail
    plain={-1:0,0:0,3:0}
    for j,d in enumerate(DELAYS):
        n=len(seq)-first-d
        for k in plain:
            slot=0 if k<0 else 1+item["chosen"][str(k)]
            plain[k]+=F(sum((forecasts[j][t][slot]-seq[first+t+d])**2 for t in range(n)),4*n*Q*Q)
    for r in RADII:
        same(panel[r][0][len(MODES)],plain[-1],"hold comparator")
    return panel,plain


def select(panel,hold):
    choices={}
    for i,key in enumerate((*MODES,"static")):
        cols=(i,) if i<len(MODES) else range(len(MODES),len(MODES)+K)
        r,k=min(((r,k) for r in RADII for k in cols),key=lambda pair:panel[pair[0]][0][pair[1]])
        choices[key]=[r,k,panel[r][0][k]<hold]
    r,_,keep=choices["weighted"]
    choices["equal_same_radius"]=[r,MODES.index("equal"),keep]
    return choices


def fit(root,lib,picker,mix,path):
    step,judge,update=Step(lib),lineage.Choice(picker),Update(mix)
    cases=update.check()
    jobs={}
    decisions={}
    for name in read("mix_inputs.json"):
        seq,meta=source(root,name)
        a,b=meta["a"],meta["b"]
        jobs[name]=[]
        decisions[name]=[]
        for init in BASE:
            item=lineage.fit_parent(seq[:b],a,init,step,judge)
            panel,plain=table(seq[:b],a,item,step,update)
            decision=select(panel,plain[-1])
            jobs[name].append([item,decision])
            decisions[name].append({k:[r,slot,keep] for k,(r,slot,keep) in decision.items()})
    write(path,encode(jobs))
    return dict(abi=cases,inputs=versions(),artifacts=[digest(p) for p in (lib,picker,mix)],
                jobs=digest(path),decisions=decisions,
                calls=dict(credit=update.calls,choice=judge.calls,coupled=step.calls))


def contrast(rows):
    out={}
    for k in rows[0]:
        diffs=[r["weighted"]-r[k] for r in rows]
        n=len(diffs)
        wins=sum(v<0 for v in diffs)
        out[k]=dict(average=float(sum(row[k] for row in rows)/n),weighted_delta=float(sum(diffs)/n),
                   wins=wins,ties=diffs.count(0),worst=float(max(diffs)),
                   passed=wins>=6 and sum(diffs)<0 and max(diffs)<=F(1,100))
    return out


def test(root,lib,picker,mix,path):
    lock=read("mix_lock.json")
    same(versions(),lock["inputs"],"methods")
    same([digest(p) for p in (lib,picker,mix)],lock["artifacts"],"native files")
    same(digest(path),lock["jobs"],"decisions")
    jobs=json.loads(path.read_bytes())
    step,update=Step(lib),Update(mix)
    summary=[[],[]]
    full={}
    for name in read("mix_inputs.json"):
        seq,meta=source(root,name)
        full[name]=[]
        for j,(item,choices) in enumerate(jobs[name]):
            same(choices,lock["decisions"][name][j],"choice")
            panel,plain=table(seq,meta["b"],item,step,update)
            values=dict(hold=plain[-1],initial_program=plain[0],grid=plain[3])
            for key,(r,slot,keep) in choices.items():
                values[key]=panel[r][0][slot] if keep else plain[-1]
            summary[j].append(values)
            r,_,keep=choices["weighted"]
            full[name].append(dict(loss={k:float(v) for k,v in values.items()},
                  shadow_only=not keep,radius_q24=r,paths=panel[r][1]))
    starts=list(map(contrast,summary))
    primary=all(item[k]["passed"] for item in starts for k in ("equal","leader","static"))
    return dict(details=full,starts=starts,primary=primary,lock=digest(HERE/"mix_lock.json"),
                calls=dict(credit=update.calls,coupled=step.calls))


if __name__=="__main__":
    job={"fit":fit,"test":test}[sys.argv[1]]
    print(json.dumps(job(*map(Path,sys.argv[2:])),sort_keys=True,indent=2))
