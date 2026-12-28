"""Use original presentation times. Output private scalar features, never media."""
import hashlib
import json
import math
import os
from collections import Counter
from fractions import Fraction
from pathlib import Path
import time

import numpy as np

MANIFEST="4a2ce6b530dfd3f3624cbddba3d5aeb203b70f5a24b1c02b89ac6fb7ecca3e7a"


def check(x,m):
    if not x:
        raise ValueError(m)


def digest(p):
    with p.open("rb") as f:
        return hashlib.file_digest(f,"sha256").hexdigest()


def sequence(p,row):
    import av
    check(not p.is_symlink() and p.stat().st_size==row["bytes"] and digest(p)==row['sha256'],"video source")
    rgb={}
    audio=Counter()
    samples=Counter()
    start=Fraction(row["window_start_seconds_exact"])
    end=Fraction(row["window_end_seconds_exact"])
    check(end-start==1,"window")
    with av.open(str(p),mode="r") as movie:
        v=movie.streams.video[0]
        a=movie.streams.audio[0]
        v.thread_count=1
        a.thread_count=1
        duration=min(Fraction(r.duration)*r.time_base for r in (v,a))
        length=int(duration//2)
        check(4<=length<=120,"duration")
        last={}
        for pkt in movie.demux(v,a):
            for f in pkt.decode():
                key=pkt.stream.type
                check(f.pts is not None,"pts")
                t=Fraction(f.pts)*f.time_base
                if key in last:
                    check(t>last[key],"order")
                last[key]=t
                if key=="video":
                    # A narrow bin entirely before the next information boundary.
                    bin_id=int(t*8//1)
                    if t<0 or bin_id>=16*length or t*8-bin_id<Fraction(1,4) or bin_id in rgb:
                        continue
                    value=f.to_ndarray(format='rgb24')
                    rows=(np.arange(32)*2+1)*f.height//64
                    cols=(np.arange(32)*2+1)*f.width//64
                    rgb[bin_id]=value[rows[:,None],cols[None,:]].astype(np.float32)/255.
                elif key=="audio":
                    data=f.to_ndarray()
                    n=f.samples
                    if f.format.is_planar:
                        check(data.shape[1]==n,"channels")
                    else:
                        data=data.reshape(n,-1).T
                    y=data.astype(np.float64)
                    if data.dtype.kind=="i":
                        y/=2**(data.dtype.itemsize*8-1)
                    else:
                        check(data.dtype.kind=="f","sample format")
                    energy=(y*y).mean(0)
                    rate=f.sample_rate
                    check(math.isfinite(float(energy.sum())),"audio")
                    first=math.floor(2*t)
                    final=math.floor(2*(t+Fraction(n-1,rate)))
                    for h in range(first,final+1):
                        if not 0<=h<4*length:
                            continue
                        i=max(0,math.ceil((Fraction(h,2)-t)*rate))
                        j=min(n,math.ceil((Fraction(h+1,2)-t)*rate))
                        if j>i:
                            audio[h]+=float(energy[i:j].sum())
                            samples[h]+=j-i
        fs=a.rate
    check(digest(p)==row['sha256'],"changed input")
    out=[]
    dropped=Counter()
    for i in range(length):
        if 2*i<end and start<2*i+2:
            dropped['overlap']+=1
            continue
        if any(j not in rgb for j in range(16*i,16*i+16)):
            dropped['video']+=1
            continue
        if any(abs(2*samples[j]-fs)>max(8,fs/100) for j in range(4*i,4*i+4)):
            dropped['audio']+=1
            continue
        z=[]
        for j in range(4*i,4*i+4):
            a=np.stack([rgb[k] for k in range(4*j,4*j+4)]).astype(float)
            color=a.mean(axis=(0,1,2))
            z.append([float(color@[.299,.587,.114]),float(color[0]-color[2]),
                      float(math.log1p(1e6*audio[j]/samples[j])),float(np.abs(np.diff(a,axis=0)).mean())])
        out.append(dict(start=2*i,signals=z))
    check(len(out)>0 and len(out)+sum(dropped.values())==length,"valid windows")
    return dict(rows=out,dropped=dict(dropped),total=length,split=row['experimental_split'])


def process(root,manifest,out,summary):
    import av
    os.umask(0o077)
    started=time.perf_counter()
    check(digest(manifest)==MANIFEST,"identity")
    frames=json.loads(manifest.read_bytes())['inputs']
    check(len({p["participant_id"] for p in frames})==len(frames)==16,"participants")
    out.mkdir(mode=0o700)
    records=[]
    for i,p in enumerate(frames):
        f=root/p["cache_relative_path"]
        item=sequence(f,p)
        local=out/f"clip{i:02d}.json"
        with local.open("x") as g:
            print(json.dumps(item,allow_nan=False,separators=(',',':')),file=g)
        records.append((item,digest(local)))
        print("clips",i+1,"elapsed",round(time.perf_counter()-started,2),flush=True)
    with (out/'seal.json').open('x') as f:
        print(json.dumps([d for _,d in records]),file=f)
    report=dict(manifest=MANIFEST,versions=[av.__version__,np.__version__],
                elapsed=time.perf_counter()-started,groups={})
    for k in ('train','eval'):
        a=[v for v,_ in records if v["split"]==k]
        check(len(a)==8,"balanced participants")
        report['groups'][k]=dict(people=len(a),blocks=sum(t["total"] for t in a),
            complete=sum(len(t["rows"]) for t in a),
            dropped={n:sum(t["dropped"].get(n,0) for t in a) for n in ("overlap","video","audio")})
    with summary.open("x") as f:
        print(json.dumps(report,indent=2,sort_keys=True),file=f)


if __name__=='__main__':
    import argparse
    p=argparse.ArgumentParser()
    for k in ('root','manifest','out','summary'):
        p.add_argument(k,type=Path)
    a=p.parse_args()
    process(a.root,a.manifest,a.out,a.summary)
