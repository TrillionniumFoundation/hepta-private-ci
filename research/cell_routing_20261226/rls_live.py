"""Replay the accepted S events as native edits, reads and removals. Never reset from the oracle."""
from hashlib import sha256
from pathlib import Path
import json
import sys
from time import perf_counter_ns as clock

import numpy as np

from live_bundle import replay
from massive_cell import respond
from massive_guard import fourth
from massive_panel import body,digest
from rls_checks import RLS,need
from rls_reference import Frame,pack

HERE=Path(__file__).resolve().parent
EXPECTED="071421b4665233dece0f67e21ff3869b49fa0e1acc2ee75543cacc173fe7704b"


def call(f,machine,times,log):
    t=clock()
    check=f.result()
    times[0]+=clock()-t
    if machine:
        t=clock()
        actual=machine(f)
        times[1]+=clock()-t
    else:
        actual=check
    need(actual==check and actual[0]==0,"sequential reference")
    log.update(f.input())
    log.update(actual[1])
    return f.parse(actual[1])


def baseline(x,y,n,base,ridge):
    a=x.T@x+ridge*np.eye(64)
    b=x.T@np.eye(n)[y]+ridge*base
    return np.linalg.solve(a,np.eye(64)),np.linalg.solve(a,b).T


def run_head(student,ledger,data,machine):
    order=student.summary[0]["order"]
    state=student.state
    live=[i for i in order if ledger.bits[i]]
    fit=ledger.fit
    n=fit.base.shape[1]
    inverse=tuple((np.eye(64)/fit.ridge).ravel())
    weights=tuple(fit.base.T.ravel())
    log=sha256()
    worst=np.zeros(2)
    train=[0,0]
    read=[0,0]
    active=[]
    out=dict(width=n,events=len(live),order=digest(live))
    for op in (1,2):
        for i in live:
            sample=Frame(64,n,op,int(ledger.target[i]),inverse,weights,tuple(state.x[i]))
            inverse,weights,_=call(sample,machine,train,log)
            if op==1:
                active.append(i)
            else:
                active.remove(i)
            ids=np.asarray(active,dtype=int)
            expected=baseline(state.x[ids],ledger.target[ids],n,fit.base,fit.ridge)
            errors=[np.max(abs(ref.ravel()-values)) for ref,values in zip(expected,(inverse,weights),strict=True)]
            worst=np.maximum(worst,errors)
            need(max(errors)<1.e-8,"batch comparison")
        if op==1:
            difference=float(np.max(abs(fit.w.T.ravel()-weights)))
            need(difference<1.e-8,"original incremental run")
            out["vs_stream"]=difference
            if n==60:
                fixed=pack(inverse+weights)
                scores=[]
                for x in data.examples:
                    frame=Frame(64,n,0,0,inverse,weights,tuple(x))
                    a,b,v=call(frame,machine,read,log)
                    need(pack(a+b)==fixed,"read changed state")
                    scores.append(v)
                pred=respond(np.asarray(scores),student.task.owner)
                out["queries"]=len(pred)
                out["correct"]=int((pred==data.y).sum())
                out["actions"]=digest(pred.tolist())
                need(out["actions"]==EXPECTED,"consumer")
    need(not active,"withdrawal")
    out["batch_max"]=worst.tolist()
    out["restored_max"]=float(np.max(abs(fit.base.T.ravel()-weights)))
    out["calls"]=log.hexdigest()
    out["update_ns"]=train
    out["score_ns"]=read
    return out


def run(machine):
    student=replay([HERE/"live_session_s.json"])
    need(student.head=="f4850acc2995e045506f4cd885df8f7d7f92692093b7669f15a857d4a2b72408","session")
    panel=fourth(student.task)
    heads=[run_head(student,h,panel,machine) for h in (student.state.route,student.state.leaf)]
    need([r["events"] for r in heads]==[45,20],"support")
    return dict(input=student.head,output=RLS.image if machine else "oracle",heads=heads)


if __name__=="__main__":
    sys.stdout.buffer.write(body(run(RLS(sys.argv[1]) if len(sys.argv)==2 else None))+b"\n")
