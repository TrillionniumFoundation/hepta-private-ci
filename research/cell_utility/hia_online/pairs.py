"""Exact bivariate ridge with positive regularization. Only aggregate matrices leave this process."""
from collections import Counter
from fractions import Fraction
import json
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
import time

import numpy as np

from prefix import Q, encoded, root
from .check import HERE, require


def reference(c, ridge):
    """Rational Gaussian elimination, independent of the determinant implementation."""
    z = np.empty(c.shape, dtype=np.int64)
    for i in range(c.shape[1]):
        a, b = (int(x) for x in c[:,i].sum(axis=1))
        first = a+b+ridge
        ratio = Fraction(b, first)
        last = b+ridge-b*ratio
        for j,(l,h) in enumerate(zip(*c[:,i])):
            rhs = int(l+h)
            w = (int(h)-ratio*rhs)/last
            bias = (rhs-b*w)/first
            z[:,i,j] = round(Q*bias),round(Q*w)
    return z


def frame(c, r):
    _, n, a = c.shape
    require(1<=n<=64 and 2<=a<=16 and c.shape==(2,n,a) and c.dtype.kind in "iu" and
            1<=r<=65535 and c.min()>=0 and c.max()<=65535, "range")
    return struct.pack("<4sIII",b"HPC1",n,a,r)+c.astype("<u4").tobytes()


def fixtures(groups):
    trial = {}
    def valid(key, c, ridge=4):
        out = reference(c,ridge).astype("<i4").tobytes()
        trial[key] = frame(c,ridge),len(out)+7,0,out
    for key,c in groups.items():
        valid(key,c)
    valid("zero",np.zeros((2,1,2),dtype=int),1)
    valid("conflict",np.array([[[8,3]],[[1,12]]]))
    valid("limit",np.full((2,64,16),65535),65535)
    valid("opposite",np.array([[[65535,0]],[[0,65535]]]),1)
    rng = np.random.default_rng(2412269)
    for k in range(64):
        valid("draw-"+str(k),rng.integers(0,65536 if k%2 else 10,
              size=(2,int(rng.integers(1,65)),2+k%15)),(1,4,65535)[k%3])
    base = frame(np.ones((2,1,2),dtype=int),4)
    for i,(at,v,status) in enumerate([(0,0,100),(4,0,100),(4,65,100),(8,1,100),(8,17,100),
                                       (12,0,100),(12,65536,100),(16,65536,101),(28,65536,101)]):
        mod = base[:at]+struct.pack("<I",v)+base[at+4:]
        trial["bad-"+str(i)] = mod,16,status,b""
    for key,b,cap,status in (("small",base[:15],16,100),("cut",base[:-1],16,102),
                             ("excess",base+b" ",16,102),("output",base,15,102)):
        trial[key] = b,cap,status,b""
    return trial


def invoke(probe, lib, digest, trial):
    req = dict(library=str(lib),artifact_sha256=digest,cases=[
        dict(name=k,wire_hex=b.hex(),output_capacity=n,scratch_capacity=19,coordinate_count=0)
        for k,(b,n,_,_) in trial.items()])
    p = subprocess.run([sys.executable,"-I","-S","-B",str(Path(probe.__file__)),
                        "--native-worker"],input=encoded(req),capture_output=True,check=True,timeout=45)
    out = json.loads(p.stdout)
    require(not p.stderr and not out["hepta_modules_loaded"] and out["artifact_sha256"]==digest,
            "worker identity")
    result = {}
    times = []
    for (k,(_,n,status,expected)),row in zip(trial.items(),out["cases"],strict=True):
        require(row["name"]==k and not row["abi_status"] and row["status"]==status and
                row["input_and_guards_unchanged"] and row["scratch_suffix_unchanged"],"status "+k)
        buf = bytes.fromhex(row["output_hex"])
        require(buf==expected.ljust(n,b"\xa5"),"bytes "+k)
        result[k] = buf[:len(expected)]
        times.append(row["native_call_wall_ns"])
    return result,times


def run_native(chain,toolchain,compiler,groups,benchmark):
    sys.path.insert(0,str(chain/"qualification/trajectory-useful-learning"))
    import hia_residual_probe as loader
    import hia_full_residual_probe as probe
    _,cc,meta = loader.pinned_source(chain,toolchain.resolve(),compiler)
    source = (HERE/"coupled.hepta").read_bytes()
    trial = fixtures(groups)
    with tempfile.TemporaryDirectory() as d:
        tick = time.perf_counter_ns()
        lib,build = loader.build_kernel(source,cc,Path(d))
        compile_ns = time.perf_counter_ns()-tick
        digest = build["artifact_sha256"]
        result,_ = invoke(probe,lib,digest,trial)
        require(not build["fallback_used"] and not build["python_emitter_used"],"not native")
        many = {str(i):trial["pooled"] for i in range(51)}
        _,times = invoke(probe,lib,digest,many)
        timing = benchmark(lib,digest,result["pooled"])
    timing.update(compile_ns=compile_ns,kernel_ns=times[1:])
    panel = [[k,probe.digest(b),n,status,probe.digest(result[k])] for k,(b,n,status,_) in trial.items()]
    info = dict(build=build,compiler=meta["compiler_sha256"],source=probe.digest(source),
                cases=len(trial),statuses=dict(Counter(str(r[2]) for r in trial.values())),
                coefficients=sum(len(b)//4 for b in result.values()),panel=root(panel))
    models = {k:np.frombuffer(result[k],dtype="<i4").astype(np.int64).reshape(v.shape)
              for k,v in groups.items()}
    return models,info,timing
