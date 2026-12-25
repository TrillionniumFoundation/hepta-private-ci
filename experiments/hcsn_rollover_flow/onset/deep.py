"""Exact additive distributed solution on two first-tick quote rails."""
import csv
import os
from pathlib import Path
import subprocess
import sys
import tempfile

import numpy as np
from scipy.linalg import hadamard
from distributed.fit import N,LAMBDA
from implicit.cell import TABLE
from entropy.study import features
from flow.paired import load
from onset.protocol import transmit

ROOT=Path(__file__).resolve().parent
MODES=["ideal","bias","fp32","q20","q24","repair40","repair40bias"]
EPS=[0.,1.e-13,2.**-27,.125/(2**20-1),.125/(2**24-1),0.,1.e-13]


def run_batch(exe,parts,scale):
    packet=TABLE.tobytes()+np.float64(scale).tobytes()+parts.tobytes()
    out=subprocess.run([exe],input=packet,stdout=subprocess.PIPE,check=True,
                       env={**os.environ,"OMP_NUM_THREADS":"4"})
    return np.frombuffer(out.stdout,dtype=np.float64).reshape(-1,len(MODES),4)


def probe(exe):
    z=np.linspace(-1.,1.,17)
    scale=.012
    a=np.zeros((len(z),N))
    a[:,-1]=z
    res=run_batch(exe,a,scale)
    np.testing.assert_allclose(res[:,0,0],transmit(z,scale),rtol=0.,atol=2.e-10)
    assert np.all(res[:,0,1]<.02)
    return float(np.max(abs(res[:,0,0]-z)))


def trial(exe,data,name):
    x,y,_,n,t=load(data,name,13)
    f=features(x,n,name)
    a=f[:n]
    h=hadamard(N,dtype=float)[:a.shape[1]]/32
    w=h.T@np.linalg.solve(a.T@a/n+LAMBDA*np.eye(len(h)),a.T@y[:n]/n)
    # Public norm bounds determine scale without using test accuracy or test samples.
    scale=.017/np.sqrt(1.+25.*np.linalg.norm(w,axis=0).max()**2)
    assert .017+8*N*max(EPS)<.02
    z=f[t:]@h
    assert np.max(np.linalg.norm(z,axis=1))<=5
    ref=z@w
    pred=ref.argmax(1)
    truth=y[t:].argmax(1)
    v=np.sort(ref,axis=1)
    margin=v[:,-1]-v[:,-2]
    vals=[]
    for i in range(0,len(z),128):
        terms=z[i:i+128,None,:]*w.T[None,:,:]
        vals.append(run_batch(exe,terms,scale))
    vals=np.concatenate(vals).reshape(len(z),w.shape[1],len(MODES),4)
    assert np.isfinite(vals).all()
    records=[]
    for j,mode in enumerate(MODES):
        out=vals[:,:,j,:]
        score=out[:,:,0]
        win=score.argmax(1)
        err=float(np.max(abs(score-ref)))
        budget=8*N*EPS[j]/scale
        if mode.startswith("repair"):
            budget=N*(12*EPS[j]+.16/(2**32-1))/scale
        assert err<=budget+1.e-8 and out[:,:,1].max()<.02
        if mode=="ideal":
            assert err<1.e-8
        protected=margin>2*(budget+1.e-8)
        assert np.all(pred[protected]==win[protected])
        records.append(dict(task=name,mode=mode,rows=len(z),lanes=ref.size,
            correct=int(np.sum(win==truth)),changed=int(np.sum(pred!=win)),scale=scale,
            separated=int(protected.sum()),max_error=err,ideal_limit=budget,
            max_drive_offset=out[:,:,1].max(),max_hop_error=out[:,:,3].max(),
            both_active=int(out[:,:,2].sum()),sign_routed=int(ref.size*N-out[:,:,2].sum())))
    return records


def run(data=None):
    results=[]
    with tempfile.TemporaryDirectory() as tmp:
        exe=Path(tmp)/"deep"
        subprocess.run(["g++","-std=c++17","-O3","-fopenmp","-ffp-contract=off",
                        ROOT/"deep.cpp","-o",exe],check=True)
        print("Independent cross-check",probe(exe))
        if data:
            for name in ("av","har","digits"):
                results.extend(trial(exe,data,name))
                print(name,[(r["mode"],r["changed"],r["max_error"]) for r in results[-len(MODES):]],flush=True)
    return results


def check(records):
    assert len(records)==21
    for mode in MODES:
        group=[r for r in records if r["mode"]==mode]
        assert sum(int(r["lanes"]) for r in group)==23442
        assert sum(int(r["rows"]) for r in group)==3847
        for r in group:
            assert int(r["sign_routed"])+int(r["both_active"])==N*int(r["lanes"])
            assert int(r["changed"])<=int(r["rows"])-int(r["separated"])
            assert float(r["max_error"])<=float(r["ideal_limit"])+1.e-8
            if mode=="ideal" or mode.startswith("repair"):
                assert int(r["changed"])==0 and int(r["separated"])==int(r["rows"])


if __name__=="__main__":
    assert __debug__
    path=ROOT/"deep.csv"
    if len(sys.argv)>1:
        generated=run(None if sys.argv[1]=="--probe" else sys.argv[1])
        if "--write" in sys.argv:
            check(generated)
            with path.open("w") as stream:
                w=csv.DictWriter(stream,list(generated[0]),lineterminator="\n")
                w.writeheader()
                w.writerows(generated)
    saved=list(csv.DictReader(path.read_text().splitlines()))
    check(saved)
    if len(sys.argv)>1 and generated:
        for row,old in zip(generated,saved,strict=True):
            for key,v in row.items():
                if isinstance(v,(float,np.floating)):
                    assert abs(float(old[key])-v)<1.e-8,key
                else:
                    assert str(v)==old[key],key
