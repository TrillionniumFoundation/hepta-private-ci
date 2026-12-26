"""Encode, transmit and recover original counts under invertible binary transforms."""
import ctypes as ct
from hashlib import sha256
import json
from pathlib import Path
from struct import Struct
import sys
from time import perf_counter_ns as clock
import zlib

import numpy as np

from dialogue_fit import ARCHIVE
from prefix import require
from quadratic import P,S,moments

BOUNDS = ((0,6),(6,9),(9,13),(13,16))
FRAME = Struct("<4s32s32sBBBHQ")
VERSION = bytes.fromhex(ARCHIVE)
KINDS = ("raw","interval","polarity")


def native(lib):
    api = ct.CDLL(str(lib))
    p,n = ct.c_void_p,ct.c_int
    api.accumulate64.argtypes = [p,p,n,p,n]
    api.expand64.argtypes = [p,n,p,n,p]
    api.restore64.argtypes = [p,n,ct.c_uint64,n]
    for f in (api.accumulate64,api.expand64,api.restore64):
        f.restype = ct.c_int
    return api


def recode(x,kind):
    require(kind in KINDS and x.ndim==2 and x.shape[1]==65 and
            x.dtype==np.uint8 and np.all(x<=1) and np.all(x[:,-1]==1),"features")
    if kind=="raw":
        return x,0
    z = x.copy()
    for lo,hi in BOUNDS:
        later = x[:,lo+1:hi]
        require(np.all(x[:,lo:hi-1]>=later),"threshold order")
        z[:,lo:hi-1] -= later
    mask = 0
    if kind=="polarity":
        for j in np.flatnonzero(2*x[:,16:64].sum(axis=0)>len(x))+16:
            z[:,j] ^= 1
            mask |= 1<<int(j)
    return z,mask


def restore(api,h,mask=0,intervals=False):
    require(0<=mask<2**64 and type(intervals) is bool and
            h.shape==(S+P,) and h.dtype==np.uint32,"count bounds")
    out = h.copy()
    require(api.restore64(out.ctypes.data,len(out),mask,int(intervals))==0, "transformation")
    return out


def pack(h,kind,index,mask):
    require(h.shape==(S+P,) and h.dtype==np.uint32 and 0<h[0]<65536 and
            h.max()<=h[0] and h[S:].max()<=h[S], "local counts")
    raw = h.astype("<u2").tobytes()
    planes = raw[::2]+raw[1::2]
    candidates = [zlib.compress(v,level=3) for v in (raw,planes)]
    j = min(range(2),key=lambda k:len(candidates[k]))
    head = FRAME.pack(b"INT1",VERSION,bytes(32),index,KINDS.index(kind),j,int(h[0]),mask)
    hd = head[:36]+sha256(head+raw).digest()+head[68:]
    data = hd+candidates[j]
    return data,dict(sent=len(data),words=len(hd)+len(candidates[0]),planes=len(hd)+len(candidates[1]),
                     nonzero=int(np.count_nonzero(h)),inverted=mask.bit_count())


def unpack(raw,kind,index):
    require(len(raw)>FRAME.size and len(raw)<=FRAME.size+3*(S+P),"frame")
    magic,ver,digest,peer,variant,order,n,mask = FRAME.unpack_from(raw)
    require((magic,ver,peer,variant)==(b"INT1",VERSION,index,KINDS.index(kind)) and
            0<=index<26 and order in (0,1) and n>0 and not (mask&65535)
            and (not mask or kind=="polarity"), "header")
    dec = zlib.decompressobj()
    count = S+P
    z = dec.decompress(raw[FRAME.size:],count*2+1)
    require(dec.eof and len(z)==count*2 and not dec.unused_data,"layout")
    if order:
        z = np.frombuffer(z,np.uint8).reshape(2,count).T.copy().tobytes()
    head = FRAME.pack(magic,ver,bytes(32),peer,variant,order,n,mask)
    require(sha256(head+z).digest()==digest,"payload")
    h = np.frombuffer(z,dtype="<u2").astype(np.uint32)
    require(h[0]==n and h.max()<=n and np.all(h[S:]<=h[:P]) and h[S:].max()<=h[S],"range")
    return h,mask


def worker(base,i,lib):
    api = native(lib)
    with np.load(base/f"{i}.npz",allow_pickle=False) as f:
        x,y = f["x"],f["y"]
    report = {}
    times = {}
    for kind in KINDS[i%3:]+KINDS[:i%3]:
        start = clock()
        z,mask = recode(x,kind)
        h = moments(api,z,y)
        computed = clock()
        data,report[kind] = pack(h,kind,i,mask)
        times[kind] = dict(compute=computed-start,pack=clock()-computed)
        with (base/f"{i}.{kind}").open("xb") as f:
            f.write(data)
    print(json.dumps(dict(rows=len(y),arms=report,ns=times)))


if __name__=="__main__":
    worker(Path(sys.argv[1]),int(sys.argv[2]),Path(sys.argv[3]))
