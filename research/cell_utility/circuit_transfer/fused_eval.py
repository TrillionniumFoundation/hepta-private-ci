"""Side-by-side single-pass and sequential rank checks with identical evidence bytes."""
from hashlib import sha256
import json
from pathlib import Path
import statistics
import sys
import tempfile
import time

import numpy as np

import ranked as r
import ranked_eval as e
from native_head import compile_head,check


def build(hia,compiler,dest):
    return compile_head(hia,compiler,dest,2,generator=lambda _:(r.HERE/"fused.hia").read_bytes())


class Pair:
    def __init__(self,a,b):
        self.a,self.b = a,b
        self.n = 0
        self.hash = sha256()

    def call(self,data,cap):
        x = self.a.call(data,cap)
        y = self.b.call(data,cap)
        check(x==y,"different bytes")
        self.hash.update(bytes([x[0],cap]))
        self.hash.update(x[1])
        self.n += 1
        return x


def fresh(pair):
    rng = np.random.default_rng(259812313)
    invalid = accepted = 0
    packets = []
    for j in range(2048):
        keep = np.ones(512,np.int32)
        keep[rng.permutation(512)[:j%257]] = 0
        p = rng.integers(0,17,512)
        lo,hi = ((0,8177),(7190,7280),(900,1010),(0,5))[j%4]
        x = p+rng.integers(lo,hi,512)
        if j%5==0:
            x = None
        raw = r.packet(p,x,keep)
        check(pair.call(raw,4)==(0,r.reference(p,x,keep)),"fresh")
        accepted += 1
        if 0<j<=32:
            packets.append((p,x,keep))
        trial = bytearray(raw)
        trial[1+j%6] ^= 1+(j%255)
        check(pair.call(bytes(trial),4)==(2,b"\xa5"*4),"false witness")
        invalid += 1
    return dict(legal=accepted,invalid=invalid),packets


def timings(pair,inputs):
    wire = [r.packet(*v) for v in inputs]
    truth = [r.reference(*v) for v in inputs]
    def old(i):
        check(pair.a.call(wire[i],4)==(0,truth[i]),"old")
    def fused(i):
        check(pair.b.call(wire[i],4)==(0,truth[i]),"new")
    def source(i):
        check(r.packet(*inputs[i])==wire[i],"source")
    def old_full(i):
        check(r.apply(pair.a,*inputs[i])==truth[i],"full old")
    def fused_full(i):
        check(r.apply(pair.b,*inputs[i])==truth[i],"full new")
    def vector(i):
        check(r.reference(*inputs[i])==truth[i],"vector")
    methods = [old,fused,source,old_full,fused_full,vector]
    samples = {f.__name__:[] for f in methods}
    for j in range(14):
        for f in methods[j%6:]+methods[:j%6]:
            t0 = time.perf_counter_ns()
            for i in range(3*len(inputs)):
                f(i%len(inputs))
            elapsed = time.perf_counter_ns()-t0
            if j>=2:
                samples[f.__name__].append(elapsed/(3*len(inputs)))
    return dict(ns={k:statistics.median(v) for k,v in samples.items()},
                wins={k:sum(a<b for a,b in zip(samples[f],samples[g])) for k,f,g in
                [("call","fused","old"),("path","fused_full","old_full"),("numpy","fused_full","vector")]})


def verify(hia,compiler):
    with tempfile.TemporaryDirectory() as tmp:
        a,old = r.build(hia,compiler,Path(tmp))
        b,new = build(hia,compiler,Path(tmp))
        pair = Pair(a,b)
        boundaries = e.boundaries(pair)
        malformed = e.reject(pair)
        sim,_ = e.simulations(pair)
        cases,data = fresh(pair)
        check(pair.n==boundaries["tested"]+malformed+sim["frames"]+sum(cases.values()),"total")
        return dict(original=old["artifact"],meta=new,checked=pair.n,digest=pair.hash.hexdigest(),
                    fresh=cases,simulation=sim["output"],timing=timings(pair,data),deployed=False)


if __name__=="__main__":
    print(json.dumps(verify(*map(Path,sys.argv[1:])),sort_keys=True,separators=(",",":")))
