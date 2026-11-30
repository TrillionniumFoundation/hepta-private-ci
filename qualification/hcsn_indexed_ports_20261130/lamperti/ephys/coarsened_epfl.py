"""Create real EPFL Challenge B alive-endpoint or first-hit windows using causal landmark selection."""
import argparse
import hashlib
import io
import json
from pathlib import Path
import re
import zipfile
import numpy as np
from force_epfl import locate

HASH='5620feec68952003e8e9ea7358241f8f865ddad9627ce896fe954f9fcd6b8946'


def analyze(tab,num,history=False):
    t,i,v=tab.T;fs=round(1/np.median(np.diff(t)))
    assert np.max(abs(np.diff(t)-1/fs))<1e-7
    region=locate(i,fs)
    if region is None:return None
    lo=region[0]+round(.05*fs);hi=region[1]-round(.05*fs)
    p=float(np.mean(i[lo:hi]));sd=float(np.std(i[lo:hi]))
    if not 10<=abs(p)<=200:return None
    spikes=np.flatnonzero((v[:-1]<-20)&(v[1:]>=-20))+1
    n=round(.020*fs);smooth=max(1,round(.0002*fs))
    rows=[];prefix=np.zeros(3,int)
    for j in np.arange(lo+smooth-1,hi-n,n):
        k=j+n;phase=min(3,int(4*(j-lo)/(hi-lo)))
        if phase!=min(3,int(4*(k-1-lo)/(hi-lo))):continue
        if not -85<=v[j]<=-45 or ((spikes>j-.015*fs)&(spikes<=j)).any():continue
        seg=v[j:k+1]
        assert np.isfinite(seg).all()
        crosses=np.flatnonzero((seg[:-1]<-40)&(seg[1:]>=-40))
        ev=bool(len(crosses));dt=20.;end=(-40-v[k])/20
        if ev:
            ind=crosses[0];dt=1000/fs*(ind+(-40-seg[ind])/(seg[ind+1]-seg[ind]))
            end=0.;prefix+=(dt<=np.array([1.,5.,20.])+1e-9)
        row=[(-40-seg[0])/20,round(p/10)/10,-1+(phase+.5)/2,dt,int(ev),end,num]
        if history:
            level=v[j-smooth+1:j+1].mean()
            for ms in (2,8):
                old=j-round(ms*.001*fs)
                prior=v[old-smooth+1:old+1].mean()
                if not np.isfinite(prior):raise ValueError('missing causal voltage')
                row.append(float(np.arcsinh((level-prior)/ms)))
        rows.append(row)
    return rows,prefix,dict(current_pA=p,current_sd_pA=sd,rate_hz=fs,interval_seconds=[lo/fs,hi/fs])


def main():
    ap=argparse.ArgumentParser();ap.add_argument('--archive',type=Path,required=True);ap.add_argument('--out',type=Path,required=True)
    ap.add_argument('--history',action='store_true');a=ap.parse_args()
    with a.archive.open('rb') as f:assert hashlib.file_digest(f,'sha256').hexdigest()==HASH
    out={}
    with zipfile.ZipFile(a.archive) as z:
        names=sorted(s for s in z.namelist() if re.fullmatch('Challenge_BBPdataset/[^/]+/train/train3/[^/]+[.]asc',s))
        for cell in sorted(set(s.split('/')[1] for s in names)):
            rows=[];freq=np.zeros(3,int);receipt=[]
            for n,s in enumerate(t for t in names if t.split('/')[1]==cell):
                r=analyze(np.loadtxt(io.BytesIO(z.read(s)),skiprows=3),n,a.history)
                if r is None:continue
                rr,pc,meta=r;rows.extend(rr);freq+=pc;receipt.append(dict(meta,file=s))
            out[cell]=dict(rows=rows,prefix_hits=freq.tolist(),traces=receipt,archive_sha256=HASH)
    a.out.write_text(json.dumps(out,separators=(',',':'),allow_nan=False)+'\n')


if __name__=='__main__':main()
