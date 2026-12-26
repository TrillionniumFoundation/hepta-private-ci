"""Locked simulation, conformance and full-path timings."""
from hashlib import sha256
from pathlib import Path
import json
import statistics
import sys
import tempfile
import time

import numpy as np

import ranked as r
from ranked import check,N


SEED = 5122563
BLOCK = 128
P,Q = 293/330,243934234/277063967


def boundaries(kernel):
    whole = np.ones(N,np.int32)
    frames = []
    for sign in (1,2):
        for n in (253,256,311,512):
            need = 256 if n==253 else n
            use = np.arange(N)<need
            for offset in (-1,0,1):
                for gap in (-1,0,1):
                    a,b = 12*need+offset,26*need+gap
                    p = 16*whole
                    x = 7269*whole
                    p[:n] = a//n+(np.arange(n)<a%n)
                    x[:n] = 7217+b//n+(np.arange(n)<b%n)
                    if sign==2:
                        p,x = 16-p,8192-x
                    keep = use.astype(np.int32)
                    out = r.apply(kernel,p,x,keep)
                    check(out==r.reference(p,x,keep),"boundary")
                    if n==253:
                        check((out[3]==sign)==(offset>=0 and gap>=0),"robust threshold")
                    else:
                        check((out[2]==sign)==(offset>=0 and gap>=0),"nominal threshold")
                    frames.append(out)
    p = np.repeat([0,16],256).astype(np.int32)
    mixed = r.apply(kernel,p,None,whole)
    check(mixed==bytes((3,0,0,0)),"possible directions")
    return dict(tested=len(frames)+1,sha=sha256(b"".join(frames)+mixed).hexdigest())


def reject(kernel):
    good = np.ones(N,np.int32)
    frame = r.packet(good*12,good*7243,good)
    cases = 0
    def no(buf,n,reason):
        nonlocal cases
        status,data = kernel.call(bytes(buf),n)
        check(status==reason and data==b"\xa5"*n,"invalid write")
        cases += 1
    for j in range(7):
        for y in range(256):
            if y==frame[j] or (j==0 and y==1):
                continue
            w = bytearray(frame)
            w[j] = y
            no(w,4,2)
    for i in range(N):
        for p,x,b in ((17,3000,1),(16,15,1),(1,8178,1),(2,65535,1),(1,2,2)):
            w = bytearray(frame)
            r.ROW.pack_into(w,7+4*i,p,x,b)
            no(w,4,2)
    for keep in (0,1,255):
        w = bytearray(frame)
        for i in range(keep,N):
            w[10+4*i] = 0
        no(w,4,2)
    for x in (frame[1:],b"",frame+b"\x00"):
        no(x,4,1)
    for k in (0,1,3,5,20):
        no(frame,k,1)
    return cases


def simulations(kernel):
    rng = np.random.default_rng(SEED)
    cases = [(s,p) for s in ("window","shared") for p in (P,1-P,Q,1-Q,0.5)]+[("flat",0.5)]
    seen = checked = tests = 0
    stream = sha256()
    results = []
    sample = None
    for scope,rate in cases:
        outputs = []
        for j in range(BLOCK):
            keep = np.zeros(N,np.int32)
            keep[rng.permutation(N)[:256+(j*67)%257]] = 1
            # Each window gives exactly two bits per owner. Conditional on the
            # number of plus windows the order never enters this count decision.
            common = int(rng.integers(2))
            def count(windows):
                if scope=="flat":
                    return rng.binomial(2*windows,rate,N)
                plus = windows*common if scope=="shared" else int(rng.binomial(windows,0.5))
                return (rng.binomial(2*plus,rate+0.004,N)+
                        rng.binomial(2*(windows-plus),rate-0.004,N))
            p = count(8)
            answer = r.apply(kernel,p,None,keep)
            check(answer==r.reference(p,None,keep),"pilot replay")
            seen += N*16
            tests += 1
            if answer[0]:
                x = p+count(4088)
                last = r.apply(kernel,p,x,keep)
                check(last[0]==answer[0] and last==r.reference(p,x,keep),"final replay")
                if sample is None:
                    sample = p,x,keep
                answer = last
                seen += N*8176
                tests += 5
                r.verify_worst(kernel,p,x,answer)
                checked += 4
                # Changing all omitted entries must leave the retained decision fixed.
                u,v = p.copy(),x.copy()
                u[keep==0],v[keep==0] = 0,0
                check(r.apply(kernel,u,v,keep)[2]==answer[2],"removal")
                tests += 1
            stream.update(answer)
            outputs.append(list(answer))
        data = np.array(outputs)
        groups = [np.bincount(col,minlength=4).tolist() for col in data.T]
        results.append(dict(scope=scope,rate=rate,go=groups[0],full=groups[1],
                            retained=groups[2],universal=groups[3]))
    return dict(cases=results,encoded_bits=seen,frames=tests,adverse=checked,
                output=stream.hexdigest()),sample


def timing(kernel,sample):
    frame = r.packet(*sample)
    target = r.reference(*sample)
    def direct():
        check(kernel.call(frame,4)==(0,target),"kernel")
    def make():
        check(r.packet(*sample)==frame,"packing")
    def native():
        check(r.apply(kernel,*sample)==target,"end to end")
    def vector():
        check(r.reference(*sample)==target,"vector")
    methods = [direct,make,native,vector]
    samples = {f.__name__:[] for f in methods}
    for j in range(13):
        for f in methods[j%4:]+methods[:j%4]:
            t0 = time.perf_counter_ns()
            for _ in range(100):
                f()
            span = time.perf_counter_ns()-t0
            if j:
                samples[f.__name__].append(span/100)
    return {name:statistics.median(values) for name,values in samples.items()}


def verify(hia,compiler):
    with tempfile.TemporaryDirectory() as tmp:
        kernel,meta = r.build(hia,compiler,Path(tmp))
        edges = boundaries(kernel)
        invalid = reject(kernel)
        cases,sample = simulations(kernel)
        times = timing(kernel,sample)
        return dict(meta=meta,edges=edges,rejected=invalid,simulation=cases,ns=times,
                    seed=SEED,block=BLOCK,production=False)


if __name__=="__main__":
    print(json.dumps(verify(*map(Path,sys.argv[1:])),sort_keys=True,separators=(",",":")))
