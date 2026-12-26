"""Match every executed branch to the separately graded base and model files."""

import argparse
import os
import sqlite3
import time

import numpy as np

import decision
import fit_policy as fp
import grade_joint as grade
import grading
import holdout as h
import live_joint as live
import outcome_table as risk
import packet
import panel
import study as s


def row(db,raw,base,test,i,rule,allowed,bucket):
    dispatch=db.execute(
        "SELECT seq,code,amount FROM orders WHERE request=? ORDER BY seq",(i,)
    ).fetchall()
    sales=db.execute(
        "SELECT seq,value,data FROM readings WHERE request=? ORDER BY seq",(i,)
    ).fetchall()
    f=rule[0]
    image=edit=paid=attempts=failed=received=0
    if not f:
        edit=rule[1]
    else:
        which=f
        while which:
            if attempts>=2 or which&image:
                raise ArithmeticError("invalid branch")
            expected=((paid+1)*256+4*image+which)
            if dispatch[attempts]!=(attempts,expected,1):
                raise ValueError("purchase order")
            pos,status,data=sales[attempts]
            if pos!=attempts or bool(data)!=bool(allowed[i,pos]):
                raise ValueError("failure process")
            attempts+=1
            paid+=1
            if not data:
                if status!=1:
                    raise ValueError("missing failure")
                failed+=1
                break
            blob=raw["audio" if which==1 else "video"][i//2,4:7].tobytes()
            if data!=blob:
                raise ValueError("wrong media")
            received+=len(data)
            image|=which
            if attempts==2:
                if status!=2:
                    raise ValueError("second result")
                break
            bit=int(bool(base["signal"][i]&which))+2*int(bool(base["disagree"][i]&which))
            if status!=2+bit:
                raise ValueError("wrong disclosed bit")
            use=rule[bit+1]
            if use!=16:
                edit=use
                break
            which=3-which
    cost=paid+edit.bit_count()
    if (
        len(dispatch)!=attempts+1 or len(sales)!=attempts or cost>2
        or dispatch[-1]!=(attempts,256*cost+16*edit+4*image,edit.bit_count())
    ):
        raise ValueError("terminal order")
    files=db.execute("SELECT answer,png,wave,avi FROM outputs WHERE request=?",(i,)).fetchone()
    y,a,v=packet.decode(i%2,files)
    desired=int(test["words"][i,image] if edit&1 else base["draft"][i])
    sizes=[int((test if edit&(1<<j) else base)["sizes"][i,image,j]) for j in range(4)]
    if y!=desired or list(map(len,files))!=sizes:
        raise ValueError("answer or length")
    bucket[0].append(y)
    bucket[1].append(a)
    bucket[2].append(v)
    bucket[3].append([float((test if edit&(1<<j) else base)["quality"][i,image,j]) for j in range(4)])
    return (decision.digest(*files).encode(),sizes,cost,failed,received,attempts,edit.bit_count(),
            int(attempts==1 and not failed and edit==0))


def verify(trial,base,test,raw,plans,manifest,allowed):
    seed,mode=trial.split("_")
    root=live.OUT/"delivery"/trial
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
            support=plans["rows"][seed]["policies"][mode][base["root"][i]]["support"]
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
            stamp,sizes,*stats=row(db,raw,base,test,i,rule,allowed,batch)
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


def run(report,ingress):
    if s.sha(grade.REPORT)!=report or s.sha(live.OUT/"intake.json")!=ingress:
        raise ValueError("inputs")
    payload=h.read(grade.REPORT)
    args=tuple(payload[k] for k in ("pricing","support","admission"))
    plans=grade.confirm(*args[:2])
    base,_=grade.load("reference",*args)
    raw=panel.verified(args[2])
    allowed=np.random.default_rng(live.FAIL).integers(8,size=(len(base["root"]),2))!=0
    results={}
    for seed in fp.PARENTS:
        arm,_=grade.load(seed,*args)
        for mode in grade.MODES:
            trial=seed+"_"+mode
            results[trial]=verify(trial,base,arm,raw,plans,ingress,allowed)
            print(trial,results[trial]["error"],flush=True)
    total={k:sum(t[k] for t in results.values()) for k in (
        "paid","bought","failed","ingress","edits","early_success","files","requests","bytes",
        "reused","cpu","cold_cpu"
    )}
    for key in ("word","reference"):
        total[key]={k:sum(t[key][k] for t in results.values())
                    for k in ("certified","undecided","range_miss")}
    print(h.save(live.OUT/"confirmed.json",dict(report=report,intake=ingress,source=s.sha(__file__),
                 runtime=s.sha(live.__file__),results=results,totals=total)),flush=True)


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("report")
    p.add_argument("ingress")
    os.umask(0o077)
    run(**vars(p.parse_args()))
