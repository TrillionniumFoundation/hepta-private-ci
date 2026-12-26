"""Distinguish the real optimum from rounded terminal comparisons on valid frames."""
from collections import defaultdict
import gc
import json
from pathlib import Path
import random
from statistics import median
import struct
import sys
import tempfile
import time

from native_head import check
from terminal_hia import build
from terminal_reference import bits, real, value
from terminal_run import cases

SEED = 2026122604
BAND = 2.0**-46
FRAME = struct.Struct("<3Q")
SCORES = struct.Struct("<5dQ")
D = 1 << 1074


def scaled(w):
    e = (w >> 52) & 2047
    frac = w & ((1<<52)-1)
    num = ((frac + (1<<52)) << (e-1)) if e else frac
    return -num if w >> 63 else num


def exact(frame):
    """Compare integer utility differences. Call after the input-domain check."""
    p,c,t = map(scaled,FRAME.unpack(frame))
    x = c-t
    q = 2*p-D
    if not q:
        return 0
    if -D < x < D:
        # 2A*D = 7D + 5x, and 2*rho*D = 5(D-|x|).
        if (7*D+5*x)*abs(q) <= 5*(D-abs(x))*D:
            return 0
    return 4 if q < 0 else 5


def gap(put,call):
    # One of PUT and CALL is nonpositive. STOP is exactly zero.
    return abs(max(put,call))


def hybrid(frame, raw):
    _,_,_,put,call,action = SCORES.unpack(raw)
    return exact(frame) if gap(put,call)<=BAND else action


def more():
    rng = random.Random(SEED)
    for _ in range(8192):
        yield tuple(map(bits,(rng.random(),2*rng.random(),4*rng.random()-1))),"new_random"
    for _ in range(2048):
        c = rng.randrange(1,1<<52)
        t = rng.choice([bits(1.),bits(-1.),0,1<<63]) + rng.randrange(3)
        if t > bits(-1.):
            t = bits(-1.)
        p = rng.choice([bits(.5),bits(1/7),bits(6/7)])+rng.randrange(-1,2)
        yield (p,c,t),"new_subnormal"


def timing(kernel, frames, expected):
    def machine(frame):
        code,result = kernel.call(frame,48)
        check(code==0,"status")
        return struct.unpack_from("<Q",result,40)[0]
    def verified(frame):
        code,result = kernel.call(frame,48)
        check(code==0,"status")
        return hybrid(frame,result)
    fns = [("binary",machine), ("hybrid",verified), ("integer",exact)]
    times = defaultdict(list)
    for _,fn in fns:
        for frame in frames[:128]:
            fn(frame)
    for i in range(6):
        order = fns[i%3:]+fns[:i%3]
        if i >= 3:
            order = order[::-1]
        for key,fn in order:
            was = gc.isenabled()
            gc.disable()
            try:
                start = time.process_time_ns()
                observed = [fn(frame) for frame in frames]
                elapsed = time.process_time_ns()-start
            finally:
                if was:
                    gc.enable()
            check(observed == expected[key],"timed output")
            times[key].append(elapsed)
    return {key:dict(cpu_ns=seq,median_ns_per_frame=median(seq)/len(frames))
            for key,seq in times.items()}


def audit(engine, stream):
    groups = {}
    batches = defaultdict(list)
    expect = defaultdict(lambda:defaultdict(list))
    for words,group in stream:
        frame = FRAME.pack(*words)
        code,raw = engine.call(frame,48)
        check(code==0,"rejected valid frame")
        _,_,_,put,call,action = SCORES.unpack(raw)
        check(min(put,call)<=0,"incompatible signs")
        _,gold,_ = real(*map(value,words))
        fixed, direct = hybrid(frame,raw), exact(frame)
        d = groups.setdefault(group,dict(n=0,rechecked=0,binary_errors=0,
                                         hybrid_errors=0,integer_errors=0))
        d["n"] += 1
        d["rechecked"] += int(gap(put,call)<=BAND)
        d["binary_errors"] += int(gold!=action)
        d["hybrid_errors"] += int(gold!=fixed)
        d["integer_errors"] += int(gold!=direct)
        if group in ("new_random","new_subnormal","near_indifference"):
            batches[group].append(frame)
            for k,v in zip(("binary","hybrid","integer"),(action,fixed,direct)):
                expect[group][k].append(v)
    check(all(g["hybrid_errors"]==g["integer_errors"]==0 for g in groups.values()),"exactness")
    return groups, {g:timing(engine,b,expect[g]) for g,b in batches.items()}


def run(hia,cc,source):
    from itertools import chain
    with tempfile.TemporaryDirectory() as out:
        engine,info = build(hia,cc,source,Path(out))
        groups,latency = audit(engine,chain(cases(),more()))
    return dict(groups=groups,timings=latency,seed=SEED,native=info,
                threshold=BAND,exact_host_only=True)


if __name__=="__main__":
    print(json.dumps(run(*map(Path,sys.argv[1:])),sort_keys=True,indent=2))
