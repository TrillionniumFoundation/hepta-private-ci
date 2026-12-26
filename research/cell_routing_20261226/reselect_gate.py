"""Bounded old-source input reselection. Native entry is used for rebuilding."""
from contextlib import contextmanager
import ctypes as ct
from hashlib import sha256
import json
from pathlib import Path
from statistics import median
from struct import Struct
import subprocess
import sys
from tempfile import TemporaryDirectory
from time import perf_counter_ns

import numpy as np

from compact import features
from count_gate import kernel
from native_residual import PINS
from prefix import BASE, DOMAINS, HERE, load, require
from vote_gate import args, check

FLEX = range(45, BASE)
FRAME = Struct("<130H")


def packet(before, removed):
    return FRAME.pack(before[()], removed[()], *(v for k in FLEX
                      for v in (before[k,], removed[k,])))


def rank(raw):
    n, m, *counts = FRAME.unpack(raw)
    require(n > m, "empty")
    scores = []
    for k, c, r in zip(FLEX, counts[::2], counts[1::2], strict=True):
        require(r <= m and 0 <= c-r <= n-m, "inconsistent")
        scores.append((-(c-r)*(n-m-c+r), k))
    return bytes(k for _, k in sorted(scores)[:20])


def select(fn, raw):
    want = rank(raw)
    call, verify = args(raw, 20, want)
    require(fn(*call) == 0, "rank status")
    actual = ct.string_at(call[2], 20)
    verify()
    return [*range(1,45), *actual]


@contextmanager
def selector(chain, upstream, boot, checkout, build):
    probe = checkout/"hia_residual_probe.py"
    require(sha256(probe.read_bytes()).hexdigest() == PINS[probe.name], "probe")
    sys.path.insert(0, str(checkout))
    import hia_residual_probe as h
    _, exe, _ = h.pinned_source(chain, upstream, boot/"native-compiler")
    src = (HERE/"reselect.hepta").read_bytes()
    with TemporaryDirectory() as t:
        lib, build["hia"] = h.build_kernel(src, exe, Path(t))
        ref = Path(t)/"select.so"
        subprocess.run(["g++", "-O3", "-std=c++17", "-shared", "-fPIC", "-Wall", "-Wextra",
                        "-Werror", str(HERE/"reselect_reference.cc"), "-o", str(ref)], check=True)
        build["cpp"] = sha256(ref.read_bytes()).hexdigest()
        yield kernel(lib, "f0"), kernel(ref, "reselect")


def cases(native):
    rng = np.random.default_rng(528382)
    valid = bad = 0
    def accept(raw):
        nonlocal valid
        expected = rank(raw)
        for f in native:
            check(f, raw, expected)
        valid += 1

    def reject(raw, room=23):
        nonlocal bad
        for f in native:
            check(f, raw, b"", room)
        bad += 1

    # All feasible pairs for n<=8 at four positions against fully tied neighbors.
    for n in range(1,9):
        for m in range(n):
            for c in range(n-m+1):
                for r in range(m+1):
                    seq = [0]*128
                    for pos in (0, 19, 20, 63):
                        seq[2*pos:2*pos+2] = [c+r, r]
                        accept(FRAME.pack(n,m,*seq))
                        seq[2*pos:2*pos+2] = [0,0]
    for n,m in [(65535,0),(65535,65534),(65535,32768),(1,0),(65535,1)]:
        for c in (0,(n-m)//2,n-m):
            accept(FRAME.pack(n,m,*([c+m,m]*64)))
    for _ in range(512):
        n = int(rng.integers(1,65536))
        m = int(rng.integers(n))
        r = rng.integers(m+1,size=64)
        c = rng.integers(n-m+1,size=64)+r
        accept(FRAME.pack(n,m,*np.column_stack((c,r)).ravel()))
    zero = FRAME.pack(4,2,*([0]*128))
    for size in range(260):
        reject(zero[:size])
    reject(zero+b"x")
    for room in range(20):
        reject(zero,room)
    for n,m in ((0,0),(1,1),(0,1),(65535,65535)):
        reject(FRAME.pack(n,m,*([0]*128)))
    for pos in range(64):
        for c,r in ((1,2),(3,3),(3,0),(65535,0)):
            seq = [0]*128
            seq[2*pos:2*pos+2] = [c,r]
            reject(FRAME.pack(4,2,*seq))
    return dict(accepted=valid, refused=bad)


def panels(root,native):
    frames = []
    summary = {}
    for d in DOMAINS:
        p = load(root,d,("train",))
        old = p.subset((p.source < 2) & p.success)
        before = features(old)
        group = {}
        def marginal(v):
            return {():len(v.y), **{(i,):int(v.x[:,i].sum()) for i in FLEX}}
        for t in range(3):
            after = old.subset(old.source != t)
            raw = packet(marginal(old),marginal(old.subset(old.source == t)))
            cols = features(after)
            for fn in native:
                require(select(fn,raw) == cols, "real inputs")
            group[t] = dict(rows=len(after.y), old=len(old.y), new=len(set(cols)-set(before)),
                            stable=sum(a==b for a,b in zip(cols[44:],before[44:],strict=True)),
                            digest=sha256(bytes(cols)).hexdigest())
            frames.append(args(raw,20,bytes(cols[44:])))
        summary[d] = group
    return summary,frames


def bench(native,frames):
    times = [[],[]]
    batch = frames*32
    for i in range(-2,13):
        for j in [i%2,1-i%2]:
            f = native[j]
            status = 0
            start = perf_counter_ns()
            for call,_ in batch:
                status |= f(*call)
            elapsed = perf_counter_ns()-start
            require(status==0,"timing")
            for _, verify in frames:
                verify()
            if i>=0:
                times[j].append(elapsed)
    return {k:dict(calls=len(batch),median_ns_per_call=median(t)/len(batch),samples_ns=t)
            for k,t in zip(["hia","cpp"],times,strict=True)}


def main(root,*paths):
    info = dict(code={f:sha256((HERE/f).read_bytes()).hexdigest()
                for f in ("reselect_gate.py","reselect.hepta","reselect_reference.cc")})
    with selector(*paths,info) as both:
        info["controls"] = cases(both)
        info["domains"],frames = panels(root,both)
        info["timing"] = bench(both,frames)
    print(json.dumps(info,indent=2,sort_keys=True))


if __name__=="__main__":
    main(*(Path(x).resolve() for x in sys.argv[1:]))
