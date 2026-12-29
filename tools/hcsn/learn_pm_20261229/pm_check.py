"""Run independent C++ checks on all recorded circuits and each valid score."""
import argparse
import json
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
from pm import (ETT,HERE,EXPERTS,LEADS,METHODS,WINDOW,STRIDE,N,check,np,sha)
from pm_score import readback,causal_probes
from independent import FLAGS
from base_check import KERNEL

LABELS=('mass','kkt','analytic','native','old','hourly','base_unclipped','base_clipped',
        'alpha','delta','surrogate','same_hidden')


def scalar(z,actual,mask,kpis):
    code=HERE/'pm_scalar.cpp'
    frames=len(z)
    data=np.concatenate((z,actual[...,None],mask[...,None]),axis=-1).astype('<f8')
    check(data.shape==(frames,3,101),'C++ input')
    with TemporaryDirectory() as d:
        exe=Path(d)/'check'
        subprocess.run(['g++',*FLAGS,str(code),'-o',str(exe)],check=True)
        run=subprocess.run([str(exe)],input=data.tobytes(),stdout=subprocess.PIPE,timeout=90,check=True)
    result=np.frombuffer(run.stdout,dtype='<f8')
    check(np.isfinite(result).all() and result[0]==frames,'output')
    summary=result[1:].reshape(3,41)
    check(np.array_equal(summary[:,0],mask.sum(axis=0)),'scored')
    errors=summary[:,1:13].max(axis=0)
    gap=float(np.max(abs(summary[:,13:]-kpis)))
    return dict(cpp=sha(code.read_bytes()),steps=frames,kkt_coordinates=frames*3*12,
                scores=kpis.size,error=dict(zip(LABELS,errors.tolist())),max_score_error=gap,
                passed=bool(np.max(errors)<1e-9 and gap<1e-12))


def primitives(filled,z):
    original=(ETT/'independent.cpp').read_bytes()
    old=b'x[671+h-24][k]'
    check(sha(original)==KERNEL and original.count(old)==1,'input kernel')
    variant=original.replace(old,b'x[671+h-(h==24?48:24)][k]')
    peaks=np.zeros(10)
    scaled=np.zeros(10)
    loc=spread=0.
    with TemporaryDirectory() as d:
        src=Path(d)/'base.cpp'
        src.write_bytes(variant)
        exe=Path(d)/'base'
        subprocess.run(['g++',*FLAGS,str(src),'-o',str(exe)],check=True)
        for j in range(0,N,16):
            ids=np.arange(j,min(N,j+16))
            batch=filled[ids[:,None]*STRIDE+np.arange(WINDOW)]
            r=subprocess.run([str(exe)],input=batch.tobytes(),stdout=subprocess.PIPE,timeout=90,check=True)
            columns=np.frombuffer(r.stdout,dtype='<f8').reshape(len(ids),32,7)
            check(np.isfinite(columns).all(),'candidate outputs')
            loc=max(loc,float(np.max(abs(columns[:,0:1,0]-z[ids,:,0]))))
            spread=max(spread,float(np.max(abs(columns[:,1:2,0]-z[ids,:,1]))))
            expected=z[ids,:,2:12]
            err=abs(columns[:,2:,0].reshape(len(ids),3,10)-expected)
            peaks=np.maximum(peaks,err.max(axis=(0,1)))
            scaled=np.maximum(scaled,(err/(1+abs(expected))).max(axis=(0,1)))
    return dict(kernel=KERNEL,cpp=sha(variant),values=N*3*10,location=loc,spread=spread,
                absolute=dict(zip(EXPERTS[:10],peaks.tolist())),scaled=dict(zip(EXPERTS[:10],scaled.tolist())),
                passed=bool(max(np.max(scaled),loc,spread)<1e-9))


def cross(inputs,private,receipt,scores):
    meta,z,raw,mask,y,p=readback(inputs,private,receipt)
    result=json.loads(scores.read_bytes())
    check(result['issued']==sha(receipt.read_bytes()),'results')
    scales=np.column_stack([result['scores'][name]['leads'] for name in METHODS])
    _,filled=causal_probes(inputs,z,meta)
    return dict(issue=result['issued'],results=sha(scores.read_bytes()),flags=FLAGS,leads=LEADS,
                coefficients=scalar(z,raw,mask,scales),candidates=primitives(filled,z),
                reran_backbone=False,reran_hia=False)


if __name__=='__main__':
    cli=argparse.ArgumentParser(description=__doc__)
    for name in ('inputs','private','receipt','scores'):cli.add_argument(name,type=Path)
    v=cli.parse_args()
    print(json.dumps(cross(v.inputs,v.private,v.receipt,v.scores),indent=2,sort_keys=True,allow_nan=False))
