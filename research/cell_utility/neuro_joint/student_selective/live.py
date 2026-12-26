"""Roll out every policy, then audit true terminal labels without reusing any fitted probe."""
from hashlib import sha256
import json
from pathlib import Path
import sys

import numpy as np
from threadpoolctl import threadpool_limits

from prefix import root
from ..student_memory import live as env,policy as p,train as prior
from ..profile_edit.train import mark,duration
from . import train,readout as r,score


def terminal(cases,tools,db,graph,bank,ztrain,binary):
    views,labels=prior.paths(tools,db,cases)
    paths,idx=p.unique(prior.project(views,"handoff"))
    diagnostics={}
    for name,(_,model) in bank.items():
        z=r.design(r.represent(paths,name,graph,binary),name)[idx]
        if name in r.TABLES:
            z=r.grouped(z,model[0])
        diagnostics[name]=r.linear_audit(z,labels[-1],ztrain[name])
    return diagnostics


def gate(results):
    raw=results["familiar"]
    main=raw[r.MAIN]["bare"]
    checks={}
    for name in (p.MAIN,"bits"):
        base=raw[name]["bare"]
        enough=(main["complete"]>base["complete"] if name==p.MAIN else
                100*(base["complete"]-main["complete"])<=main["attempts"])
        checks[name]=dict(enough=enough,no_extra=main["wrong_proposal"]<=base["wrong_proposal"])
    shift=results["novel"][r.MAIN]
    checks["novel"]=dict(fewer=shift["guard"]["wrong_proposal"]<shift["bare"]["wrong_proposal"],
                         coverage=shift["guard"]["coverage"]>=.5)
    return dict(checks=checks,passed=all(all(v.values()) for v in checks.values()))


def verify(record,lock):
    r.check(record["graph"]==lock["graph"] and record["steps"]==lock["steps"])
    for name in r.MODES:
        def stable(report):
            return {k:v for k,v in report["models"][name].items() if k not in ("features","solve")}
        r.check(stable(record)==stable(lock))


def run(repo,binary=None):
    lock=json.loads((train.HERE/"lock.json").read_bytes())
    r.check(lock["sources"]==train.identity())
    tools,db,groups,old=train.load(repo,binary)
    initial=root(db.model_dump())
    (graph,bank,ztrain),summary=train.build(tools,db,groups["feedback"],old,binary)
    verify(summary,lock["training"])
    start=mark()
    accounts=sorted(uid for uid,_ in groups["B"])
    r.check(len(set(accounts))==len(accounts)==154)
    executions={}
    panels={}
    clock={}
    for style in env.STYLES:
        print(style,file=sys.stderr,flush=True)
        cases=env.templates(db,groups["B"],style)
        executions[style]=cases
        panels[style]={}
        clock[style]={}
        for name,(early,model) in bank.items():
            outputs=[]
            elapsed=[]
            for protected in (False,True):
                policy=r.Student(name,early,model,graph,protected,binary)
                records,phase=env.simulate(tools,db,cases,policy,"handoff")
                keys,rows=score.account_rows(records)
                r.check(keys==accounts)
                outputs.append(rows)
                elapsed.append(phase["execution"])
            r.check(root(db.model_dump())==initial)
            panels[style][name]=np.stack(outputs)
            clock[style][name]=elapsed
    panels["mixture"]={name:panels["familiar"][name]+panels["novel"][name] for name in bank}
    results={style:score.evaluate(panel,28 if style=="mixture" else 14,r.MAIN)
             for style,panel in panels.items()}
    # Only after the decisions and paired statistics are complete, check old baselines and margins.
    previous=json.loads((prior.HERE/"results.json").read_bytes())["evaluation"]
    diagnostics={}
    for style,cases in executions.items():
        for name in r.BASE:
            old=previous[style+"_handoff"]["results"][name]
            new=results[style][name]["bare"]
            r.check(all(old[k]==new[k] for k in ("attempts","accounts","complete",
                         "wrong_proposal","effects","unauthorized","refused_completed")))
        diagnostics[style]=terminal(cases,tools,db,graph,bank,ztrain,binary)
    r.check(root(db.model_dump())==initial)
    return dict(results=results,diagnostics=diagnostics,gate=gate(results),pristine=True,
                backend=summary["backend"],clock=clock,elapsed=duration(start),
                sources={path:sha256((train.HERE/path).read_bytes()).hexdigest()
                         for path in ("lock.json","live.py","score.py")})


if __name__=="__main__":
    with threadpool_limits(limits=1):
        print(json.dumps(run(*map(Path,sys.argv[1:])),sort_keys=True,allow_nan=False,separators=(",",":")))
