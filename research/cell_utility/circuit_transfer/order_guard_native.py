"""Execute empirical guard comparisons in a pinned HIA v8 shared library."""
from collections import Counter
from hashlib import sha256
from pathlib import Path
from statistics import median
from tempfile import TemporaryDirectory
from time import perf_counter_ns,process_time_ns
import json
import random
import struct
import sys

import order_guard as g
from native_head import compile_head

SOURCE = g.HERE/"order_guard.hia"
check = g.check
U = 2**32-1


def pack(extra,rows):
    return bytes([extra])+b"".join(struct.pack("<II",a,b) for a,b in rows)


def reference(frame,n):
    untouched = bytes([165])*n
    if not 1<=n<=512 or len(frame)!=1+8*n:
        return 1,untouched
    if frame[0]>1:
        return 2,untouched
    return 0,bytes(g.test(frame[0],struct.iter_unpack("<II",frame[1:])))


def checks(run):
    rng = random.Random(152)
    extremes = [0,1,2,3,2**31-1,2**31,U-1,U]
    packets = [(b"",0),(b"",1),(pack(0,[(1,0)]),2),(pack(0,[(0,0)]*513),513)]
    for flag in (0,1,2,255):
        v = [(x,y) for x in extremes for y in extremes]
        packets.append((pack(flag,v),len(v)))
    for flag in (0,1):
        pairs = [(2*(j+flag)+d,j) for j in range(1,80) for d in (-1,0,1)]
        packets.append((pack(flag,pairs),len(pairs)))
        for _ in range(4):
            packets.append((pack(flag,[(rng.getrandbits(32),rng.getrandbits(32)) for j in range(512)]),512))
    for frame,n in packets:
        check(run(frame,n)==reference(frame,n))
    return [len(packets),sum(n for f,n in packets if reference(f,n)[0]==0)]


def trace(run):
    work = []
    def compare(extra,rows):
        f = pack(extra,rows)
        n = len(rows)
        result = run(f,n)
        check(result==reference(f,n))
        work.append((extra,rows,f,n,result))
        return list(result[1])
    data = g.report(compare)
    check(data==json.loads((g.HERE/"order_guard.json").read_bytes()))
    return work


def bench(run,work):
    # All methods check the same decisions. Raw arrays omit framing.
    methods = (
        ("python_rows",lambda x,r,f,n:(0,bytes(g.test(x,r)))),
        ("python_frame",lambda x,r,f,n:reference(f,n)),
        ("hia_frame",lambda x,r,f,n:run(f,n)),
        ("hia_pack",lambda x,r,f,n:run(pack(x,r),n)),
        ("pack",lambda x,r,f,n:pack(x,r)))
    times = {k:[] for k,_ in methods}
    for j in range(-1,10):
        start = j%len(methods)
        for name,fn in methods[start:]+methods[:start]:
            t = process_time_ns()
            for x,r,f,n,goal in work:
                check(fn(x,r,f,n)==(f if name=="pack" else goal))
            elapsed = process_time_ns()-t
            if j>=0:
                times[name].append(elapsed)
    return {k:dict(samples=v,median=median(v)) for k,v in times.items()}


def study(root,compiler):
    with TemporaryDirectory() as tmp:
        start = perf_counter_ns()
        native,meta = compile_head(root,compiler,Path(tmp),152,generator=lambda _:SOURCE.read_bytes())
        elapsed = perf_counter_ns()-start
        edges = checks(native.call)
        work = trace(native.call)
        stats = bench(native.call,work)
    digest = sha256()
    for _,_,frame,n,result in work:
        digest.update(struct.pack("<I",n)+frame+result[1])
    payload = dict(build=meta,tests=edges,batches=len(work),decisions=sum(v[3] for v in work),
                   positive=sum(sum(v[4][1]) for v in work),buffer_bytes=sum(len(v[2])+v[3] for v in work),
                   widths={str(k):v for k,v in Counter(row[3] for row in work).items()},
                   digest=digest.hexdigest(),live=False)
    return payload,dict(compile_wall_ns=elapsed,cpu_ns=stats)


if __name__=="__main__":
    main,clock = study(*map(Path,sys.argv[1:]))
    print(json.dumps(main,sort_keys=True,separators=(",",":")))
    print(json.dumps(clock,sort_keys=True,separators=(",",":")),file=sys.stderr)
