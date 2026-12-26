"""Exact six-byte scheduler result with native HIA and host comparison."""
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import struct
import sys
from tempfile import TemporaryDirectory
from time import process_time_ns,perf_counter_ns

from native_head import compile_head
import adapt_graph as g
import adapt_replay as replay
from adapt_graph import check,J,FAST,SLOW

HERE = Path(__file__).resolve().parent


def pack(scores,L,t):
    return struct.pack("<11I",L,t,*scores)


def python(src):
    L,t,*scores = struct.unpack("<11I",src)
    size,nums = g.project(scores,L)
    chosen = g.sample(size,nums,L,t)
    top = sum(scores[j] for j in J if nums[j])
    return 0,struct.pack("<BBI",size,chosen,top)


def boundaries(kernel,values,L):
    # Test both extremes of each nonempty inverse-CDF interval.
    p = g.rational(values,L)
    size = sum(q>0 for q in p)
    top = sum(x for q,x in zip(p,values,strict=True) if q)
    stop = 0
    seen = 0
    for j,q in enumerate(p):
        if not q:
            continue
        first = stop
        delta = q*2520*L
        check(delta.denominator==1)
        stop += int(delta)
        wanted = 0,struct.pack("<BBI",size,j,top)
        for ticket in (first,stop-1):
            src = pack(values,L,ticket)
            check(kernel.call(src,6)==wanted)
            seen += 1
    check(stop==2520*L)
    return seen


def controls(kernel):
    shapes = ranges = n = 0
    base = (0,)*9
    valid = pack(base,FAST,0)
    for msg,length in ((b"",6),(valid[:-1],6),(valid+b"!",6),(valid,5),(valid,7)):
        check(kernel.call(msg,length)==(1,bytes([165])*length))
        shapes += 1
    for msg in [pack(base,l,0) for l in (0,1,4095,65537,2**32-1)]+[
            pack(base,L,t) for L in (FAST,SLOW) for t in (2520*L,2**32-1)]+[
            pack(base[:j]+(g.MAX+1,)+base[j+1:],FAST,0) for j in J]:
        check(kernel.call(msg,6)==(2,bytes([165])*6))
        ranges += 1
    for L in (FAST,SLOW):
        for scores in [base,(g.MAX,)*9,(L,)+(0,)*8,(L-1,)+(0,)*8,
                       (g.MAX,)+(0,)*8,tuple(g.MAX-j for j in J),
                       tuple(0 if j%2 else L for j in J)]:
            n += boundaries(kernel,scores,L)
    return dict(shape=shapes,range=ranges,boundaries=n)


def timed(kernel,frames):
    data = [pack(s,L,(j*70001+17)%(2520*L)) for j,(s,L) in enumerate(frames)]
    ref = [python(b) for b in data]
    clocks = []
    for order in ("HP","PH","PH","HP","PH","HP","HP","PH"):
        row = {}
        for k in order:
            clock = perf_counter_ns()
            cpu = process_time_ns()
            if k=="P":
                values = [python(b) for b in data]
            else:
                values = [kernel.call(b,6) for b in data]
            used = process_time_ns()-cpu,perf_counter_ns()-clock
            check(values==ref)
            row[k] = used
            del values
        clocks.append(row)
    return clocks


def verify(root,compiler,cache,measure=False):
    frames = []
    computed = replay.run(cache,frames)
    check(computed==json.loads((HERE/"adapt_graph.json").read_bytes()))
    with TemporaryDirectory() as td:
        kernel,build = compile_head(root,compiler,Path(td),84,
                                    generator=lambda _: (HERE/"adapt_graph.hia").read_bytes())
        control = controls(kernel)
        seen = Counter(frames)
        n = 0
        unique = 0
        digest = sha256()
        for (vec,L),count in seen.items():
            x = boundaries(kernel,vec,L)
            n += count*x
            unique += x
            digest.update(pack(vec,L,count))
        # Include repeated frames and one deterministic interior or edge ticket per frame.
        real = sha256()
        for j,(vec,L) in enumerate(frames):
            src = pack(vec,L,(j*70001+17)%(2520*L))
            result = kernel.call(src,6)
            check(result==python(src))
            real.update(src+result[1])
        receipt = dict(build=build,control=control,frames=len(frames),distinct=len(seen),
                       boundary_calls=unique,logical_edges=n,summary=digest.hexdigest(),
                       replay=real.hexdigest(),production=False)
        if measure:
            receipt["clocks"] = timed(kernel,frames)
        return receipt


if __name__=="__main__":
    print(json.dumps(verify(*map(Path,sys.argv[1:4]),measure="--time" in sys.argv[4:]),
                     sort_keys=True,separators=(",",":")))
