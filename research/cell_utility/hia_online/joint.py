"""Bounded native joint solve. Caller supplies a checked aggregate, not arbitrary user bytes."""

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

S = 1 << 16
WIDTH = 65
SCRATCH = 65*67*4
BYTES = 65*2*4


def pack(t,n):
    require(t.dtype.kind in "iu" and t.shape==(65,67) and 0<=n<=8000 and
            t.min()>=0 and t.max()<=n,"counts")
    x,y = t[:,:65],t[:,65:]
    require(x[-1,-1]==n and np.array_equal(x,x.T) and np.array_equal(x.diagonal(),x[-1]) and
            np.array_equal(y.sum(axis=1),x[-1]) and
            (x<=x[-1]).all() and (x>=x[-1]+x[:,-1:]-n).all(),"inconsistent")
    return struct.pack("<4sIII",b"HJ16",65,2,n)+t.astype("<u4").tobytes()


def div(x,y):
    q,r = divmod(abs(x),y)
    q += (r*2>y or (r*2==y and q%2))
    return q if x>=0 else -q


def mirror(t):
    """Integer oracle for every elimination step. Does not produce a serving head."""
    g = t.tolist()
    for k,row in enumerate(g):
        row[k] += 4
        for j in range(k,67):
            row[j] *= S
    for k in range(65):
        pivot = g[k][k]
        require(S<=pivot<2**29,"pivot")
        for i in range(k+1,65):
            for j in range(i,67):
                g[i][j] -= div(g[k][i]*g[k][j],pivot)
                require(-2**29<=g[i][j]<2**29,"schur")
    w = [[0,0] for _ in range(65)]
    for i in reversed(range(65)):
        for a in (0,1):
            top = Q*g[i][65+a]-sum(g[i][j]*w[j][a] for j in range(i+1,65))
            w[i][a] = div(top,g[i][i])
            require(abs(w[i][a])<=8*Q,"output")
    return np.array(w,dtype=np.int64)


def suite(groups):
    zero = np.zeros((65,67),dtype=np.int64)
    maximum = np.full((65,67),8000,dtype=np.int64)
    maximum[:,-1] = 0
    samples = {**groups,"cold":zero,"duplicate":maximum}
    rng = np.random.default_rng(24122611)
    for n in (1,11,63,90,500,8000):
        x = rng.integers(0,2,size=(n,65))
        x[:,-1] = 1
        y = np.eye(2,dtype=np.int64)[rng.integers(0,2,n)]
        samples["random-"+str(n)] = np.c_[x.T@x,x.T@y]
    tests = {key:(pack(t,int(t[64,64])),BYTES+7,SCRATCH+31,0,mirror(t)) for key,t in samples.items()}
    raw = tests["pooled"][0]
    def bad(k,b,status,c=BYTES,d=SCRATCH+31):
        tests[k] = b,c,d,status,None
    bad("cut",raw[:-1],101)
    bad("extra",raw+b" ",101)
    bad("short-out",raw,101,c=BYTES-1)
    bad("short-work",raw,101,d=SCRATCH-1)
    for i,(pos,v) in enumerate([(0,0),(4,64),(8,3),(12,8001)]):
        bad("header-"+str(i),raw[:pos]+struct.pack("<I",v)+raw[pos+4:],102)
    bad("last",raw[:-4]+struct.pack("<I",8001),103)
    # Invalid producer statistics test arithmetic guards, outside pack()'s profile.
    for k,idx,val,status in (("indefinite",1,4,104),("overflow",1,8000,105),
                              ("large-weight",65,33,106)):
        a = zero.copy()
        a[0,idx] = val
        bad(k,struct.pack("<4sIII",b"HJ16",65,2,8000)+a.astype("<u4").tobytes(),status)
    for i in range(12):
        tests[f"time-{i}"] = tests["pooled"]
    return tests


def native_joint(chain,toolchain,compiler,groups):
    return run_native(chain,toolchain,compiler,groups,(HERE/"joint.hepta").read_bytes(),suite(groups))


def run_native(chain,toolchain,compiler,groups,source,tests):
    sys.path.insert(0,str(chain/"qualification/trajectory-useful-learning"))
    import hia_residual_probe as loader
    import hia_full_residual_probe as probe
    _,cc,meta = loader.pinned_source(chain,toolchain.resolve(),compiler)
    with tempfile.TemporaryDirectory() as d:
        tick = time.perf_counter_ns()
        lib,build = loader.build_kernel(source,cc,Path(d))
        build_ns = time.perf_counter_ns()-tick
        require(not build["fallback_used"] and not build["python_emitter_used"],"backend")
        req = dict(library=str(lib),artifact_sha256=build["artifact_sha256"],cases=[
            dict(name=k,wire_hex=b.hex(),output_capacity=out,scratch_capacity=aux,
                 coordinate_count=0 if code in (101,102) else (SCRATCH+15)//16) for k,(b,out,aux,code,_) in tests.items()])
        proc = subprocess.run([sys.executable,"-I","-S","-B",str(Path(probe.__file__)),
             "--native-worker"],input=encoded(req),capture_output=True,timeout=45)
        require(not proc.returncode,proc.stderr.decode()[:800])
        response = json.loads(proc.stdout)
    require(not proc.stderr and not response["hepta_modules_loaded"] and
            response["artifact_sha256"]==build["artifact_sha256"],"worker")
    log,heads,times = [],{},[]
    for (k,(b,cap,aux,code,w)),out in zip(tests.items(),response["cases"],strict=True):
        require(out["name"]==k and not out["abi_status"] and out["status"]==code,
                f"status {k} expected {code}, found {out['status']}")
        buf = bytes.fromhex(out["output_hex"])
        raw = w.astype("<i4").tobytes() if w is not None else b""
        require(buf==raw.ljust(cap,b"\xa5") and out["input_and_guards_unchanged"] and
                out["scratch_suffix_unchanged"],"buffer "+k)
        if k.startswith("time-"):
            times.append(out["native_call_wall_ns"])
        else:
            log.append([k,probe.digest(b),cap,aux,code,probe.digest(buf)])
        if k in groups:
            heads[k] = np.frombuffer(buf[:BYTES],dtype="<i4").reshape(65,2).astype(np.int64)
    return heads,dict(build=build,source=probe.digest(source),compiler=meta["compiler_sha256"],
                      cases=len(log),rejected=sum(int(t[4]!=0) for t in log),panel=root(log),
                      measurement=dict(compile_ns=build_ns,native_ns=times))
