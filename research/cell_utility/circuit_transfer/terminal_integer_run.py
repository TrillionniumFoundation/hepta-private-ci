"""Compare valid-frame decision cost and exact responses, with sealed boundary tests."""
from collections import Counter,defaultdict
from fractions import Fraction as F
from itertools import chain
import json
import math
from pathlib import Path
import random
from statistics import median
import struct
import sys
import tempfile
import time

from native_head import check
from terminal_reference import bits, value, real, utility
from terminal_run import cases, close
from terminal_exact import more, exact, FRAME
from terminal_hia import build as float_build
from terminal_integer_hia import CAP, WORK, batch, build

SEED = 2026122605


def new_cases():
    rng = random.Random(SEED)
    maxp,maxc,maxt = map(bits,(1.,2.,3.))
    for _ in range(8192):
        w = rng.randrange(maxt + maxp + 2)
        t = w if w<=maxt else (1<<63)+(w-maxt-1)
        yield (rng.randrange(maxp+1),rng.randrange(maxc+1),t),"uniform_words"
    for _ in range(1024):
        c = F(rng.randrange(1<<21),1<<20)
        t = F(rng.randrange(-(1<<20),3<<20),1<<20)
        w,m,l = [utility(F(k),c,t) for k in (1,0,-1)]
        cut = (m-l)/(w-l)
        for p in (*close(float(cut)),*close(float(1-cut))):
            yield (bits(p),bits(c),bits(t)),"contact"
    for c in (0,1,2,1<<51,(1<<52)-1,1<<52,bits(1),bits(2),1<<63):
        for t in (0,1,1<<63,(1<<63)+1,bits(-1),bits(1),bits(3),1<<52,(1<<52)-1):
            for p in (0,1,1<<63,1<<52,bits(.5)-1,bits(.5),bits(.5)+1,bits(1),bits(1/7),bits(6/7)):
                yield (p,c,t),"extreme"
    for _ in range(4096):
        yield (rng.choice([bits(1/7),bits(6/7),bits(.5)])+rng.randint(-1,1),
               rng.randrange(1,1<<52),rng.randrange(1,1<<52) | (rng.getrandbits(1)<<63)),"tiny"


def invalid(h):
    f = FRAME.pack(bits(.75),0,0)
    examples = [(b"",0,WORK,1),(f[:-1],8,WORK,1),(f+b"x",8,WORK,1),
                (f,7,WORK,1),(f,9,WORK,1),(f,8,WORK-1,1),(f,8,WORK+1,1),
                (f*(CAP+1),8*(CAP+1),WORK,1)]
    for k,(lo,hi) in enumerate(((0,1),(0,2),(-1,3))):
        for bad in (math.nextafter(lo,-math.inf),math.nextafter(hi,math.inf),
                    math.inf,-math.inf,math.nan,-math.nan):
            good = [.25,0.,1.]
            good[k] = bad
            broken = struct.pack("<3d",*good)
            for pos in (0,CAP//2,CAP-1):
                examples.append((f*pos+broken+f*(CAP-pos-1),CAP*8,WORK,2))
    for raw,n,m,expect in examples:
        rc,_ = batch(h,raw,n,m)
        check(rc==expect,"invalid frame")
    return len(examples)


def blocks(h,frames,size):
    result = []
    for i in range(0,len(frames),size):
        chunk = frames[i:i+size]
        rc,b = batch(h,b"".join(chunk))
        check(rc==0,"batch")
        result.extend(struct.unpack(f"<{len(chunk)}Q",b))
    return result


def compare(h,fp):
    grouped = defaultdict(list)
    for row,g in chain(cases(),more(),new_cases()):
        grouped[g].append(row)
    report = {}
    bench = {}
    for group,rows in grouped.items():
        gold = [real(*map(value,r))[1] for r in rows]
        frames = [FRAME.pack(*r) for r in rows]
        baseline = [exact(f) for f in frames]
        native = blocks(h,frames,CAP)
        first = next((r for r,a,b,c in zip(rows,native,baseline,gold) if a!=c or b!=c),None)
        check(first is None,f"wrong action {group} {first}")
        floats = []
        for frame in frames:
            rc,out = fp.call(frame,48)
            check(rc==0,"valid floating input")
            floats.append(struct.unpack_from("<Q",out,40)[0])
        report[group] = dict(n=len(rows),actions=dict(Counter(gold)),
              floating_errors=sum(x!=y for x,y in zip(floats,gold)),integer_errors=0)
        if group in ("new_random","tiny","contact"):
            bench[group] = frames,gold,floats
    return report,bench


def timed(h,fp,frames,gold,floats):
    def rounded(f):
        rc,out = fp.call(f,48)
        check(rc==0,"float timing")
        return struct.unpack_from("<Q",out,40)[0]
    methods = [("host",lambda fs:[exact(f) for f in fs]),
               ("floating",lambda fs:[rounded(f) for f in fs]),
               ("native1",lambda fs:blocks(h,fs,1)),
               ("native256",lambda fs:blocks(h,fs,256))]
    for _,fn in methods:
        fn(frames[:256])
    samples = defaultdict(list)
    for i in range(8):
        j = i%4
        order = methods[j:]+methods[:j]
        for label,fn in (order if i<4 else order[::-1]):
            start = time.process_time_ns()
            answers = fn(frames)
            duration = time.process_time_ns()-start
            check(answers==(floats if label=="floating" else gold),"timed outputs")
            samples[label].append(duration)
    return {k:dict(cpu_ns=v,median_ns_per_frame=median(v)/len(frames)) for k,v in samples.items()}


def run(hia,cc,prims,patch):
    with tempfile.TemporaryDirectory() as d:
        h,meta = build(hia,cc,patch,Path(d))
        fp,prev = float_build(hia,cc,prims,Path(d))
        controls = invalid(h)
        groups,tests = compare(h,fp)
        costs = {label:timed(h,fp,*args) for label,args in tests.items()}
    return dict(native=meta,floating=prev,seed=SEED,rejections=controls,groups=groups,cpu=costs)


if __name__=="__main__":
    print(json.dumps(run(*map(Path,sys.argv[1:])),sort_keys=True,indent=2))
