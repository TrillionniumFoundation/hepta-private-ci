"""Rebuild the six lookup tables inside the HIA program on every request."""
import ctypes as ct
from hashlib import sha256
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from time import perf_counter_ns, process_time_ns

import numpy as np

from bridge_native import (BOUND, HEADER, HERE, LIMIT, encode, enumerate_features, host, native,
                           qualify, replay, require, source)
from grow_trial import dump
from native_head import MAX_FRAME, compile_head

WORK = 6144
SIZES = (1,8,32,128,256,512,1024,4096,16384,32768)
REPEAT = 6


def program(dim):
    require(dim==24,"layout")
    return (HERE/"bridge_subset.hepta").read_bytes()


class Scratch:
    """Same external calls for both programs. Extra storage is private to a single request."""
    def __init__(self,op,storage):
        self.op,self.storage = op,storage

    def run(self,data,n,*,inspect=False):
        require(0<=n<=MAX_FRAME and len(data)<=MAX_FRAME,"host buffer")
        raw = ct.create_string_buffer(data)
        out = ct.create_string_buffer(bytes([165])*(n+8))
        temp = ct.create_string_buffer(self.storage+8)
        rc = self.op.invoke(raw,len(data),out,n,temp,self.storage)
        require(out.raw[n:n+8]==bytes([165])*8 and raw.raw[:-1]==data,"I/O")
        require(ct.string_at(ct.addressof(temp)+self.storage,8)==bytes(8),"workspace extent")
        if inspect:
            return rc,out.raw[:n],temp.raw[:self.storage]
        return rc,out.raw[:n]

    def call(self,data,n):
        return self.run(data,n)


def reference(heads):
    require(heads.shape==(2,24) and heads.dtype==np.int64 and
            ((heads>=-BOUND)&(heads<=BOUND)).all(),"heads")
    bits = (np.arange(256)[:,None] >> np.arange(8)) & 1
    table = heads.reshape(6,8)@bits.T+8*BOUND
    require(table.min()>=0 and table.max()<=16*BOUND,"range")
    return table.astype("<u4").tobytes()


def inspect(op,frames):
    entries = 0
    for packet,n,gold,(_,w,_,_) in frames:
        code,reply,table = op.run(packet,n,inspect=True)
        require(code==0 and reply==gold and table==reference(w),"table")
        entries += len(table)//4
    packet,n,gold,_ = frames[0]
    for size in (0,1,WORK-1):
        code,out,tmp = Scratch(op.op,size).run(packet,n,inspect=True)
        require(code==104 and tmp==bytes(size) and out==bytes([165])*n,"short scratch")
    bigger = Scratch(op.op,WORK+1)
    rc,out,tmp = bigger.run(packet,n,inspect=True)
    require(rc==0 and out==gold and tmp[-1]==0,"spare byte")
    for delta in (-BOUND,BOUND,0):
        heads = np.full((2,24),delta,np.int64)
        ids = np.array([0,1,2],np.uint8)
        packet = encode(2,heads,ids,np.ones((3,24),np.int64))
        rc,out,tmp = op.run(packet,len(ids),inspect=True)
        k = int(delta>0)
        require(rc==0 and out==bytes((k,k,2+k)) and tmp==reference(heads),"corner")
    return dict(real_entries=entries,stress_entries=3*WORK//4,small=3,extra=1)


def timed(jobs):
    names = tuple(jobs)
    baseline = {k:fn() for k,fn in jobs.items()}
    require(len(set(baseline.values()))==1,"equivalence")
    recordings = {k:[] for k in names}
    for k in range(REPEAT):
        j = k%len(names)
        order = names[j:]+names[:j]
        if k>=REPEAT//2:
            order = order[::-1]
        for name in order:
            t = perf_counter_ns()
            c = process_time_ns()
            out = jobs[name]()
            cpu = process_time_ns()-c
            elapsed = perf_counter_ns()-t
            require(out==baseline[name],"measurement")
            recordings[name].append([elapsed,cpu])
    return recordings


def bench(old,lookup,frames):
    def all_rows(op,pack):
        return b"".join(native(op,encode(*args) if pack else data,n) for data,n,_,args in frames)
    def vectorized():
        return b"".join(host(*args) for *_,args in frames)
    values = timed(dict(hia=lambda:all_rows(old,False),table=lambda:all_rows(lookup,False),
                        numpy=vectorized))
    complete = timed(dict(hia=lambda:all_rows(old,True),table=lambda:all_rows(lookup,True),
                          numpy=vectorized))
    lengths = {}
    # Cycle one verified mixed-domain batch with a constant pair of weights.
    data,n,_,(schema,heads,ids,x) = max(frames,key=lambda x:x[1])
    for m in SIZES:
        # Choose a regularly spaced subsequence, repeating if m>n.
        which = np.arange(m,dtype=np.int64)*n//m
        args = (schema,heads,ids[which],x[which])
        frame = encode(*args)
        reps = max(1,min(128,16384//m))
        def loop(op):
            return b"".join(native(op,frame,m) for _ in range(reps))
        times = timed(dict(hia=lambda:loop(old),table=lambda:loop(lookup),
                           numpy=lambda:b"".join(host(*args) for _ in range(reps))))
        lengths[m] = dict(batches=reps,rows=m*reps,ns=times)
    return dict(ns=["wall","cpu"],ready=values,pack=complete,by_size=lengths)


def run(hia,compiler,tau,tele,report,clock):
    with TemporaryDirectory() as a,TemporaryDirectory() as b:
        first,info1 = compile_head(hia,compiler,Path(a),24,generator=source)
        last,info2 = compile_head(hia,compiler,Path(b),24,generator=program)
        old,new = Scratch(first,0),Scratch(last,WORK)
        trace = json.loads((HERE/"bridge_native.json").read_bytes())
        require(info1==trace["compiler"],"published compiler")
        tests = qualify(new)
        exhaustive = enumerate_features(new)
        require(tests==trace["tests"] and exhaustive==trace["exhaustive"],"qualification")
        batch,frames = replay(new,tau,tele)
        require(all(dump(v)==dump(trace[k]) for k,v in batch.items()),"replay")
        coverage = inspect(new,frames)
        timings = bench(old,new,frames)
    inputs = {k:sha256((HERE/k).read_bytes()).hexdigest() for k in
              ("bridge_native.json","bridge_native.py","bridge_route.hepta","bridge_subset.hepta",
               "native_head.py","subset.py")}
    with report.open("xb") as f:
        f.write(dump(dict(files=inputs,compiler=info2,coverage=coverage,tests=tests,
                          exhaustive=exhaustive,summary=batch["summary"],scratch=WORK)))
    with clock.open("xb") as f:
        f.write(dump(timings))


if __name__=="__main__":
    run(*map(Path,sys.argv[1:]))
