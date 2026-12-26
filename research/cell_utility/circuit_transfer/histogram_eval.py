"""HIA order statistics with 123 two-byte counters and no quantile input."""
import ctypes
from hashlib import sha256
from pathlib import Path
import json
import statistics
import sys
import tempfile
import time

import numpy as np

import ranked as r
import ranked_eval as e
import fused_eval as f
from native_head import compile_head,check


SCRATCH = 246
WIDTH = 2049


class Kernel:
    def __init__(self,code):
        self.kernel = code

    def call(self,frame,capacity=4,width=SCRATCH):
        check(len(frame)<4096 and 0<=width<=1024 and 0<=capacity<=32,"host limits")
        src = ctypes.create_string_buffer(frame)
        dst = ctypes.create_string_buffer(b"\xa5"*(capacity+8))
        tmp = ctypes.create_string_buffer(b"\xaa"*(width+8))
        rc = self.kernel.invoke(src,len(frame),dst,capacity,tmp,width)
        check(src.raw[:-1]==frame and dst.raw[capacity:capacity+8]==b"\xa5"*8,"guards")
        check(tmp.raw[width:width+8]==b"\xaa"*8,"scratch guard")
        if rc==1:
            check(tmp.raw[:width]==b"\xaa"*width,"shape error")
        else:
            check(tmp.raw[:width]==bytes(width),"scratch not cleared")
        if rc:
            check(dst.raw[:capacity]==b"\xa5"*capacity,"partial write")
        return rc,dst.raw[:capacity]


def build(root,compiler,folder):
    h,meta = compile_head(root,compiler,folder,3,generator=lambda _:(r.HERE/"histogram.hia").read_bytes())
    return Kernel(h),meta


def strip(old):
    check(len(old)==2055,"rank ABI")
    return old[:1]+old[7:]


def frame(p,x,keep):
    # Check representability before conversion. Semantic checks are in the kernel.
    active = x is not None
    groups = ((p,255),(x,65535),(keep,255)) if active else ((p,255),(keep,255))
    for a,limit in groups:
        check(a.shape==(512,) and a.dtype.kind=="i" and a.dtype.itemsize>=4,"signed vector")
        check(0<=a.min() and a.max()<=limit,"wire width")
    out = np.empty((512,4),np.uint8)
    out[:,0] = p
    out[:,3] = keep
    if active:
        out[:,1] = x
        out[:,2] = x>>8
    else:
        out[:,1:3] = 0
    return bytes([int(active)])+out.tobytes()


class Both:
    def __init__(self,fused,new):
        self.fused,self.new = fused,new
        self.digest = sha256()
        self.count = 0

    def call(self,raw,cap):
        old = self.fused.call(raw,cap)
        same = self.new.call(strip(raw),cap)
        check(old==same,"quantile removal")
        self.digest.update(bytes([old[0]])+old[1])
        self.count += 1
        return old


def differential(k):
    rng = np.random.default_rng(259812313)
    valid = []
    for j in range(2048):
        keep = np.ones(512,np.int32)
        keep[rng.permutation(512)[:j%257]] = 0
        p = rng.integers(0,17,512)
        lo,hi = ((0,8177),(7190,7280),(900,1010),(0,5))[j%4]
        x = p+rng.integers(lo,hi,512)
        if j%5==0:
            x = None
        a = r.packet(p,x,keep)
        b = frame(p,x,keep)
        check(strip(a)==b and k.call(a,4)==(0,r.reference(p,x,keep)),"new ABI")
        if 0<j<=32:
            valid.append((p,x,keep))
    return valid


def reject(k):
    w = np.ones(512,np.int32)
    raw = r.packet(12*w,7243*w,w)
    n = 0
    for j in range(512):
        for p,x,b in ((17,7243,1),(16,15,1),(1,8178,1),(255,65535,1),(1,5,2)):
            m = bytearray(raw)
            r.ROW.pack_into(m,7+4*j,p,x,b)
            check(k.call(bytes(m),4)[0]==2,"malformed row")
            n += 1
    for j in range(256):
        if j==1:
            continue
        check(k.call(bytes([j])+raw[1:],4)[0]==2,"stage")
        n += 1
    for m in (0,1,255):
        b = bytearray(raw)
        b[10+m*4::4] = bytes(512-m)
        check(k.call(bytes(b),4)[0]==2,"member count")
        n += 1
    shape = 0
    data = strip(raw)
    for x in (data[1:],b"",data+b"\x00"):
        check(k.new.call(x)[0]==1,"length")
        shape += 1
    for dim in (0,1,3,5,6,20):
        check(k.new.call(data,dim)[0]==1,"output size")
        shape += 1
    for tmp in (0,1,245,247,1024):
        check(k.new.call(data,4,tmp)[0]==1,"scratch size")
        shape += 1
    return n,shape


def hist_ref(p,x,keep):
    r.validate(p,x,keep)
    def low(hist,n):
        j = hist.cumsum().searchsorted(n)
        return np.dot(hist[:j],np.arange(j))+(n-hist[:j].sum())*j
    pos = np.bincount(p,minlength=17)
    go = int(low(pos[::-1],256)<=1024)+2*int(low(pos,256)<=1024)
    if x is None:
        return bytes((go,0,0,0))
    def side(a,b,hist):
        k = keep.sum()
        y = np.clip(b-7217,0,52)
        return np.array((a.sum()>=6144 and y.sum()>=13312,
                         (a@keep)>=12*k and (y@keep)>=26*k,
                         low(hist,253)>=3072 and low(np.bincount(y,minlength=53),253)>=6656),np.uint8)
    return bytes([go])+(side(p,x,pos)+2*side(16-p,8192-x,pos[::-1])).tobytes()


def timing(pair,examples):
    a = [r.packet(*v) for v in examples]
    b = [frame(*v) for v in examples]
    out = [r.reference(*v) for v in examples]
    def fused(i):
        check(pair.fused.call(a[i],4)==(0,out[i]),"fused")
    def native(i):
        check(pair.new.call(b[i])==(0,out[i]),"native")
    def make(i):
        check(frame(*examples[i])==b[i],"pack")
    def oldpath(i):
        check(r.apply(pair.fused,*examples[i])==out[i],"full with pivots")
    def newpath(i):
        check(pair.new.call(frame(*examples[i]))==(0,out[i]),"full with counts")
    def vector(i):
        check(r.reference(*examples[i])==out[i],"sort")
    def bins(i):
        check(hist_ref(*examples[i])==out[i],"histogram")
    methods = [fused,native,make,oldpath,newpath,vector,bins]
    samples = {m.__name__:[] for m in methods}
    for j in range(16):
        for m in methods[j%7:]+methods[:j%7]:
            t0 = time.perf_counter_ns()
            for i in range(96):
                m(i%32)
            elapsed = time.perf_counter_ns()-t0
            if j>=2:
                samples[m.__name__].append(elapsed/96)
    return dict(ns={k:statistics.median(v) for k,v in samples.items()},
                wins={k:sum(a<b for a,b in zip(samples["newpath"],samples[k]))
                      for k in ("oldpath","vector","bins")})


def verify(hia,compiler):
    with tempfile.TemporaryDirectory() as tmp:
        old,ref = f.build(hia,compiler,Path(tmp))
        new,meta = build(hia,compiler,Path(tmp))
        pair = Both(old,new)
        edges = e.boundaries(pair)
        cases,shape = reject(pair)
        sim,_ = e.simulations(pair)
        examples = differential(pair)
        check(pair.count==edges["tested"]+cases+sim["frames"]+2048,"coverage")
        return dict(original=ref["artifact"],meta=meta,checked=pair.count,extra_shapes=shape,
                    digest=pair.digest.hexdigest(),simulation=sim["output"],
                    timing=timing(pair,examples),deployed=False)


if __name__=="__main__":
    print(json.dumps(verify(*map(Path,sys.argv[1:])),sort_keys=True,separators=(",",":")))
