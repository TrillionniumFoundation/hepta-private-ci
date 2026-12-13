"""Same one-label correction, three exact score updates, unchanged alpha throughout."""
from pathlib import Path
import json
import csv
from time import perf_counter_ns
import tempfile
import subprocess
import sys

import numpy as np
from scipy.linalg import hadamard,cho_factor,cho_solve
from charge import stream
from charge.replay import TASKS,ROOT
from distributed.fit import N,LAMBDA
from entropy.study import features
from flow.paired import load

REPS=40


def cases(data,name):
    x,y,_,n,t=load(data,name,13)
    f=features(x,n,name)
    a=f[:n]
    d=a.shape[1]
    c=y.shape[1]
    m=1<<(d-1).bit_length()
    h=hadamard(N,dtype=float)[:d]/32.
    train=y[:n].copy()
    i=n//2
    old=train[i].argmax()
    fake=(old+1)%c
    dirty=train.copy()
    dirty[i,[old,fake]]=dirty[i,[fake,old]]
    diff=train[i]-dirty[i]
    assert diff[old]==1 and diff[fake]==-1
    def gram():
        return cho_factor(a.T@a/n+LAMBDA*np.eye(d),lower=True,check_finite=False)
    def solve(factor,rhs):
        return cho_solve(factor,rhs,check_finite=False)
    def right(labels):
        return a.T@labels/n
    def make_left():
        return np.ascontiguousarray(np.linalg.solve(h[:,:d],np.eye(d)))
    fact=gram()
    orig=h.T@solve(fact,right(dirty))
    clean=h.T@solve(fact,right(train))
    lhs={d:make_left(),m:np.ascontiguousarray(h[:,:m].T*(N/m)),N:np.ascontiguousarray(h.T)}
    def edit(k):
        v=lhs[k]@solve(fact,a[i]/n)
        z=orig.copy()
        z[:k,old]+=v
        z[:k,fake]-=v
        return z
    # The first d rows of the Sylvester matrix repeat every m columns.
    # Compute the dense correction on one block, then broadcast into all blocks.
    np.testing.assert_array_equal(h,np.tile(h[:,:m],N//m))
    block=np.ascontiguousarray(h[:,:m].T)
    def dense_block():
        v=block@solve(fact,a[i]/n)
        z=orig.copy()
        z[:,old].reshape(-1,m)[:]+=v
        z[:,fake].reshape(-1,m)[:]-=v
        return z
    funcs={"repeated":dense_block,"cold":lambda:h.T@solve(gram(),right(train)),
           "cached":lambda:h.T@solve(fact,right(train)),
           "dense":lambda:edit(N),"dyadic":lambda:edit(m),"minimal":lambda:edit(d)}
    matrices={key:func() for key,func in funcs.items()}
    np.testing.assert_allclose(matrices["repeated"],matrices["dense"],rtol=0.,atol=2.e-15)
    err=max(abs(h@(w-clean)).max() for w in matrices.values())
    assert err<2e-13
    def length(w):
        return np.linalg.norm(w,axis=0).max()
    radius=max(map(length,[orig,clean,*matrices.values()]))
    scale=.05/np.sqrt(1+25*radius**2)
    truth=y[t:].argmax(1)
    z=f[t:]@h
    base=z@clean
    goal=base.argmax(1)
    prior=(z@orig).argmax(1)
    margin=float(np.diff(np.sort(base,axis=1)[:,-2:],axis=1).min())
    results=[]
    for label,k in (("dense",N),("dyadic",m),("minimal",d)):
        updated=matrices[label]
        assert (updated[k:]==orig[k:]).all()
        assert (updated[:,diff==0]==orig[:,diff==0]).all()
        max_gap=float(abs(z@updated-base).max())
        assert max_gap<1.e-12 and margin>2*max_gap
        delta=updated-clean
        penalty=float(LAMBDA*(np.sum(updated**2)-np.sum(clean**2)))
        assert abs(penalty-LAMBDA*np.sum(delta**2))<1.e-14
        results.append((dict(task=name,policy=label,n=n,columns=d,classes=c,support=k,
                      session_scale=float(scale),corrected_margin=margin,score_error=max_gap,
                      dirty_changes=int((prior!=goal).sum()),dirty_correct=int((prior==truth).sum()),
                      restored_correct=int((goal==truth).sum()),score_operator_error=float(err),
                      excess_regularization=penalty,modified=int((updated!=orig).sum())),
                      (z,updated,truth,scale,None)))
    # The repeated edit comparisons share the frozen training design. The cold
    # baseline re-forms G. Cached reuses its factor but recomputes all RHS.
    def timing(first=False):
        summary=[]
        all_methods={**funcs,"factor_only":gram,"minimal_inverse_only":make_left}
        if first:
            del all_methods["repeated"]
        rng=np.random.default_rng(6201)
        for r in range(-3,REPS):
            for j in rng.permutation(list(all_methods)):
                method=all_methods[j]
                reps=5 if j in ("cold","factor_only","cached") else 25
                start=perf_counter_ns()
                for _ in range(reps):
                    ans=method()
                ns=(perf_counter_ns()-start)/reps
                if j in matrices:
                    np.testing.assert_array_equal(ans,matrices[j])
                if r>=0:
                    summary.append((name,r,j,ns))
        return summary
    return results,timing


def check(saved):
    assert [(r["task"],r["policy"]) for r in saved]==[(a,b) for a in TASKS for b in ("dense","dyadic","minimal")]
    for r in saved:
        assert r["score_error"]<1.e-12 and r["score_operator_error"]<2e-13
        assert r["modified"]<=2*r["support"] and r["excess_regularization"]>=-1e-14
        assert r["physical_changed"]==0 and r["physical_correct"]==r["restored_correct"]
        assert r["quiet_norm"]<.0003 and r["gap19"]>1e-5 and r["read_lower"]>.0145>r["read_upper"]


def run(data,exe):
    for task in TASKS:
        jobs,_=cases(data,task)
        for details,model in jobs:
            result=stream.trial(data,exe,task,32,extended=True,model=model)
            details.update(physical_changed=result["changed"],physical_correct=result["correct"],
                   gap19=result["min_gap"],read_lower=result["min_active"],read_upper=result["max_quiet"],
                   quiet_norm=max(result["erase_end"],result["return_end"]))
            print(details,flush=True)
            yield details


if __name__=="__main__":
    assert __debug__
    dest=ROOT/"edit_run.json"
    if len(sys.argv)>1 and "--time" in sys.argv:
        first="--first" in sys.argv
        target=ROOT/("edit_time.csv" if first else "edit_time_block.csv")
        with target.open("w") as f:
            writer=csv.writer(f,lineterminator="\n")
            writer.writerow(("task","round","method","ns"))
            for name in TASKS:
                writer.writerows(cases(sys.argv[1],name)[1](first=first))
        sys.exit()
    if len(sys.argv)>1:
        with tempfile.TemporaryDirectory() as tmp:
            exe=Path(tmp)/"edit"
            subprocess.run(["g++","-O3","-std=c++17","-ffp-contract=off",ROOT/"stream.cpp","-o",exe],check=True)
            rows=list(run(sys.argv[1],exe))
        check(rows)
        if "--write" in sys.argv:
            dest.write_text(json.dumps(rows,indent=2)+"\n")
    saved=json.loads(dest.read_text())
    check(saved)
    if len(sys.argv)>1:
        for a,b in zip(rows,saved,strict=True):
            for key,v in a.items():
                if isinstance(v,float):
                    assert abs(v-b[key])<1.e-9
                else:
                    assert v==b[key]
    print("Matched three complete-bank physical correction policies per task.")
