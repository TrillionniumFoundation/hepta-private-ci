"""Separate shared and repeat-specific squared voltage increments under recorded common current."""
import argparse
import hashlib
import io
import json
from pathlib import Path
import re
import zipfile
import numpy as np

FREQ=5000.
LAGS=(1,2,5)
TOL=(2,5,10)


def path_metrics(current,voltage):
    ns,repeats=voltage.shape
    assert repeats==4
    invalid=(voltage< -85)|(voltage> -45)|~np.isfinite(voltage)
    for j in range(repeats):
        v=voltage[:,j]
        for pos in np.flatnonzero((v[:-1]<-20)&(v[1:]>=-20))+1:
            invalid[max(0,pos-25):min(ns,pos+76),j]=True
    vb=np.r_[0,invalid.any(1).cumsum()]
    current_range=np.ptp(current,axis=1)
    abs_i=np.r_[0.,abs(current).mean(1).cumsum()]
    result={}
    for lag in LAGS:
        stride=round(lag*FREQ/1000)
        start=np.arange(0,ns-stride,stride)
        end=start+stride
        good=(vb[end+1]==vb[start])&((abs_i[end+1]-abs_i[start])/(stride+1)>5)
        delta=(voltage[start]-voltage[end])/20
        initial_spread=np.ptp(voltage[start],axis=1)
        square=(delta**2).mean(1)/lag
        within=np.var(delta,axis=1,ddof=1)/lag
        shared=(delta.sum(1)**2-(delta**2).sum(1))/(repeats*(repeats-1)*lag)
        assert np.max(abs(square-within-shared))<1e-12
        by={}
        for threshold in TOL:
            bad_i=np.r_[0,(current_range>threshold).cumsum()]
            inputs_matched=(bad_i[end+1]==bad_i[start])
            for key,margins in [('all',np.ones(len(start),bool)),('initial_1mV',initial_spread<=1)]:
                ok=good & inputs_matched & margins
                if not ok.any():
                    by[f'{threshold}_{key}']=dict(count=0)
                    continue
                t,w,s=[float(z[ok].mean()) for z in [square,within,shared]]
                by[f'{threshold}_{key}']=dict(count=int(ok.sum()),total=t,within=w,shared=s,
                                                within_fraction=w/t,shared_fraction=s/t)
        result[str(lag)]=by
    return dict(recorded_current_max_range_pA=float(current_range.max()),
                recorded_current_median_range_pA=float(np.median(current_range)),
                raw_samples_per_repeat=ns,lag_ms=result)


def main():
    ap=argparse.ArgumentParser()
    ap.add_argument('--archive',type=Path,required=True)
    ap.add_argument('--output',type=Path,required=True)
    args=ap.parse_args()
    with args.archive.open('rb') as f:assert hashlib.file_digest(f,'sha256').hexdigest()=='fe228e9794bb9825f5e8e914d48eae9a3f4fdbad8023e00fe45f1d6b248dd95d'
    metrics={}
    with zipfile.ZipFile(args.archive) as z:
        names=sorted(n for n in z.namelist() if re.fullmatch(r'ChallengeA/training/[0-9]{2}-[0-9]+[.]voltage',n))
        groups={}
        for n in names:
            groups.setdefault(Path(n).stem.split('-')[0],[]).append(n)
        assert len(groups)==8
        for g,paths in sorted(groups.items()):
            assert len(paths)==4
            rr=[np.loadtxt(io.BytesIO(z.read(n))) for n in paths]
            for r in rr:
                assert len(r)==len(rr[0]) and np.array_equal(r[:,0],rr[0][:,0])
                assert r.shape[1]==3 and np.all(np.diff(r[:,0])==1)
            metrics[g]=path_metrics(np.stack([r[:,1] for r in rr],1),np.stack([r[:,2] for r in rr],1))
    macro={}
    for h in LAGS:
        cells={}
        for tol in TOL:
            for lab in ['all','initial_1mV']:
                key=f'{tol}_{lab}'
                rr=[v['lag_ms'][str(h)][key] for v in metrics.values()]
                rr=[v for v in rr if v['count']>0]
                t,w,s=[float(np.mean([p[q] for p in rr])) if rr else None for q in ['total','within','shared']]
                cells[key]=dict(groups=len(rr),intervals=sum(v['count'] for v in rr),total=t,within=w,shared=s,
                                shared_fraction=s/t if rr else None,within_fraction=w/t if rr else None)
        macro[str(h)]=cells
    args.output.write_text(json.dumps(dict(groups=metrics,macro=macro),separators=(',',':'),allow_nan=False)+'\n')
    for h,v in macro.items():print(h,v['2_all'],v['2_initial_1mV'])


if __name__=='__main__':
    main()
