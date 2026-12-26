"""Check each server-produced answer, payment and cold restart against the frozen file bank."""

import argparse
import os
import sqlite3

import numpy as np

import compare_live
import confirm_repeat
import decision
import fit_policy as fp
import grading
import holdout as h
import live_joint as live
import outcome_table as risk
import packet
import panel
import panel_server
import study as s


def verify(home,trial,base,test,raw,plans,manifest,allowed):
    seed,mode=trial.split("_")
    root=home/"delivery"/trial
    done=h.read(root/"commit.json")
    hot=h.read(root/"fresh.json")
    cold=h.read(root/"cold.json")
    committed=s.sha(root/"commit.json")
    n=len(base["root"])
    if (
        done["source"]!=manifest or done["trial"]!=trial or done["files"]!=4*n
        or cold["commit"]!=committed or hot["commit"]!=committed or cold["reads"]
        or cold["rendered"] or cold["bytes"] or cold["reused"]!=n or hot["rendered"]!=n
        or hot["reused"] or sum(cold["chosen"].values())
    ):
        raise ValueError("startup evidence")
    db=sqlite3.connect((root/"requests.db").resolve().as_uri()+"?mode=ro",uri=True)
    if (
        db.execute("PRAGMA integrity_check").fetchall()!=[("ok",)]
        or db.execute("PRAGMA foreign_key_check").fetchall()
        or db.execute("SELECT binding FROM run").fetchall()!=[(done["binding"],)]
    ):
        raise ValueError("database")
    lottery=np.random.default_rng(live.TOSS).integers(1<<48,size=n,dtype=np.int64)
    stamps=[]
    size=np.zeros(4,dtype=np.int64)
    record=np.zeros((n,6),dtype=np.int64)
    q=np.empty((n,4))
    maxerr=0.
    for lo in range(0,n,32):
        take=np.arange(lo,min(n,lo+32))
        batch=([],[],[],[])
        for i in take.tolist():
            support=plans[seed][mode][base["root"][i]]["support"]
            index=np.searchsorted(np.cumsum([t["tickets"] for t in support]),lottery[i],side="right")
            rule=support[index]["actions"][base["band"][i]]
            head,width,*others=rule
            if head:
                fields=[0,1,2,4,8,16]
                expected=11+4096*(head-1)+sum(fields.index(m)*8**k for k,m in enumerate(rule[1:]))
                held=1+int(any(rule[1:]))
            else:
                expected=[x for x in range(16) if x.bit_count()<3].index(width)
                held=width.bit_count()
            if db.execute("SELECT rule,reserve FROM account WHERE request=?",(i,)).fetchone()!=(expected,held):
                raise ValueError("dispatch")
            stamp,sizes,*stats=compare_live.row(db,raw,base,test,i,rule,allowed,batch)
            stamps.append(stamp)
            size+=sizes
            record[i]=stats
            if stats[0]>held:
                raise ValueError("paid above reservation")
        chunk=packet.Media(np.array(batch[0],dtype=np.int64),np.stack(batch[1]),np.stack(batch[2]))
        target=grading.Future.from_bank(raw,take//2,take%2)
        q[take]=grading.scores(chunk,target)[:,:4]
        maxerr=max(maxerr,float(np.abs(q[take]-np.array(batch[3])).max()))
    db.close()
    paid,failed,ingress,bought,edits,stopped=map(int,record.sum(0))
    if (
        decision.digest(*stamps)!=done["digest"] or size.tolist()!=done["bytes"]
        or done["failed"]!=failed or done["ingress"]!=ingress or done["edits"]!=edits
        or done["account"]["paid"]!=paid or done["account"]["readings"]!=bought
        or hot["reads"]!=bought or hot["bytes"]!=ingress or maxerr>1e-13
    ):
        raise ValueError(("delivery ledger",trial,maxerr))
    v=-np.expm1(-4*(grading.gross(q)-record[:,0]/128))/4
    count,mass=risk.aggregate(base["actor"],base["root"],base["signal"],v,panel.PEOPLE)
    return dict(commit=committed,first=s.sha(root/"fresh.json"),cold=s.sha(root/"cold.json"),
                paid=paid,bought=bought,failed=failed,ingress=ingress,edits=edits,
                early_success=stopped,files=n*4,requests=n,bytes=int(size.sum()),reused=cold["reused"],
                quality=q.mean(0).tolist(),J=float(risk.risk(count.sum(0),mass.sum(0))),error=maxerr,
                reference=done["reference"],word=hot["chosen"],cpu=hot["cpu"],cold_cpu=cold["cpu"])


def run(cohort,report,ingress):
    if cohort=="repeat":
        grade=confirm_repeat
    elif cohort=="last":
        import last_grade as grade
    else:
        raise ValueError("cohort")
    if s.sha(grade.REPORT)!=report:
        raise ValueError("report")
    payload=h.read(grade.REPORT)
    args=(payload["plans"],payload["admission"])
    population,plans,_,names,pins=panel_server.select(cohort,args[0])
    home=population.OUT
    if (s.sha(home/"intake.json")!=ingress or h.read(home/"intake.json")["pins"]!=pins
        or h.read(home/"intake.json")["admission"]!=args[1] or payload["source"]!=s.sha(grade.__file__)):
        raise ValueError("inputs")
    base,_=grade.load("reference",*args)
    raw=population.verified(args[1])
    allowed=np.random.default_rng(live.FAIL).integers(8,size=(len(base["root"]),2))!=0
    results={}
    for seed in fp.PARENTS:
        arm,_=grade.load(seed,*args)
        for mode in names:
            trial=seed+"_"+mode
            results[trial]=verify(home,trial,base,arm,raw,plans,ingress,allowed)
            print(trial,results[trial]["error"],flush=True)
    total={k:sum(t[k] for t in results.values()) for k in (
        "paid","bought","failed","ingress","edits","early_success","files","requests","bytes",
        "reused","cpu","cold_cpu"
    )}
    for key in ("word","reference"):
        total[key]={k:sum(t[key][k] for t in results.values())
                    for k in ("certified","undecided","range_miss")}
    print(h.save(home/"confirmed.json",dict(report=report,intake=ingress,source=s.sha(__file__),
                 runtime=s.sha(panel_server.__file__),checker=s.sha(compare_live.__file__),results=results,totals=total)),flush=True)


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("cohort",choices=("repeat","last"))
    p.add_argument("report")
    p.add_argument("ingress")
    os.umask(0o077)
    run(**vars(p.parse_args()))
