"""One live local implicit cell. Compare two reads, a controlled tail, and no steering."""
import csv
import os
from pathlib import Path
import subprocess
import tempfile
import sys

import numpy as np
from scipy.linalg import hadamard
from distributed.fit import LAMBDA,N
from entropy.study import features
from flow.paired import load
from implicit.cell import TABLE
from onset.margin import witness

ROOT=Path(__file__).resolve().parent
TASKS=("av","har","digits")
PEAKS=("q_step","h_observer","q_prefix","drive","fast","slow","tail_drive",
       "free_fallback","tail_approx","read_peak")


def batch(exe,row,scale,bias):
    arg=TABLE.tobytes()+np.array([scale,bias],dtype="<f8").tobytes()+row.astype("<f8").tobytes()
    result=subprocess.run([exe],input=arg,stdout=subprocess.PIPE,check=True,
                          env={**os.environ,"OMP_NUM_THREADS":"4"})
    out=np.frombuffer(result.stdout,dtype="<f8").reshape(-1,22)
    assert np.all(np.isfinite(out))
    return out


def probe(exe):
    rng=np.random.default_rng(879)
    terms=rng.normal(size=(36,N))
    terms[0]=0.
    terms[1]=1./N
    terms[2]=(-1.)**np.arange(N)/N
    terms[3:]/=abs(terms[3:]).sum(1,keepdims=True)
    scale=.04
    out=batch(exe,terms,scale,0.)
    error=np.max(abs(out[:,2]-terms.sum(1)))
    assert error<1.e-9
    # One directional derivative through the closed plant, with steering recomputed.
    d=rng.uniform(-1.,1.,size=terms.shape)/N
    eps=2.e-5
    m=batch(exe,terms-eps*d,scale,0.)
    a=batch(exe,terms+eps*d,scale,0.)
    fd=(a[:,2]-m[:,2])/(2*eps)
    deviation=np.max(abs(fd-d.sum(1)))
    assert deviation<1.e-6
    print("Value and derivative errors",error,deviation)


def design(data,name):
    result=witness(data,name)
    x,y,_,n,t=load(data,name,13)
    f=features(x,n,name)
    a=f[:n]
    h=hadamard(N,dtype=float)[:a.shape[1]]/32
    w=h.T@np.linalg.solve(a.T@a/n+LAMBDA*np.eye(len(h)),a.T@y[:n]/n)
    z=f[t:]@h
    scale=.017/np.sqrt(1.+25.*np.linalg.norm(w,axis=0).max()**2)
    assert list(scale.as_integer_ratio())==result["scale_ratio"]
    scale*=.05/.017
    return z,w,y[t:].argmax(1),scale,result


def packed(codes,b):
    raw=codes.astype(np.uint32)
    assert np.array_equal(codes,raw) and raw.max()<2**b
    bits=(raw.ravel()[:,None]>>np.arange(b,dtype=np.uint32))&1
    blob=np.packbits(bits.astype('u1'),bitorder='little')
    unpacked=np.unpackbits(blob,bitorder='little')[:bits.size].reshape(bits.shape)
    rebuilt=(unpacked.astype(np.uint32)@np.left_shift(1,np.arange(b,dtype=np.uint32))).reshape(raw.shape)
    assert np.array_equal(rebuilt,raw)
    return .025*(2.*rebuilt/(2**b-1)-1.),len(blob)


def trial(exe,data,name):
    z,w,truth,scale,record=design(data,name)
    ref=z@w
    idx=ref.argmax(1)
    results=[]
    for bias in (0.,8.e-13):
        rows=[]
        for i in range(0,len(z),128):
            terms=z[i:i+128,None,:]*w.T[None,:,:]
            rows.append(batch(exe,terms,scale,bias))
        out=np.vstack(rows).reshape(*ref.shape,22)
        peaks=dict(zip(PEAKS,out[:,:,[7,8,9,10,11,12,13,15,16,17]].max((0,1)),strict=True))
        assert peaks["q_step"]<1.e-11 and peaks["h_observer"]<1.e-10
        assert peaks["tail_approx"]<1.e-10 and peaks["drive"]<.14
        assert peaks["fast"]<.02917 and peaks["slow"]<.02
        assert peaks["free_fallback"]==0.
        pred={"fast_pair":(out[:,:,0],0),"fast_pair23":(out[:,:,1],0),
              "tail":(out[:,:,2],0),"free":(out[:,:,14],0)}
        for bits in range(16,20):
            decoded,count=packed(out[:,:,3+bits-16],bits)
            pred["tail"+str(bits)]=(decoded/(.45*scale),count)
        for mode,(scores,count) in pred.items():
            chosen=scores.argmax(1)
            err=np.max(abs(scores-ref))
            changed=np.sum(chosen!=idx)
            if mode in ("tail19","fast_pair23","tail","fast_pair"):
                assert not changed
            if mode=="tail19":
                limit=(N*1.e-11+1.e-10+(.025/(2**19-1)+1.e-13)/.45)/scale
                assert err<limit and 2*limit<record["margin_lower"]
            results.append(dict(task=name,bias=bias,mode=mode,scale=scale,rows=len(z),
                         streams=ref.size,correct=int(np.sum(chosen==truth)),changed=int(changed),
                         max_error=err,packed_bytes=count,**peaks))
        print(name,bias,peaks,[(r['mode'],r['changed']) for r in results[-8:]],flush=True)
    return results


def check(rows):
    assert len(rows)==48
    for mode in ("tail","fast_pair","tail19","fast_pair23"):
        selected=[r for r in rows if r["mode"]==mode]
        assert len(selected)==6 and all(not int(r["changed"]) for r in selected)
        assert sum(int(r["streams"]) for r in selected)==46884
        assert sum(int(r["correct"]) for r in selected)==6736
    assert all(float(r["q_step"])<1.e-11 and float(r["fast"])<.02917 for r in rows)


if __name__=="__main__":
    assert __debug__
    dst=ROOT/"replay.csv"
    if len(sys.argv)>1:
        generated=[]
        with tempfile.TemporaryDirectory() as tmp:
            exe=Path(tmp)/"slot"
            subprocess.run(["g++","-std=c++17","-O3","-fopenmp","-ffp-contract=off",
                            ROOT/"slot.cpp","-o",exe],check=True)
            probe(exe)
            if sys.argv[1]!="--probe":
                for name in TASKS:
                    generated.extend(trial(exe,sys.argv[1],name))
        if "--write" in sys.argv:
            check(generated)
            with dst.open("w") as stream:
                csvout=csv.DictWriter(stream,list(generated[0]),lineterminator="\n")
                csvout.writeheader()
                csvout.writerows(generated)
    records=list(csv.DictReader(dst.read_text().splitlines()))
    check(records)
    if len(sys.argv)>1 and generated:
        for r,g in zip(records,generated,strict=True):
            for k,v in g.items():
                if isinstance(v,(float,np.floating)):
                    assert abs(float(r[k])-v)<1.e-9
                else:
                    assert r[k]==str(v)
    print("Verified 48 readout comparisons")
