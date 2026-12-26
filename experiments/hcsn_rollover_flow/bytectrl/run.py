"""Matched feature-budget gates for causal byte probabilities. No source export."""
from causal import run as base
import argparse
import csv
import ctypes as ct
from pathlib import Path
import subprocess
import tempfile
import time
import numpy as np

ROOT = Path(__file__).resolve().parent
CLOCK = time.perf_counter
CONTROLS = ('lif','lif_voltage','attention')
GRID = dict(static=(0.,),**base.GRID,lif=(.05,.2,.5,1.),lif_voltage=(.05,.2,.5,1.),
            attention=(.0,1.,4.,16.))


def compile_controls(td):
    dest=Path(td)/'controls.so'
    subprocess.run(['g++','-O3','-ffp-contract=off','-std=c++17','-fPIC','-shared',
                    str(ROOT/'controls.cpp'),'-o',str(dest)],check=True)
    lib=ct.CDLL(str(dest))
    lib.controls.argtypes=[ct.c_void_p,ct.c_int,ct.c_int,ct.c_double,ct.c_void_p]
    lib.controls.restype=None
    return lib


def control(lib,rows,key,param):
    assert rows.flags['C_CONTIGUOUS'] and rows.dtype==np.float64
    out=np.empty((len(rows),2))
    lib.controls(rows.ctypes.data,len(rows),CONTROLS.index(key),param,out.ctypes.data)
    return out


class Gate(base.Task):
    def __init__(self,rows,controls):
        super().__init__(rows)
        self.controls=controls

    def design(self,lib,key,param,stats=None):
        if key not in CONTROLS:
            return super().design(lib,key,param,stats)
        z=np.c_[self.z,control(self.controls,self.rows,key,param)[self.can]]
        if stats is None:
            stats=(z.mean(0),np.maximum(z.std(0),1.e-8))
        return np.c_[np.ones(len(z)),(z-stats[0])/stats[1]],stats


def check(lib):
    rng=np.random.default_rng(901)
    x=np.zeros((300,10))
    x[:,1]=np.arange(len(x))%100
    x[:,9]=rng.uniform(-1,1,len(x))
    changed=x.copy()
    changed[137:,9]*=-1
    for key in CONTROLS:
        for param in GRID[key]:
            states=control(lib,x,key,param)
            np.testing.assert_array_equal(states[:138],control(lib,changed,key,param)[:138])
            for seg,z in zip(np.split(x[:,9],3),np.split(states,3)):
                v=trace=spike=0.
                padded=np.r_[0.,0.,seg]
                for t in range(len(seg)):
                    if key=='attention':
                        if t==0:
                            ref=[0.,0.]
                        else:
                            j=np.arange(max(0,t-32),t)
                            q=padded[t:t+2]
                            k=np.c_[padded[j],padded[j+1]]
                            value=np.c_[padded[j+2],padded[j+1]]
                            weight=np.exp(param*(k@q))
                            ref=(weight/weight.sum())@value
                    else:
                        ref=[spike if key=='lif' else v,trace]
                        v=.8*v+seg[t]
                        spike=float(v>=param)
                        v-=param*spike
                        trace=.946*trace+.054*spike
                    assert np.max(np.abs(z[t]-ref))<1.e-12


def run(root,out,lib,controls):
    check(controls)
    base.verify(lib)
    raw,lengths,roles,ids,meta=base.corpus(root)
    with (base.HOME/'partitions.csv').open() as f:
        expected=list(csv.DictReader(f))
    assert [r['sha256'] for r in meta]==[r['sha256'] for r in expected]
    cuts=np.r_[0,np.cumsum([lengths[roles==i].sum()for i in range(4)])]
    t=CLOCK()
    rows=base.features(lib,raw,lengths,roles,32768)
    shared_s=CLOCK()-t
    calibration=Gate(rows[cuts[1]:cuts[2]],controls)
    validation=Gate(rows[cuts[2]:cuts[3]],controls)
    grid=[];selected={}
    for key,params in GRID.items():
        candidates=[]
        for p in params:
            t=CLOCK()
            fit=calibration.fit(lib,key,p)
            loss=validation.test(lib,key,p,fit)[validation.score].mean()
            duration=CLOCK()-t
            assert len(fit[0])==(5 if key=='static' else 7)
            grid.append(dict(gate=key,parameter=p,coefficients=len(fit[0]),
                             val_bpb=loss,fit_and_val_s=duration))
            candidates.append((loss,p,fit))
        selected[key]=min(candidates,key=lambda item:item[0])
        print(key,selected[key][:2],flush=True)
    base.save(out,'validation',grid)
    test=Gate(rows[cuts[3]:],controls)
    assert test.score.sum()==577693
    crates=ids[cuts[3]:]
    cases=[];summary=[]
    with (base.HOME/'results.csv').open() as f:
        previous={r['gate']:float(r['bpb']) for r in csv.DictReader(f)
                  if r['reset']==r['gate_reset']=='32768' and r['start']=='0' and r['end']=='32768'}
    for key,(val,p,fit) in selected.items():
        timings=[]
        for _ in range(4):
            t=CLOCK()
            loss=test.test(lib,key,p,fit)
            timings.append(CLOCK()-t)
        bpb=loss[test.score].mean()
        if key in previous:
            np.testing.assert_allclose(bpb,previous[key],rtol=1.e-6)
        gridtime=sum(r['fit_and_val_s']for r in grid if r['gate']==key)
        rec=dict(gate=key,parameter=p,val_bpb=val,test_bpb=bpb,fit_grid_s=gridtime,
                 score_median_s=np.median(timings[1:]),shared_features_s=shared_s)
        length=test.rows[:,1]
        for lo,hi in ((0,1024),(1024,8192),(8192,32768)):
            idx=test.score&(length>=lo)&(length<hi)
            rec[f'bpb_{lo}_{hi}']=loss[idx].mean()
        summary.append(rec)
        print(rec,flush=True)
        for group in np.unique(crates):
            idx=(crates==group)&test.score
            cases.append(dict(gate=key,crate=group,n=idx.sum(),bpb=loss[idx].mean()))
    base.save(out,'results',summary)
    base.save(out,'crates',cases)


if __name__=='__main__':
    ap=argparse.ArgumentParser()
    ap.add_argument('root',type=Path)
    ap.add_argument('--output',type=Path,default=ROOT)
    args=ap.parse_args()
    args.output.mkdir(exist_ok=True,parents=True)
    with tempfile.TemporaryDirectory() as td:
        run(args.root,args.output,base.compile_lib(td),compile_controls(td))
