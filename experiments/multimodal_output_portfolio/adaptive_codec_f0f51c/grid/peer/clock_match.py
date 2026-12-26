"""Compare the public cropped waveform, full alignment and embedded audio on training only."""

import argparse
import hashlib
import io
import json
import os
import zipfile
from pathlib import Path

import numpy as np
from scipy.io import wavfile
from scipy.signal import correlate,resample_poly

import resume_range
import witness as w


def peak(x,y):
    # x = separate cropped speech, y = embedded MPEG from time zero.
    left=resample_poly(x.astype(float),8,25)
    right=y.reshape(-1).astype(float)
    if len(right)!=22400 or min(len(left),len(right))<4000:
        raise ValueError("duration")
    left-=left.mean()
    right-=right.mean()
    p=correlate(right,left,method="fft")
    loc=int(np.argmax(abs(p)))
    offset=loc-len(left)+1
    norm=abs(p[loc])/(np.linalg.norm(left)*np.linalg.norm(right))
    lo=max(0,offset)
    hi=min(offset+len(left),len(right))
    if hi-lo<2000:
        raise ArithmeticError("small overlap")
    u=left[lo-offset:hi-offset]
    v=right[lo:hi]
    corr=abs(np.dot(u,v))/(np.linalg.norm(u)*np.linalg.norm(v))
    return offset,float(norm),float(corr)


def locate(data,alignment,y):
    rate,x=wavfile.read(io.BytesIO(data))
    if rate!=25000 or x.ndim!=1:
        raise ValueError("wave")
    nonblank=[r.split() for r in alignment.decode().splitlines()
              if len(r.split())==3 and r.split()[2] not in ("sil","sp")]
    begin=int(nonblank[0][0])
    end=int(nonblank[-1][1])
    offset,norm,corr=peak(x,y)
    shift25=begin-250
    expected=round(shift25*8/25)
    return [
        len(x)-(end-begin+501),offset,expected,offset-expected,norm,corr,
        int(nonblank[0][1]),int(nonblank[1][1]),
    ]


def sample(identity,train,output,start,step):
    home=identity
    c=w.c
    c.get=resume_range.read_range
    url,total,index=w.directory(home)
    lookup,_=w.catalog(home,index)
    version=hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
    output.mkdir(mode=0o700,exist_ok=True)
    with zipfile.ZipFile(home/"alignments.zip") as align:
        for n in c.GROUPS["train"][start::step]:
            for i,selection in enumerate(c.selected(home,n)):
                dest=output/f"time{n:02d}_{i:02d}.json"
                words=[Path(t.filename).stem.lower() for t in selection]
                records=[index[k] for k in words]
                pid=[r.CRC for r in records]
                if dest.exists():
                    old=json.loads(dest.read_text())
                    if old["version"]!=version or old["crc"]!=pid or len(old["rows"])!=8:
                        raise ValueError("stale")
                    continue
                data={}
                for pack in c.packs(records):
                    lo=pack[0].header_offset
                    hi=min(c.span(pack[-1])[1],total)
                    raw=c.get(url,(lo,hi,total))
                    for item in pack:
                        data[item.filename]=c.extract(raw,lo,item)
                rows=[]
                with np.load(train/f"speaker{n:02d}"/f"batch{i:02d}.npz",allow_pickle=False) as b:
                    if b["names"].tolist()!=words or not b["good"].all():
                        raise ValueError("recordings")
                    wave=b["wav"]
                    for t,k in enumerate(words):
                        lab=align.read(f"alignments/s{lookup[n]}/{k}.align")
                        rows.append(locate(data[index[k].filename],lab,wave[t]))
                tmp=dest.with_suffix(".part")
                with tmp.open("x") as f:
                    json.dump(dict(rows=rows,version=version,crc=pid),f,allow_nan=False)
                tmp.replace(dest)
            print("verified",n,flush=True)


def evaluate(output):
    a=[]
    version=hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
    for n in w.c.GROUPS["train"]:
        for i in range(16):
            d=json.loads((output/f"time{n:02d}_{i:02d}.json").read_text())
            if d["version"]!=version or len(d["rows"])!=8:
                raise ValueError("missing")
            a+=d["rows"]
    data=np.asarray(a)
    if data.shape!=(2176,8) or not np.isfinite(data).all():
        raise ValueError("audit")
    length,lag,expected,error,norm,overlap,first,second=data.T
    clean=(np.abs(error)<=16)&(overlap>.5)
    qs=[0,.01,.05,.5,.95,.99,1]
    def quant(x):
        return np.quantile(x,qs).tolist()
    return dict(
        records=len(data),duration_exact=int((length==0).sum()),
        offset_within_two_ms=int((abs(error)<=16).sum()),
        width_and_offset=int(((length==0)&(abs(error)<=16)).sum()),
        quantiles=qs,offset=quant(lag),absolute_offset_error=quant(abs(error)),
        length_error=quant(length),global_correlation=quant(norm),local_correlation=quant(overlap),
        aligned=int(clean.sum()),endpoints=[
            dict(before_prefix=int((v<=20000).sum()),before_paid=int((v<=35000).sum()),
                 aligned_before_prefix=int((v[clean]/25000+error[clean]/8000<=.8).sum()),
                 aligned_before_paid=int((v[clean]/25000+error[clean]/8000<=1.4).sum()))
            for v in (first,second)
        ],
    )


if __name__=="__main__":
    p=argparse.ArgumentParser()
    for name in ("identity","train","output"):
        p.add_argument(name,type=Path)
    p.add_argument("start",type=int)
    p.add_argument("step",type=int)
    args=p.parse_args()
    os.umask(0o077)
    if args.step==0:
        print(json.dumps(evaluate(args.output)))
    else:
        sample(**vars(args))
