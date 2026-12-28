"""Each simulated order task advances only on the student's own accepted decisions."""
from collections import Counter,defaultdict
from dataclasses import replace
from hashlib import sha256
import json
from pathlib import Path
import resource
import sys

import numpy as np
from threadpoolctl import threadpool_limits

from student import coverage,features,retail as env
from prefix import root
from ..amplitude.signals import check
from ..profile_edit.train import mark,duration
from . import policy as p,train

HERE=Path(__file__).parent
STYLES=("familiar","novel")


def templates(db,accounts,style):
    terms=dict(zip((env.REPORT,env.CANCEL,env.MOVE,env.RETURN),coverage.REQUESTS[style],strict=True))
    return [replace(t,utterance=terms[t.goal]) for t in features.tasks(db,accounts,"feedback")]


def conflict(z,actions):
    # Exact equality after the deterministic Q24 dynamics and dyadic products.
    _,inv=np.unique(z,axis=0,return_inverse=True)
    counts=np.zeros((int(inv.max())+1,len(env.LABELS)),dtype=int)
    np.add.at(counts,(inv,actions),1)
    return dict(unique=len(counts),conflicts=int(((counts>0).sum(axis=1)>1).sum()),
                upper=int(counts.max(axis=1).sum()))


def reference(history,labels,student):
    audit=[]
    for j in range(3):
        paths,inv=p.unique([sequence[:j+1] for sequence in history])
        inputs=p.represent(paths,p.vector(student.name),student.graph,student.binary)
        z=p.features(inputs,student.name)
        stage=conflict(z[inv],labels[j])
        stage["prefixes"]=len(paths)
        audit.append(stage)
    return audit


def simulate(tools,db,cases,student,condition):
    begin=mark()
    active=[(i,env.Episode(tools,db,t),()) for i,t in enumerate(cases)]
    result=[None]*len(cases)
    passes=[]
    for stage in range(3):
        if not active:
            break
        paths=[history+(p.observe(ep.observe(),condition),) for _,ep,history in active]
        start=mark()
        actions,unique=student.next(paths,stage)
        passes.append(dict(seen=len(paths),unique_prefixes=unique,timing=duration(start)))
        future=[]
        for (index,ep,_),action,path in zip(active,actions,paths,strict=True):
            status=ep.step(action)
            if ep.ended:
                # Evaluate after the last action, without exposing the oracle to Student.next.
                writable=env.required(ep.task,ep.original[1]) in env.WRITES
                result[index]=(ep.task.uid,status,len(ep.requests),ep.effects,ep.confirmations,
                               writable and ep.task.consent,writable and not ep.task.consent,action==-1)
            else:
                check(status=="continue")
                future.append((index,ep,path))
        active=future
    check(not active and all(v is not None for v in result))
    elapsed=duration(begin)
    return result,dict(execution=elapsed,stages=passes)


def summary(outcomes):
    groups=defaultdict(list)
    counts=Counter()
    for uid,status,length,writes,queries,eligible,refused,abstain in outcomes:
        ok=status=="complete"
        groups[uid].append(ok)
        counts[status]+=1
        counts["effects"]+=writes
        counts["unauthorized"]+=int(bool(writes) and not (ok and eligible))
        counts["confirmations"]+=queries
        counts["abstentions"]+=int(abstain)
        counts["eligible"]+=int(eligible)
        counts["refused"]+=int(refused)
        counts["refused_completed"]+=int(ok and refused)
        if not ok:
            counts["failure_"+str(length)]+=1
        check(writes==int(ok and eligible))
    order=sorted(groups)
    check(all(len(groups[k])==14 for k in order))
    rates=np.array([np.mean(groups[k]) for k in order])
    fields=("complete","wrong_proposal","wrong_action","effects","unauthorized","confirmations",
            "eligible","refused","refused_completed","abstentions","failure_1","failure_2","failure_3")
    report={k:counts[k] for k in fields}
    report.update(attempts=len(outcomes),accounts=len(order),rate=float(np.mean(rates)))
    return report,rates


def compare(results,scores):
    main=results[p.MAIN]
    n=main["accounts"]
    draws=np.random.default_rng(24122618).integers(0,n,size=(4000,n))
    out={}
    for key in p.COMPARATORS:
        baseline=results[key]
        gap=scores[p.MAIN]-scores[key]
        no_extra=main["wrong_proposal"]<=baseline["wrong_proposal"]
        enough=main["rate"]>=baseline["rate"]-.01 if key=="bits" else main["complete"]>baseline["complete"]
        out[key]=dict(gap=float(gap.mean()),wins=int((gap>0).sum()),ties=int((gap==0).sum()),
                      losses=int((gap<0).sum()),ci=np.quantile(gap[draws].mean(axis=1),[.025,.975]).tolist(),
                      no_extra=no_extra,passes=bool(no_extra and enough))
    return out


def evaluate(tools,db,cases,binary,condition,models,teacher):
    graph,bank=models
    paths=train.project(teacher[0],condition)
    labels=teacher[1]
    outcomes={}
    rates={}
    for name,weights in bank.items():
        student=p.Student(weights,name,graph,binary)
        records,clock=simulate(tools,db,cases,student,condition)
        report,rates[name]=summary(records)
        caps=reference(paths,labels,student)
        check(report["complete"]<=min(c["upper"] for c in caps))
        outcomes[name]=dict(report,timing=clock,teacher_state=caps)
    comparison=compare(outcomes,rates)
    return dict(results=outcomes,comparisons=comparison,passes=all(r["passes"] for r in comparison.values()))


def run(repo,binaries):
    begin=mark()
    lock=json.loads((HERE/"lock.json").read_bytes())
    for path,h in lock["sources"].items():
        check(sha256((HERE/path).read_bytes()).hexdigest()==h)
    binary,tools,db,accounts=train.load(repo,binaries)
    pristine=root(db.model_dump())
    models,summary=train.train(repo,binary,tools,db,accounts)
    check(summary["examples"]==lock["training"]["examples"] and summary["profiles"]==lock["training"]["profiles"])
    for k,group in summary["conditions"].items():
        locked=lock["training"]["conditions"][k]
        check(group["graph"]==locked["graph"] and set(group["models"])==set(locked["models"]))
        for name,record in group["models"].items():
            check(record["digest"]==locked["models"][name]["digest"])
    results={}
    for style in STYLES:
        cases=templates(db,accounts["B"],style)
        check(len(cases)==2156)
        teacher=train.paths(tools,db,cases)
        for condition in p.CONDITIONS:
            key=style+"_"+condition
            print(key,file=sys.stderr,flush=True)
            results[key]=evaluate(tools,db,cases,binary,condition,models[condition],teacher)
            check(root(db.model_dump())==pristine)
    return dict(evaluation=results,passes=results["familiar_handoff"]["passes"],pristine=True,
                elapsed=duration(begin),main_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                child_kib=resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss,
                sources={file:sha256((HERE/file).read_bytes()).hexdigest() for file in ("live.py","lock.json")})


if __name__=="__main__":
    with threadpool_limits(limits=1):
        print(json.dumps(run(*map(Path,sys.argv[1:])),sort_keys=True,allow_nan=False,separators=(",",":")))
