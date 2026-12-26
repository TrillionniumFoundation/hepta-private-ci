"""Reconcile native and exact candidates before scoring every frozen hard-edit configuration."""
from collections import Counter
from fractions import Fraction as Q
from hashlib import sha256
import json
from pathlib import Path
import sys

import numpy as np

import bridge as br
from grow_trial import average,dump
from hard_train import generate,RETAIN,LEARN,STATUS
from probe_build import studies
from rust_compare import LOCK as CARGO
from teachers import HERE,require

BIND="2036ca5ca7bb77aaa92eaea3f8f5e00fd817eee6f0e794ec901732f357e1f02a"
INPUT="f9fe22e12b3a8393b4660ea790e359dc4c477c63da936e4f71ec0b2c4bb1efb8"
CONTROL=("frozen","local","raw")
METHODS=(*CONTROL,"soft","exact","native")
GRID=tuple((a,n) for a in RETAIN for n in LEARN)


def record(w,p,old):
    previous=average([v.measure(w) for v in old])
    return dict(**{k:x for k,x in p.measure(w).items() if k in ("full","tools","reply")},
                old_full=previous["full"],old_tools=previous["tools"],old_reply=previous["reply"])


def check(row,lock):
    w=row["worker"]
    require(row["complete"] and row["outer_code"]==0 and w["input"]==INPUT and w["different"]==[]
            and w["lock"]==CARGO and w["third_party"]==24 and w["pinned"] is True,"worker")
    require(all(w[k]["code"]==0 for k in ("metadata","replay","format","example_lint")),"run")
    r=w["result"]
    require(r["packet"]==lock["packet"] and len(r["codes"])==len(r["wide"])==lock["requests"]
            and set(r["codes"])<=set(STATUS.values()) and set(r["wide"])<=set("YCD"),"packet")
    return r


def verify_equations(q,old,trial,initial):
    def count(x):
        return int(np.dot(q,x))
    return (sum((int(a)-int(b))**2 for a,b in zip(q,initial,strict=True))<=1<<48
            and all(count(x)==int(np.dot(x,initial)) for x in old)
            and all(count(x)==int(y)*(1<<24) for x,y in trial)
            and max(abs(int(q[-1])+sum(int(v) for v in q[:-1] if v*s>0)) for s in (1,-1))<=8<<24
            and max(map(abs,map(int,q)))<=8<<24)


def reconcile(receipt,lock,train,prepared,exact,records):
    changed={i:np.array(w,np.int64) for i,w in receipt["changes"]}
    numeric={i:(rank,norm) for i,rank,norm in receipt["norms"]}
    require(len(changed)==len(receipt["changes"]) and
            sorted(changed)==[j for j,v in enumerate(receipt["codes"]) if v=="A"],"changes")
    require(len(numeric)==len(receipt["norms"]) and
            sorted(numeric)==[j for j,v in enumerate(receipt["wide"]) if v=="Y"],"wide")
    native={}
    mismatch={}
    wide=Counter()
    rounded=Counter()
    valid_digest=sha256()
    peak=0
    for j,r in enumerate(records):
        tag=lock["order"][j//16]
        args,controls=prepared[tag]
        a,n=GRID[j%16]
        k=f"{a}_{n}"
        frozen=controls[n]["frozen"]
        current=changed.get(j,frozen)
        accepted=receipt["codes"][j] in ("A","I")
        if accepted:
            old,key,_=br.roles(*args)
            anchors=[train[s].x[t] for t in range(16) for s in old][:a]
            p=train[key]
            require(current.shape==(24,) and
                    verify_equations(current,anchors,list(zip(p.x[:n],p.y[:n])),frozen),"native feasibility")
        native.setdefault(tag,{})[k]=current
        valid_digest.update(current.astype("<i8").tobytes())
        equal=np.array_equal(current,exact[tag][k])
        code=receipt["codes"][j]
        theory=lock["codes"][j]
        require(theory==STATUS[r["reason"]],"order")
        if (j in numeric)!=(r["augmented_rank"]==r["rank"]):
            mismatch[j]="linear system"
        elif j in numeric:
            rank,norm=numeric[j]
            require(rank==r["rank"] and norm>=0,"rank")
            error=abs(norm**2-float(r["norm2"]))
            require(error<1e-7*max(1,norm**2),"minimum norm")
            peak=max(peak,error)
        if code!=theory or not equal:
            mismatch.setdefault(j,dict(fold=tag,grid=k,expected=theory,returned=code,
                                        equal_parameters=bool(equal),ties=r.get("ties")))
        rounded[theory+code]+=1
        wide[theory+receipt["wide"][j]]+=1
    require(valid_digest.hexdigest()==receipt["active"],"native result")
    return native,dict(wide_table=wide,bounded_table=rounded,differences=mismatch,
                       max_norm_squared_error=peak,max_rust_residual=receipt["peak"],
                       active_equal=valid_digest.hexdigest()==lock["active"])

def rate(name,heads):
    x=heads[name]
    flags={k:x["full"]>heads[k]["full"] for k in CONTROL}
    flags["retain"]=x["old_full"]>=heads["frozen"]["old_full"]
    flags["joint"]=all(flags.values())
    return flags


def score(test,prepared,exact,native):
    groups={}
    for tag,(args,controls) in prepared.items():
        old,_,held=br.roles(*args)
        previous=[test[k] for k in old]
        new=test[held]
        fold=tag.rsplit("_",1)[0]
        cached={}
        def metrics(w):
            key=w.astype("<i8").tobytes()
            if key not in cached:
                cached[key]=record(w,new,previous)
            return cached[key]
        for a,n in GRID:
            k=f"{a}_{n}"
            models=dict(controls[n],exact=exact[tag][k],native=native[tag][k])
            v={key:metrics(w) for key,w in models.items()}
            groups.setdefault(k,{}).setdefault(fold,[]).append(v)
    results={}
    for grid,folds in groups.items():
        require(len(folds)==20 and all(len(g)==3 for g in folds.values()),"independent denominator")
        combine=lambda terms:{k:average([v[k] for v in terms]) for k in METHODS}
        means={k:combine(rows) for k,rows in folds.items()}
        wins={name:Counter() for name in ("exact","native","soft")}
        for term in means.values():
            for name,row in wins.items():
                row.update(rate(name,term))
        result=dict(means=combine(list(means.values())),wins=wins)
        if grid=="16_128":
            result["folds"]={k:{x:[v["full"],v["old_full"]] for x,v in entry.items()} for k,entry in means.items()}
        results[grid]=result
    return results


def run(tau,tele,path,arm,out):
    material=studies(tau,tele)
    train=br.panels(material,0)
    prepared,exact,_,lock,details=generate(train)
    require(dump(lock)==(HERE/"hard_lock.json").read_bytes() and sha256(dump(lock)).hexdigest()==BIND,"freeze")
    workers=json.loads(path.read_bytes())+json.loads(arm.read_bytes())
    require([r["role"] for r in workers]==[3,2],"executors")
    receipts=[check(row,lock) for row in workers]
    # Integer decisions must agree exactly. Floating norms and residuals are audited separately.
    fixed=("packet","wide","codes","active","changes")
    require(all(receipts[0][k]==receipts[1][k] for k in fixed),"deployment mismatch")
    native,review=reconcile(receipts[0],lock,train,prepared,exact,details)
    _,second=reconcile(receipts[1],lock,train,prepared,exact,details)
    for k in ("differences","wide_table","bounded_table","active_equal"):
        require(review[k]==second[k],"review mismatch")
    gaps=[]
    for (i,a,x),(j,b,y) in zip(receipts[0]["norms"],receipts[1]["norms"],strict=True):
        require(i==j and a==b,"paired rank")
        gaps.append(abs(x-y))
    review.update(norms_different=sum(z>0 for z in gaps),maximum_norm_gap=max(gaps),
                  second_max_norm_squared_error=second["max_norm_squared_error"],
                  second_max_residual=second["max_rust_residual"])
    result=score(br.panels(material,2),prepared,exact,native)
    reference=json.loads((HERE/"bridge_score.json").read_bytes())["means"]
    for n in LEARN[1:]:
        for method in (*CONTROL,"soft"):
            displayed=result[f"0_{n}"]["means"][method]
            require(all(Q(reference[str(n)][method][k])==v for k,v in displayed.items()),"shared controls")
    serial=dict(lock=BIND,input=INPUT,workers=[sha256(p.read_bytes()).hexdigest() for p in (path,arm)],roles=[r["role"] for r in workers],
                review=review,comparison=result,passed=result["16_128"]["wins"]["native"]["joint"]==20)
    with out.open("xb") as f:
        f.write(dump(serial))


if __name__=="__main__":
    run(*map(Path,sys.argv[1:]))
