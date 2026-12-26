"""Compare direct and four-bit exact ranking with matched preparation and execution."""
from hashlib import sha256
import json
from pathlib import Path
from statistics import median
import subprocess
import sys
from tempfile import TemporaryDirectory
from time import perf_counter_ns as tick

import numpy as np

from count_gate import kernel
from head_profile import B
from native_residual import PINS
from prefix import HERE, require
from table_source import generate, cpp_table
from vote_gate import args, check, group, pack, reference_rows

RADIX = np.array([1, 2, 4, 8], dtype=np.uint8)
BITS = ((np.arange(16)[:, None] & RADIX) != 0).astype(np.int64)


def build(w):
    require(np.max(np.abs(w)) <= B and w.shape == (len(w), 65), "admitted coefficients")
    return (4*B+w[:, :64].reshape(-1, 16, 4) @ BITS.T).astype("<u4")


def encode(x):
    require(x.dtype == np.uint8 and x.shape[-1] == 64 and np.max(x) <= 1, "input")
    return x.reshape(-1, 16, 4) @ RADIX


def packet(table, x):
    return bytes([len(table), x.shape[1], len(x), 1])+table.tobytes()+encode(x).tobytes()


def relative(table, w, x):
    codes = encode(x)
    got = np.zeros((len(w),len(codes)), dtype=np.int64)
    for i in range(16):
        got += table[:,i,codes[:,i]]
    direct = w[:, :64] @ x.reshape(-1,64).T
    require(np.array_equal(got-64*B, direct), "rank score")
    return got.size


def controls(native):
    rng = np.random.default_rng(528919)
    count = 0
    for k in range(2, 6):
        for m in (1, 2, 9, 18, 81):
            x = rng.integers(2, size=(6,k,64), dtype=np.uint8)
            x[1] = 0
            x[2] = 1
            x[3, 1:] = x[3, 0]
            w = rng.integers(-B, B+1, size=(m,65), dtype=np.int64)
            w[0] = -B
            w[-1] = B
            table = build(w)
            relative(table,w,x)
            expected = reference_rows(w,x,1)
            for tag, fn in native.items():
                data = packet(table,x) if tag.endswith("table") else pack(w,x,1)
                check(fn,data,expected)
            count += 1
    raw = packet(table,x)
    bad = [b"", raw[:2], raw[:-1], raw+b"\0", raw[:-1]+b"\x10",
           raw[:4]+(8*B+1).to_bytes(4,"little")+raw[8:]]
    for i,j in [(0,0), (0,82), (1,1), (1,6), (2,0), (3,2)]:
        bad.append(raw[:i]+bytes([j])+raw[i+1:])
    for tag, fn in native.items():
        if tag.endswith("table"):
            for v in bad:
                check(fn,v,b"",128)
            check(fn,raw,b"",2*len(x)-1)
    return dict(valid=count, table_refusals=len(bad)+1)


def sample(frames, native):
    tables = [build(w) for w,x in frames]
    baseline = [pack(w,x,1) for w,x in frames]
    indexed = [packet(t,x) for t,(_,x) in zip(tables,frames,strict=True)]
    expected = [reference_rows(w,x,1) for w,x in frames]
    coords = sum(relative(t,w,x) for t,(w,x) in zip(tables,frames,strict=True))
    def attach(buffers):
        return [args(buf,len(v),v) for buf,v in zip(buffers,expected,strict=True)]
    direct = attach(baseline)
    packed = attach(indexed)
    def run(tag):
        seq = packed if tag.endswith("table") else direct
        fn = native[tag]
        status = 0
        for call, _ in seq:
            status |= fn(*call)
        return status
    names = [*native,"build","pack_direct","pack_table"]
    samples = {k:[] for k in names}
    for rep in range(-2,12):
        for j in range(len(names)):
            tag = names[(rep+j)%len(names)]
            start = tick()
            if tag == "build":
                new = [build(w) for w,x in frames]
            elif tag == "pack_direct":
                body = [pack(w,x,1) for w,x in frames]
            elif tag == "pack_table":
                body = [packet(t,x) for t,(_,x) in zip(tables,frames,strict=True)]
            else:
                status = run(tag)
            elapsed = tick()-start
            if tag == "build":
                require(all(np.array_equal(t,v) for t,v in zip(new,tables,strict=True)), "table")
            elif tag.startswith("pack"):
                require(body == (indexed if tag.endswith("table") else baseline), "pack")
            else:
                require(status == 0, "evaluation")
                for _,verify in (packed if tag.endswith("table") else direct):
                    verify()
            if rep >= 0:
                samples[tag].append(elapsed)
    return dict(frames=len(frames), orders=sum(len(x) for _,x in frames), prechecked=coords,
                bytes=[sum(map(len,r)) for r in (baseline,indexed)],
                results=sha256(b"".join(expected)).hexdigest(),
                median_ns={k:median(x) for k,x in samples.items()}, timings=samples)


def main(tau, retail, folder, chain, upstream, boot, checkout):
    loader = checkout/"hia_residual_probe.py"
    require(sha256(loader.read_bytes()).hexdigest() == PINS[loader.name], "probe")
    sys.path.insert(0, str(checkout))
    import hia_residual_probe as compiler
    _, exe, _ = compiler.pinned_source(chain,upstream,boot/"native-compiler")
    report = dict(code={n:sha256((HERE/n).read_bytes()).hexdigest() for n in
                        ("TABLE_PLAN.md","table_source.py","table_gate.py","vote.hepta",
                         "vote_reference.cc","vote_gate.py","match_lock.json")})
    with TemporaryDirectory() as tmp:
        native = {}
        for name, source in (("hia", (HERE/"vote.hepta").read_bytes()),
                             ("hia_word", generate(False)), ("hia_table", generate(True))):
            path = Path(tmp)/name
            path.mkdir()
            lib, info = compiler.build_kernel(source,exe,path)
            report[name] = info
            native[name] = kernel(lib,"f0")
        src = Path(tmp)/"table.cc"
        src.write_text(cpp_table())
        lib = Path(tmp)/"cpp.so"
        subprocess.run(["g++","-O3","-std=c++17","-shared","-fPIC","-Wall","-Wextra","-Werror",
                        str(HERE/"vote_reference.cc"),str(src),"-o",str(lib)],check=True)
        native["cpp"] = kernel(lib,"vote_reference")
        native["cpp_table"] = kernel(lib,"table_reference")
        report["cpp"] = sha256(lib.read_bytes()).hexdigest()
        report["controls"] = controls(native)
        frames = group(tau,retail,folder)["external"]
        report["panel"] = sample(frames,native)
        report["repeated"] = sample([(w,x[np.arange(240)%len(x)]) for w,x in frames],native)
    print(json.dumps(report,sort_keys=True,indent=2))


if __name__ == "__main__":
    main(*(Path(x).resolve() for x in sys.argv[1:]))
