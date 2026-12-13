"""Small HIA execution matrix, with exogenous inputs and a separate NumPy oracle."""
import argparse
import csv
import ctypes as ct
import gzip
import hashlib
import importlib.util
import json
import os
import platform
import random
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
CIRCUIT = HERE.parent / "circuit"
DEFAULT_MATRIX = HERE.parents[2] / "docs/learning/CELL_EXECUTION_BENCHMARK_MATRIX.json"
SEEDS = (7369, 8123, 9199)
ARMS = ("no_change", "fixed_routing", "learned_routing", "single_head", "shared_encoder",
        "duplicated_encoder", "context_lesion", "zero_delta")
SIZES = (1, 8, 64, 256, 1024, 4096)
B, U = ct.c_ubyte, ct.c_uint64
STAT = ("cal_ns", "audit_ns", "cpu_ns", "encodes", "uses", "updates", "cell_bytes")


def sha(b):
    return hashlib.sha256(b).hexdigest()


def pinned(path, expected):
    b = path.read_bytes()
    assert sha(b) == expected, path
    return b


def fixtures():
    gz = pinned(CIRCUIT / "hour193.json.gz",
                "1150cb093004c6a0c98ab48aad240780a63219917c7d842163bd62203e0bb224")
    ids = json.loads(pinned(CIRCUIT / "clusters.json",
                "beef62bbda14d7afcaa22aa289e725874e2bf0ef6841f7f4866d188a5cb8c759"))
    items = json.loads(gzip.decompress(gz))
    groups = {}
    for i, (_, name, w) in zip(ids["membership"]["prefix180_0.9"], items, strict=True):
        if i >= 122:
            groups.setdefault(i, (name, w))
    assert len(groups) == 105
    selected = sorted(groups.values(), key=lambda row: sha(("scale11/"+row[0]).encode()))[:24]
    for name, windows in selected:
        for j in (0, 5):
            n, packed, _, _ = windows[j]
            src = bytes.fromhex(packed)
            assert len(src)-n == 54
            yield name, j+1, bytes(u & 127 for u in src), bytes(u >> 7 for u in src), n


def module(path):
    spec = importlib.util.spec_from_file_location(path.stem, path)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def emit(cmp, select, arithmetic, land, ctx, *entries):
    def pick(i, xs):
        v = xs[0]
        for pos, z in enumerate(xs[1:], 1):
            v = select(cmp("eq", i, pos), z, v)
        return v
    return pick(pick(ctx, entries[:4]), entries[4:])


def build(tmp, generate, paired=False):
    src = HERE.parents[1] / "cell-r10/hia/kernel.py"
    native = HERE.parent / "native_stream"
    pinned(src, "17429e36a2ee4b43a617f55054ea5e1664e72113bda6f1e656f1c6f33662d426")
    pinned(native / "kernels.py", "eb5e55b09a6666eec23288d050c0ca24015764241a4c6cb2b86041699a6eb2e8")
    k = module(src)
    module(native / "kernels.py").specs(k)
    domains = {"ctx": (0,3)}
    domains.update({f"r{i}": (0,7) for i in range(4)})
    domains.update({f"x{i}": (0,1) for i in range(8)})
    k.port("table_head", domains, False, emit, lambda ctx, *xs: xs[4 + xs[ctx]])
    funcs = k.build(tmp, tmp)
    meta = json.loads((tmp/"native.json").read_bytes())
    report = meta.pop("table_head")
    assert meta == json.loads((native/"native.json").read_bytes())
    if generate:
        (HERE/"table_head.hepta").write_bytes((tmp/"table_head.hepta").read_bytes())
    assert (HERE/"table_head.hepta").read_bytes() == (tmp/"table_head.hepta").read_bytes()
    source = "factor.c" if paired else "host.c"
    args = ["cc","-O3","-std=c11","-Wall","-Wextra","-Werror","-fPIC","-shared",
            str(HERE/source),"-o",str(tmp/"host.so")]
    subprocess.run(args, check=True)
    dll = ct.CDLL(str(tmp/"host.so"))
    host = dll.run
    host.argtypes = [ct.POINTER(ct.c_void_p), ct.c_int, ct.c_int, ct.c_char_p, ct.c_char_p,
                     ct.c_int, ct.c_int, ct.POINTER(B), ct.POINTER(U), ct.POINTER(U)]
    host.restype = ct.c_int
    if paired:
        assert dll.initialize() == 16384
        dll.compact.argtypes = host.argtypes
        dll.compact.restype = host.restype
    names = ["perceive", "table_head", "reward", "baseline", "guard", "settle"]
    entries = (ct.c_void_p*len(names))(*[ct.cast(funcs[n],ct.c_void_p) for n in names])
    def execute(i, size, raw, labels, n, compressed=False):
        m = len(raw) - n
        assert len(raw) == len(labels) and m > 0
        wire, lat, st = (B * (m*5))(), (U*m)(), (U*7)()
        target = dll.compact if compressed else host
        assert target(entries,i,size,raw,labels,n,m,wire,lat,st) == 1
        return bytes(wire), list(lat), list(st)
    return execute, report


def oracle(raw, labels, n, size, lesion=False):
    x = np.frombuffer(raw, np.uint8)[:,None]
    y = np.frombuffer(labels, np.uint8)
    base = (x >> np.arange(7)) & 1
    majority = (base[:,:6].sum(1) + base[:,5] >= 4).astype(int)
    votes = np.c_[base[:,:6], majority, base[:,6]]
    ctx = (majority + base[:,6]*2) if not lesion else np.zeros(len(x), int)
    gate = (base[:n,:6]==y[:n,None]).sum(0).argmax()
    # Prefix rewards are computed independently, with strictly exclusive slices.
    code = (3510 + 4051*np.arange(size)) % 4096
    choices = (code[None,:] // (8 ** ctx[:,None])) % 8
    table = np.take_along_axis(votes, choices, axis=1)
    options = np.c_[base[:,gate], table]
    hits = np.cumsum(options==y[:,None],axis=0)
    indices = hits[n-1:-1].argmax(1)
    def read(route, guard=True):
        packed = bytearray()
        bal = 1
        for t, index in enumerate(route,n):
            ref, picked = options[t,0], options[t,index]
            action = picked if not guard or bal else ref
            packed.extend([index & 255,index>>8,ref,picked,action])
            bal += int(action == y[t]) - int(ref == y[t])
            assert not guard or bal >= 0
        return bytes(packed)
    if lesion:
        return read(indices)
    m = len(x)-n
    control, shared = read([0]*m), read(indices)
    return [control, read([indices[0]]*m), read(indices, False), read([1]*m),
            shared, shared, oracle(raw, labels, n,size,True), control]


def sample(execute):
    fixtures_list = list(fixtures())
    cases, expected = [], {}
    for j, (name, window, raw, labels, n) in enumerate(fixtures_list):
        for size in SIZES:
            expected[j,size] = oracle(raw, labels, n, size)
    for i in range(len(ARMS)):
        run = execute(i, 4096, *fixtures_list[0][2:])
        assert run[0] == expected[0,4096][i]
    # Current-label and future perturbations must leave current decisions intact.
    raw, labels, n = fixtures_list[0][2:]
    for i in range(len(ARMS)):
        for pos in [n, n+26, len(raw)-1]:
            r = raw[:pos+1]+bytes(x^127 for x in raw[pos+1:])
            y = labels[:pos]+bytes(x^1 for x in labels[pos:])
            upto = 5*(pos-n+1)
            assert execute(i,4096,r,y,n)[0][:upto] == expected[0,4096][i][:upto]
    for seed in SEEDS:
        tasks = [(j,size,i) for j in range(len(fixtures_list)) for size in SIZES for i in range(len(ARMS))]
        random.Random(seed).shuffle(tasks)
        for order,(j,size,i) in enumerate(tasks):
            name, window, raw, labels, n = fixtures_list[j]
            wire,lat,info = execute(i,size,raw,labels,n)
            assert wire == expected[j,size][i], (name,window,size,i)
            truth = labels[n:]
            hits = sum(x==y for x,y in zip(wire[4::5],truth,strict=True))
            baseline = sum(x==y for x,y in zip(wire[2::5],truth,strict=True))
            switches = sum(x != y for x,y in zip(wire[4::5],wire[2::5],strict=True))
            cells = sum(bool(a|b) for a,b in zip(wire[::5],wire[1::5],strict=True))
            rss = int(Path("/proc/self/statm").read_text().split()[1]) * os.sysconf("SC_PAGE_SIZE")
            cases.append(dict(seed=seed,order=order,series=name,window=window,size=size,arm=ARMS[i],
                             n=n,m=len(truth),hits=hits,gate_hits=baseline,changed=switches,head_selected=cells,
                             digest=sha(wire),**dict(zip(STAT,info)),rss_bytes=rss,
                             latency_ns=" ".join(map(str,lat))))
        print("finished",seed,flush=True)
    return cases


def main():
    if not __debug__:
        raise SystemExit("Keep assertions enabled")
    p=argparse.ArgumentParser()
    p.add_argument("--generate", action="store_true")
    p.add_argument("--matrix", type=Path, default=DEFAULT_MATRIX)
    args=p.parse_args()
    matrix=json.loads(pinned(args.matrix,"cb7e6a6e1b362ee1e8d0bbf9e1add217de26d3ab8d48b8804fb5acc5840255f9"))
    assert tuple(matrix["sizes"])==SIZES and tuple(matrix["arms"])==ARMS[:6]
    sys.dont_write_bytecode=True
    with tempfile.TemporaryDirectory(dir=HERE) as temp:
        os.environ["TMPDIR"]=temp
        tempfile.tempdir=temp
        execute, report=build(Path(temp),args.generate)
        sample_rows=sample(execute)
    fields=list(sample_rows[0])
    stable=[k for k in fields if k not in {"cal_ns","audit_ns","cpu_ns","rss_bytes","latency_ns"}]
    def material(rr):
        return [[str(v[k]) for k in stable] for v in rr]
    folder=HERE/"measure.csv.gz"
    if args.generate:
        import io
        data=io.StringIO()
        w=csv.DictWriter(data,fieldnames=fields,lineterminator="\n")
        w.writeheader()
        w.writerows(sample_rows)
        folder.write_bytes(gzip.compress(data.getvalue().encode(),mtime=0))
        info=dict(status="INCOMPLETE",matrix=matrix["schema"],native=report,host_sha256=sha((HERE/"host.c").read_bytes()),
                  cpu=next(x.split(":",1)[1].strip() for x in Path("/proc/cpuinfo").read_text().splitlines() if x.startswith("model name")),
                  compiler=subprocess.check_output(["cc","--version"],text=True).splitlines()[0],
                  system=platform.system(),machine=platform.machine(),python=platform.python_version(),
                  numpy=np.__version__,samples_sha256=sha(folder.read_bytes()))
        (HERE/"build.json").write_text(json.dumps(info,indent=2,sort_keys=True)+"\n")
    with gzip.open(folder,"rt") as f:
        old=list(csv.DictReader(f))
    assert material(old)==material(sample_rows)
    print("verified schedules",len(sample_rows))
    import report as summarize
    summarize.write(sample_rows,record=args.generate)


if __name__=="__main__":
    main()
