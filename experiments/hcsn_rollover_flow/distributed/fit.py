"""One-shot distributed writes. Compute all 1024 synaptic rows and compare a physical chain."""
import csv
import os
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np
from scipy.linalg import hadamard

from entropy.study import features
from flow.paired import load
from implicit.cell import TABLE

N=1024
LAMBDA=.001
ALPHA=2.4e-10
DELTA=9e-7
TAU=np.expm1((N-1)*np.log1p(DELTA))
ROOT=Path(__file__).resolve().parent


def fit(data,exe,task,all_rows):
    x,y,_,n,t=load(data,task,13)
    f=features(x,n,task)
    # The row-isometric transform spreads each feature across all stations.
    # No label and no matrix of learned coefficients enter this transform.
    transform=hadamard(N,dtype=float)[:f.shape[1]]/32
    np.testing.assert_array_equal(transform@transform.T,np.eye(len(transform)))
    a,b=f[:n],y[:n]
    assert np.max(np.linalg.norm(f,axis=1))<=5
    assert np.sum(a*a)/n<=1+1.e-13 and np.sum(b*b)/n<1
    g=a.T@a/n
    reg=np.linalg.solve(g+LAMBDA*np.eye(len(g)),a.T@b/n)
    w=transform.T@reg
    assert np.linalg.norm(w)<=1/np.sqrt(LAMBDA) and np.all(np.linalg.norm(w,axis=1)>0)
    assert ALPHA*5/np.sqrt(LAMBDA)*1.001<4.e-8
    z=f@transform
    linear=z@w
    np.testing.assert_allclose(linear,f@reg,atol=1.e-13,rtol=1.e-12)
    regular=LAMBDA*np.sum(w*w)
    r=linear[:n]-b
    loss=np.sum(r*r)/n+regular
    err=np.linalg.norm(z[:n].T@r/n+LAMBDA*w)
    # Only for the reported data-dependent estimate. A uniform upper bound uses 1.
    lip=TAU*np.sqrt(np.linalg.eigvalsh(g)[-1])
    gap=(lip*np.linalg.norm(w))**2+(lip*np.linalg.norm(r)/np.sqrt(n)+err)**2/LAMBDA
    assert err<1.e-10 and gap<.001
    # All prefixes of every sample. Absolute products dominate a signed partial sum.
    point=TAU*(abs(z[t:])@abs(w))
    winner=linear[t:].argmax(1)
    predicted=y[t:].argmax(1)
    pick=np.arange(len(winner))
    runner=(linear[t:]+point).copy()
    runner[pick,winner]=-np.inf
    safe=linear[t:][pick,winner]-point[pick,winner]>runner.max(1)
    count=np.sum((winner==predicted)&safe)
    indices=np.arange(t,len(y)) if all_rows else np.linspace(t,len(y)-1,24,dtype=int)
    # Stream chunks, with all 1024 learned rows and alternating pressure levels.
    parts=[]
    for start in range(0,len(indices),128):
        idx=indices[start:start+128]
        updates=z[idx,None,:]*w.T[None,:,:]
        args=TABLE.tobytes()+np.float64(ALPHA).tobytes()+updates.tobytes()
        buf=subprocess.run([str(exe)],input=args,env={**os.environ,"OMP_NUM_THREADS":"4"},
                           stdout=subprocess.PIPE,check=True).stdout
        parts.append(np.frombuffer(buf,dtype=np.float64).reshape(len(idx),w.shape[1],4))
    out=np.vstack(parts)
    assert np.all(np.isfinite(out))
    assert out[:,:,1].max()<4e-8 and out[:,:,3].max()<DELTA
    actual=out[:,:,0]
    diff=np.abs(actual-linear[indices])
    k=indices-t
    m=actual.argmax(1)
    total=int(np.sum(m==predicted[k]))
    changes=np.sum(m!=winner[k])
    return dict(task=task,train=n,test=len(pick),features=f.shape[1],slots=N,
                weights=w.size,linear_objective=loss,normal_equation_residual=err,
                lipschitz=lip,estimated_gap_upper=gap,linear_correct=int(np.sum(winner==predicted)),
                gap_safe=int(safe.sum()),safe_correct=int(count),replayed=len(k),physical_correct=total,
                changed=int(changes),outside_point_bound=int(np.sum(diff>point[k])),
                max_error=float(diff.max()),max_radius=float(out[:,:,1].max()),
                max_local_slope_error=float(out[:,:,3].max()),
                min_first_weight_multiplier=float(out[:,:,2].min()),
                max_first_weight_multiplier=float(out[:,:,2].max()))


def run(data,all_rows,stable):
    with tempfile.TemporaryDirectory() as tmp:
        exe=Path(tmp)/"replay"
        subprocess.run(["g++","-std=c++17","-O3","-ffp-contract=off","-fopenmp",
                        str(ROOT/("stable.cpp" if stable else "replay.cpp")),"-o",str(exe)],check=True)
        records=[]
        for name in ("av","har","digits"):
            row=fit(data,exe,name,all_rows)
            print(row,flush=True)
            records.append(row)
        return records


if __name__=="__main__":
    assert __debug__
    stable="--stable" in sys.argv
    path=ROOT/("stable.csv" if stable else ("sample.csv" if "--sample" in sys.argv else "full.csv"))
    assert not (stable and "--sample" in sys.argv)
    if len(sys.argv)>1:
        actual=run(sys.argv[1],"--sample" not in sys.argv,stable)
        if "--write" in sys.argv:
            with path.open("w") as f:
                w=csv.DictWriter(f,list(actual[0]),lineterminator="\n")
                w.writeheader()
                w.writerows(actual)
    with path.open() as f:
        saved=list(csv.DictReader(f))
    assert [r['task'] for r in saved]==['av','har','digits']
    assert sum(int(r["test"]) for r in saved)==3847
    assert sum(int(r["weights"]) for r in saved)==20480
    assert all(float(r["estimated_gap_upper"])<.001 for r in saved)
    if len(sys.argv)==1:
        for source in ("full.csv", "stable.csv"):
            with (ROOT/source).open() as f:
                records=list(csv.DictReader(f))
            assert len(records)==3
            for row, ref in zip(records, saved, strict=True):
                for key in ("task","train","test","features","weights","linear_correct","gap_safe"):
                    assert row[key]==ref[key]
                assert row["test"]==row["replayed"]
                assert row["linear_correct"]==row["physical_correct"] and int(row["changed"])==0
                assert int(row["outside_point_bound"])==0 and float(row["max_radius"])<4e-8
                assert float(row["max_error"]) < (2e-7 if source=="stable.csv" else 2.1e-4)
            assert sum(int(r["gap_safe"]) for r in records)==3831
    if len(sys.argv)>1:
        for r,t in zip(saved,actual,strict=True):
            if stable:
                assert t["max_error"]<2.e-7 and t["outside_point_bound"]==0
                assert t["changed"]==0 and abs(float(r["max_error"])-t["max_error"])<1.e-10
            for k,v in t.items():
                if isinstance(v,(str,int)):
                    assert r[k]==str(v)
                else:
                    assert abs(float(r[k])-v)<1.e-6
    print("Checked",path)
