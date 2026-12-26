"""Build a Q24 projector and check its sharpness by an integer square-root oracle."""
import ctypes as ct
import itertools
import json
from math import isqrt
import os
import random
from hashlib import sha1, sha256
from pathlib import Path
import subprocess
import sys

from share_core import BAD, COMPILER, HERE, W, digest, encode, require, save

HIGH, LIMIT = W//2, 1<<62
MAX_READS = (1<<16)-1


def project(b, p, fees, mistakes):
    if not (0 <= b <= W and 0 <= p <= W and 0 <= fees <= MAX_READS and 0 <= mistakes <= LIMIT):
        return BAD
    lo = W - isqrt((W-b)**2+mistakes)
    hi = isqrt(b*b+mistakes)
    if not fees:
        if b < HIGH:
            hi = min(hi, HIGH-1)
        else:
            lo = max(lo, HIGH)
    return min(hi, max(lo, p))


def feasible(b, a, fees, mistakes):
    return all(int((a>=HIGH) != y) - int((b>=HIGH) != y) <= fees
               and (a-W*y)**2 - (b-W*y)**2 <= mistakes for y in (0, 1))


def load(out):
    lib = out/"joint_read.so"
    meta = json.loads((out/"receipt.json").read_bytes())
    require(meta["input"] == digest(HERE/"joint_read.hepta") and not lib.is_symlink()
            and meta["library"] == digest(lib), "kernel")
    fn = ct.CDLL(str(lib.resolve())).joint_read
    fn.restype = ct.c_uint64
    fn.argtypes = [ct.c_uint64]*4
    return fn


def build(compiler,out):
    require(subprocess.check_output(["git","rev-parse","HEAD"], cwd=compiler,
            text=True).strip() == COMPILER, "pinned revision")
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
    src = HERE/"joint_read.hepta"
    obj,lib = out/"joint_read.o",out/"joint_read.so"
    receipt = json.loads(subprocess.check_output([sys.executable,"-B","-m","hepta","build",
             "--backend","native","--kind","object",src,"-o",obj], cwd=compiler,
             env={**os.environ,"PYTHONPATH":str(compiler)}))
    require(receipt["ok"] and receipt["artifact_sha256"] == digest(obj),"object identity")
    subprocess.run(["ld","-shared","-z","noexecstack","-o",lib,obj], check=True)
    meta = dict(compiler=COMPILER,input=digest(src),object=digest(obj),library=digest(lib),
                size=receipt["machine_text_bytes"],machine=receipt["machine_text_sha256"])
    save(out/"receipt.json",encode(meta))
    fn = load(out)
    rng = random.Random(381)
    positive = negative = limited = edge = 0
    trace = sha256()
    def visit(b, p, fees, mistakes):
        nonlocal positive, negative, limited, edge
        result = fn(b, p, fees, mistakes)
        require(result == project(b,p,fees,mistakes), "HIA inverse")
        trace.update(result.to_bytes(8,"little"))
        if result == BAD:
            negative += 1
            return
        positive += 1
        require(feasible(b,result,fees,mistakes), "both possible labels")
        edge += int(result in (HIGH, HIGH-1))
        if p != result:
            limited += 1
            step = 1 if p>result else -1
            require(not feasible(b,result+step,fees,mistakes), "one tick closer")
    focus = (0,1,HIGH-1,HIGH,HIGH+1,W-1,W,W+1,BAD)
    for case in itertools.product(focus,focus,(0,1,2,MAX_READS,MAX_READS+1,BAD),
                                 (0,1,W-1,W,W**2//8,W**2,LIMIT,LIMIT+1,BAD)):
        visit(*case)
    for _ in range(16384):
        b, p = rng.randrange(W+1), rng.randrange(W+1)
        boundary = max(p*p-b*b, (W-p)**2-(W-b)**2)
        fee = rng.randrange(2)
        for slack in (max(0,boundary-1),boundary,boundary+1,rng.randrange(W**2+1)):
            visit(b,p,fee,slack)
    return dict(kernel=meta,positive=positive,negative=negative,clipped=limited,
                threshold_or_adjacent=edge,result_sha256=trace.hexdigest())


if __name__ == "__main__":
    sys.stdout.buffer.write(encode(build(*[Path(s).resolve() for s in sys.argv[1:]])))
