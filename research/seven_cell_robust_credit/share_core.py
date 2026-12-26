"""A fixed-share controller. The host binds each vector and its delivered outcome."""
import ctypes as ct
from hashlib import sha1, sha256
import json
import os
from pathlib import Path
import random
import struct
import subprocess
import sys

HERE = Path(__file__).resolve().parent
COMPILER = "62649f3b05e84ef1309837de52958ca6df8fb923"
PLAN = "8e4d6901bbbbf31877eb3eec5f2efeae0edc7cfa"
W, Q, K = 1 << 24, 1 << 14, 8
FLOOR = W // (4096 * K)
MAXIMUM = (W + K - 1) * (Q - 1)
BAD = (1 << 64) - 1


def require(ok, name):
    if not ok:
        raise ValueError(name)


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def encode(obj):
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), allow_nan=False).encode() + b"\n"


def save(path, data):
    with path.open("xb") as fd:
        fd.write(data)


def compile_kernel(compiler, out):
    require(subprocess.check_output(["git","rev-parse","HEAD"], cwd=compiler,
            text=True).strip() == COMPILER, "compiler")
    manifest = subprocess.check_output(["git","ls-tree","-rz","HEAD","hepta"], cwd=compiler)
    required = {}
    for line in manifest.rstrip(b"\0").split(b"\0"):
        meta, name = line.decode().split("\t")
        required[name] = meta.split()[-1]
    actual = {}
    for path in (compiler/"hepta").rglob("*"):
        require(not path.is_symlink(), "compiler path")
        if path.is_file() and "__pycache__" not in path.parts:
            buf = path.read_bytes()
            actual[path.relative_to(compiler).as_posix()] = sha1(b"blob %d\0" % len(buf)+buf).hexdigest()
    require(actual == required, "compiler content")
    out.mkdir()
    source = HERE / "share_next.hepta"
    obj, lib = out / "share_next.o", out / "share_next.so"
    receipt = json.loads(subprocess.check_output([sys.executable, "-B", "-m", "hepta", "build",
            "--backend", "native", "--kind", "object", source, "-o", obj], cwd=compiler,
            env={**os.environ, "PYTHONPATH": str(compiler)}))
    require(receipt["ok"] and receipt["artifact_sha256"] == digest(obj), "object")
    subprocess.run(["ld","-shared","-z","noexecstack","-o",lib,obj], check=True)
    meta = dict(compiler=COMPILER, source=digest(source), object=digest(obj), shared=digest(lib),
                machine=receipt["machine_text_sha256"], size=receipt["machine_text_bytes"])
    save(out / "build.json", encode(meta))
    return meta


def ref(x, total):
    if not 0 < x <= total <= MAXIMUM:
        return BAD
    # ceil of the complete convex combination, including the uniform floor.
    return -(-(W * (4095 * K * x + total)) // (4096 * K * total))


class Kernel:
    def __init__(self, out):
        pin = json.loads((out/"build.json").read_bytes())
        lib = out/"share_next.so"
        require(not lib.is_symlink() and pin["compiler"] == COMPILER
                and pin["source"] == digest(HERE/"share_next.hepta")
                and digest(lib) == pin["shared"], "build")
        self.call = ct.CDLL(str(lib.resolve())).share_next
        self.call.restype = ct.c_uint64
        self.call.argtypes = [ct.c_uint64,ct.c_uint64]
        self.calls = 0

    def next(self, weights, predictions, label):
        require(label in (0,1) and len(predictions) == len(weights) == K, "shape")
        require(all(0 < v < Q for v in predictions), "probability")
        require(W <= sum(weights) <= W+7 and min(weights) >= FLOOR, "entry")
        parts = [w * (p if label else Q-p) for w,p in zip(weights,predictions,strict=True)]
        total = sum(parts)
        fresh = [self.call(x,total) for x in parts]
        require(fresh == [ref(x,total) for x in parts] and W <= sum(fresh) <= W+7
                and min(fresh) >= FLOOR, "arithmetic")
        self.calls += K
        return fresh


def check_grid(out):
    kernel = Kernel(out)
    rng = random.Random(264811)
    rejected = 0
    raw = sha256()
    pairs = [(x,t) for t in [0,1,2,W,MAXIMUM-1,MAXIMUM,MAXIMUM+1,BAD]
             for x in [0,1,2,max(t-1,0),t,min(t+1,BAD),BAD]]
    for _ in range(8192):
        t = rng.randint(1,MAXIMUM)
        pairs.append((rng.randint(1,t),t))
    for x,t in pairs:
        result = kernel.call(x,t)
        require(result == ref(x,t), "grid")
        rejected += int(result == BAD)
        raw.update(struct.pack(">3Q",x,t,result))
    weights = [W//K]*K
    visits = [0]*K
    for j in range(4096):
        p = [rng.randrange(1,Q) if j%3 else (Q-1 if k==0 else 1) for k in range(K)]
        y = rng.getrandbits(1)
        weights = kernel.next(weights,p,y)
        visits[sum(weights)-W] += 1
        raw.update(struct.pack(">8I",*weights))
    return dict(pairs=len(pairs), rejected=rejected, recurrence_calls=kernel.calls,
                offset=visits, trace=raw.hexdigest())


if __name__ == "__main__":
    compiler, out = [Path(v).resolve() for v in sys.argv[1:]]
    sys.stdout.buffer.write(encode(dict(build=compile_kernel(compiler,out), checks=check_grid(out))))
