"""External fixed-weight check on EPFL Challenge B rat long-step recordings."""
import argparse
import hashlib
import io
import json
from pathlib import Path
import re
import zipfile

import numpy as np

from force_fit import arrays,scores


def locate(i,rate):
    step=round(.01*rate)
    n=len(i)//step
    block=np.median(i[:n*step].reshape(n,step),axis=1)
    a1=np.r_[0.,block.cumsum()]
    a2=np.r_[0.,(block*block).cumsum()]
    def sse(lo,hi):
        return (a2[hi]-a2[lo])-(a1[hi]-a1[lo])**2/(hi-lo)
    best=(np.inf,0,0)
    for a in range(10,n-55+1):
        ends=np.arange(a+45,n-9)
        if not len(ends):continue
        cost=sse(0,a)+sse(a,ends)+sse(ends,n)
        j=np.argmin(cost)
        if cost[j]<best[0]:best=(cost[j],a,int(ends[j]))
    _,a,b=best
    if a==b:return None
    level=np.mean(block[a:b])
    if min(abs(level-np.mean(block[:a])),abs(level-np.mean(block[b:])))<10:return None
    return a*step,b*step


def summarize(z,n):
    a=np.loadtxt(io.BytesIO(z.read(n)),skiprows=3)
    times,i,v=a.T
    dt=np.median(np.diff(times))
    rate=round(1/dt)
    assert np.max(abs(np.diff(times)-1/rate))<1e-7
    region=locate(i,rate)
    if region is None:return dict(trace=n,reason='step detection'),None
    left,right=region
    left+=round(.05*rate)
    right-=round(.05*rate)
    level=float(np.mean(i[left:right]))
    rec=dict(trace=n,rate_hz=rate,plateau_pA=level,plateau_current_sd_pA=float(np.std(i[left:right])),
             start_s=left/rate,end_s=right/rate)
    if not 10<=abs(level)<=200:
        return dict(**rec,reason='current outside Allen domain'),None
    crossings=np.flatnonzero((v[:-1]<-20)&(v[1:]>=-20))+1
    mask=~np.isfinite(v)|(v< -85)|(v> -45)
    for k in crossings:
        mask[max(0,k-round(.005*rate)):min(len(v),k+round(.015*rate)+1)]=True
    bad=np.r_[0,mask.cumsum()]
    cum=np.r_[0.,v.cumsum()]
    smooth=max(1,round(.0002*rate))
    result={}
    for lag in [1,2,5]:
        stride=round(rate*.001*lag)
        assert abs(stride-rate*.001*lag)<1e-7
        lo=np.arange(left+smooth-1,right-stride,stride)
        hi=lo+stride
        good=bad[hi+1]==bad[lo+1-smooth]
        lo,hi=lo[good],hi[good]
        v0=(cum[lo+1]-cum[lo+1-smooth])/smooth
        v1=(cum[hi+1]-cum[hi+1-smooth])/smooth
        x=(-40.-v0)/20
        ix=np.clip(np.floor((x-.25)/.025).astype(int),0,79)
        phase=np.clip(((lo-left)/(right-left)*4).astype(int),0,3)
        result[lag]=np.c_[ix,np.full(len(ix),round(level/10)),phase,(v0-v1)/20]
    return dict(**rec,reason='included',counts={str(k):len(val) for k,val in result.items()}),result


def main():
    ap=argparse.ArgumentParser()
    ap.add_argument('--archive',type=Path,required=True)
    ap.add_argument('--frozen',type=Path,required=True)
    ap.add_argument('--output',type=Path,required=True)
    args=ap.parse_args()
    with args.archive.open('rb') as f:
        assert hashlib.file_digest(f,'sha256').hexdigest()=='5620feec68952003e8e9ea7358241f8f865ddad9627ce896fe954f9fcd6b8946'
    models=json.loads(args.frozen.read_text())
    cells={}
    with zipfile.ZipFile(args.archive) as z:
        names=[n for n in sorted(z.namelist()) if re.fullmatch('Challenge_BBPdataset/[^/]+/train/train3/[^/]+[.]asc',n)]
        for cell in sorted(set(x.split('/')[1] for x in names)):
            parts=[summarize(z,n) for n in names if n.split('/')[1]==cell]
            meta=[v[0] for v in parts]
            by={}
            for lag in [1,2,5]:
                vals=[r[1][lag] for r in parts if r[1] is not None and len(r[1][lag])]
                if not vals:continue
                rows=np.concatenate(vals)
                ix,j=np.unique(rows[:,:3].astype(int),axis=0,return_inverse=True)
                y=rows[:,3]
                stats=np.c_[ix,np.bincount(j),np.bincount(j,weights=y),np.bincount(j,weights=y*y)]
                gr=arrays(stats)
                by[str(lag)]={k:scores(gr,lag,v) for k,v in models[str(lag)].items()}
            cells[cell]=dict(traces=meta,scores=by)
    args.output.write_text(json.dumps(cells,separators=(',',':'),allow_nan=False)+'\n')
    for c,r in cells.items():
        print(c,[(h,v['constrained']['n'],v['constrained']['nll']-v['independent']['nll'])
                 for h,v in r['scores'].items()])


if __name__=='__main__':
    main()
