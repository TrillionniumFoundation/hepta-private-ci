"""512-owner HIA host. No shell execution beyond the pinned native toolchain."""
from pathlib import Path
import struct

import numpy as np

from native_head import compile_head,check


HERE = Path(__file__).resolve().parent
N = 512
WIDTH = 2055
ROW = struct.Struct("<BHB")


def build(hia,compiler,out):
    return compile_head(hia,compiler,out,1,generator=lambda _:(HERE/"ranked.hia").read_bytes())


def validate(p,x,keep):
    for v in (p,keep) if x is None else (p,x,keep):
        check(v.shape==(N,) and v.dtype.kind=="i" and v.dtype.itemsize>=4,"signed vectors")
    check(p.min()>=0 and p.max()<=16,"pilot")
    if x is not None:
        check(x.min()>=0 and x.max()<=8192 and (p<=x).all() and (x<=p+8176).all(),"final")
    check(keep.min()>=0 and keep.max()<=1 and keep.sum()>=256,"roster")


def packet(p,x,keep):
    validate(p,x,keep)
    stage = int(x is not None)
    t = np.zeros_like(p) if x is None else x
    cols = np.stack([p,16-p,np.clip(t-7217,0,52),np.clip(975-t,0,52)])
    # Check both ranks, including ties, in HIA. Host pivots alone never decide.
    choice = np.partition(cols,[252,255],axis=1)
    header = bytes([stage,*choice[:2,255],*choice[:,252]])
    body = np.column_stack((p,t&255,t>>8,keep)).astype("u1").tobytes()
    return header+body


def reference(p,x,keep):
    validate(p,x,keep)
    def top(col):
        return np.sort(col)[256:].sum()>=3072
    go = int(top(p))+2*int(top(16-p))
    if x is None:
        return bytes((go,0,0,0))
    def side(a,b):
        b = np.clip(b,7217,7269)
        ok = a.sum()>=6144 and b.sum()>=7243*N
        use = keep.astype(bool)
        n = use.sum()
        active = a[use].sum()>=12*n and b[use].sum()>=7243*n
        wide = np.sort(a)[:253].sum()>=3072 and np.sort(b)[:253].sum()+3*7217>=7243*256
        return np.array((ok,active,wide),np.uint8)
    y = side(p,x)+2*side(16-p,8192-x)
    check(y.max()<=2,"exclusive")
    return bytes([go])+y.tobytes()


def apply(kernel,p,x,keep):
    raw = packet(p,x,keep)
    code,out = kernel.call(raw,4)
    check(code==0 and len(out)==4,"HIA gate")
    return out


def verify_worst(kernel,p,x,out):
    # Supply explicit minimizing legal retained sets and a joint low report for each target.
    for sign,labels,counts in ((1,p,x),(2,16-p,8192-x)):
        survived = True
        for column in (labels,counts):
            order = np.argsort(column,kind="stable")
            keep = np.zeros(N,np.int32)
            keep[order[:256]] = 1
            bad = order[253:256]
            u,v = p.copy(),x.copy()
            u[bad],v[bad] = (0,0) if sign==1 else (16,8192)
            answer = apply(kernel,u,v,keep)
            check(answer==reference(u,v,keep),"explicit witness")
            survived &= answer[2]==sign
        check(survived==(out[3]==sign),"universal label")
