"""A common-offset channel plus two reference pulses for calibrated score transport."""
import os
import csv
import subprocess
import tempfile
from pathlib import Path
import sys

import numpy as np

from implicit.cell import TABLE
from solve.openloop import sequences
from solve.quant import Q, decode
from write.lift import initialize

ROOT=Path(__file__).resolve().parent
ALPHA=1.5e-6
N=1024


def drives(data):
    blocks=[]
    pulses=[np.array([0.,-.5])]
    for task in ("av","har","digits"):
        _,lab,ref,mean,h,ratio,sigma,v,_,_=sequences(data,task,ROOT.parent/"solve")
        scores,_=decode(h,65536,ratio,v,sigma,mean,'q24')
        y=np.rint(scores/sigma*Q)/Q
        assert np.max(abs(y))<=.125
        np.testing.assert_array_equal(ref.argmax(1),y.argmax(1))
        a=(initialize(y)/.015)**64
        u=-.5*(a/(1+a))+ALPHA*y
        classes=np.eye(y.shape[1],dtype=bool)[y.argmax(1)]
        np.testing.assert_array_equal(u<-.25,classes)
        assert np.max(abs(u+.5*classes))<=2e-7
        blocks.append((task,y,lab.argmax(1)))
        pulses.append(u.ravel())
    stream=np.concatenate(pulses)
    assert len(stream)==23444
    return blocks,stream


def run(data,folder):
    jobs,u=drives(data)
    exe=folder/"scores"
    subprocess.run(["g++","-std=c++17","-ffp-contract=off","-O3","-fopenmp",
                    str(ROOT/"scores.cpp"),"-o",str(exe)],check=True)
    ans=subprocess.run([str(exe),str(N)],input=TABLE.tobytes()+u.tobytes(),
                       env={**os.environ, "OMP_NUM_THREADS":"4"},
                       stdout=subprocess.PIPE,check=True)
    output=np.frombuffer(ans.stdout,dtype=np.float64).reshape(len(u),4)
    assert np.isfinite(output).all() and np.max(output[:,2])<=3.148e-7
    assert np.max(output[:,3])<8e-6 and np.max(abs(output[:,1]-1))<=.00823
    assert output[0,0]>-.25 and output[1,0]<-.25
    offset=2
    records=[]
    for task,y,labels in jobs:
        batch=output[offset:offset+y.size]
        offset+=y.size
        last=batch[:,0].reshape(y.shape)
        high=(last<-.25).astype(int)
        assert (high.sum(1)==1).all()
        ref=y.argmax(1)
        np.testing.assert_array_equal(ref,high.argmax(1))
        recovered=(last-output[:2,0][high])/ALPHA
        raw=(last+.5*high)/ALPHA
        error=abs(recovered-y)
        assert np.all(error<.00823*abs(y)+1e-8)
        ordered=np.sort(y,axis=1)
        bound=.00823*abs(y)+1e-8
        best=(y-bound)[np.arange(len(y)),ref]
        runner=np.max(np.where(high,-np.inf,y+bound),axis=1)
        flags=best>runner
        assert (recovered[flags].argmax(1)==ref[flags]).all()
        records.append(dict(task=task,rows=len(y),lanes=y.size,depth=N,
            min_score_gap=np.min(ordered[:,-1]-ordered[:,-2]),
            mode_changes=int(np.sum(ref!=high.argmax(1))),
            raw_changes=int(np.sum(ref!=raw.argmax(1))),
            recovered_changes=int(np.sum(ref!=recovered.argmax(1))),
            guaranteed_by_gap=int(flags.sum()),
            correct=int(np.sum(ref==labels)),raw_max_error=np.max(abs(raw-y)),
            recovered_max_error=np.max(error),recovered_rmse=np.sqrt(np.mean(error**2)),
            min_slope=np.min(batch[:,1]),max_slope=np.max(batch[:,1])))
    assert offset==len(output)
    return records


def check(rows):
    assert [r["task"] for r in rows]==["av","har","digits"]
    assert sum(int(r["rows"]) for r in rows)==3847
    assert sum(int(r["lanes"]) for r in rows)==23442
    for r in rows:
        assert int(r["depth"])==N and int(r["mode_changes"])==0
        assert 0<=int(r["guaranteed_by_gap"])<=int(r["rows"])-int(r["recovered_changes"])
        assert .99184<float(r['min_slope'])<=float(r["max_slope"])<1.00823
        assert 0<=float(r["recovered_rmse"])<=float(r["recovered_max_error"])<.00103


if __name__=="__main__":
    assert __debug__
    path=ROOT/"scores.csv"
    if len(sys.argv)>1:
        with tempfile.TemporaryDirectory() as folder:
            fresh=run(Path(sys.argv[1]),Path(folder))
        check(fresh)
        if '--write' in sys.argv:
            with path.open('w') as f:
                w=csv.DictWriter(f,list(fresh[0]),lineterminator='\n')
                w.writeheader()
                w.writerows(fresh)
    with path.open() as f:
        rows=list(csv.DictReader(f))
    check(rows)
    if len(sys.argv)>1:
        for a,b in zip(rows,fresh,strict=True):
            for k,v in b.items():
                if isinstance(v,(str,int)):
                    assert a[k]==str(v)
                else:
                    assert abs(float(a[k])-v)<2e-6
    print("Graded relay rows",rows)
