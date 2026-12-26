"""Bounded sparse readout format and independent integer expectation."""
from contextlib import contextmanager
import json
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
import time

import numpy as np
from scipy.sparse import csr_matrix

from prefix import Q,encoded
from .specialize import fixed
from .check import HERE,require

N = 3649
WIDTH = 324
OFFSET = 16+N*8


def pack(x,w):
    require(x.dtype==w.dtype==np.int64 and 1<=x.shape[0]<=4096 and x.shape[1]==N and
            w.shape==(N,2) and np.all((-8*Q<=w)&(w<=8*Q)),"weight profile")
    require(x.has_canonical_format and np.all(np.diff(x.indptr)<=WIDTH) and
            np.all(x[:,N-1].toarray()==Q) and np.all((-Q<=x.data)&(x.data<=Q)&(x.data!=0)),
            "feature profile")
    body = np.empty((x.nnz,2),dtype="<u4")
    body[:,0] = x.indices
    body[:,1] = x.data+Q
    return struct.pack("<4sIII",b"HSP1",x.shape[0],x.nnz,N)+(w+8*Q).astype("<u4").tobytes()+body.tobytes()


def trunc(a):
    return np.sign(a)*(np.abs(a)//Q)


def examples():
    w = np.zeros((N,2),dtype=np.int64)
    w[0] = [1,-1]
    w[1] = [-8*Q,8*Q]
    w[-1] = [0,0]
    a = np.zeros((5,N),dtype=np.int64)
    a[:,-1] = Q
    a[0,0] = Q-1
    a[1,0] = -Q
    a[2,1] = -Q
    a[3,1] = Q-1
    x = csr_matrix(a)
    sample = pack(x,w)
    cases = {"signed":(sample,16*5+7,0,trunc(a@w))}
    z = np.zeros((2,N),dtype=np.int64)
    z[:,:WIDTH-1] = np.array([[Q],[-Q]])
    z[:,-1] = Q
    extreme = np.tile([8*Q,-8*Q],(N,1))
    stress = pack(csr_matrix(z),extreme)
    cases["extreme"] = stress,32,0,trunc(z@extreme)
    cap = 80
    def bad(name,code,data,n=cap):
        cases[name] = data,n,code,None
    def put(p,x,buf=sample):
        return buf[:p]+struct.pack("<I",x)+buf[p+4:]
    for name,data in [("cut",sample[:-1]),("long",sample+b"x"),("empty",b"")]:
        bad(name,101,data)
    bad("room",101,sample,cap-1)
    for name,pos,val in [("tag",0,0),("n",4,0),("excess",4,4097),("wide",8,5*WIDTH+1),
                         ("short",8,4),("features",12,N+1)]:
        bad(name,102,put(pos,val))
    bad("weight",103,put(OFFSET-4,16*Q+1))
    for name,pos,val in [("duplicate",OFFSET+8,0),("invalid",OFFSET,N),
                          ("zero",OFFSET+4,Q),("value",OFFSET+4,2*Q+1),
                          ("missing",len(sample)-8,1),("last-bias",len(sample)-4,2*Q-1),
                          ("extra-row",4,4)]:
        bad(name,104,put(pos,val))
    bad("missing-row",104,put(4,6),96)
    # Same total extent, but the second row is wider than allowed.
    first_end = OFFSET+(WIDTH-2)*8
    broken = put(first_end,N-1,stress)
    # Give the second row 324 distinct ordinary indices, followed by its bias.
    for j in range(WIDTH):
        broken = put(first_end+8+8*j,j,broken)
    bad("one-wide-row",104,broken,32)
    return cases


@contextmanager
def build(chain,toolchain,compiler,*,continuation=False,cumulative=False,adjacent=False):
    sys.path.insert(0,str(chain/"qualification/trajectory-useful-learning"))
    import hia_residual_probe as loader
    import hia_full_residual_probe as probe
    _,cc,meta = loader.pinned_source(chain,toolchain.resolve(),compiler)
    require(sum((cumulative,continuation,adjacent))<=1,"choose one native head")
    name = ("packed_cdf.hepta" if adjacent else "cumulative.hepta" if cumulative else
            "continuation.hepta" if continuation else "sparse.hepta")
    src = '\n'.join([(HERE/name).read_text(),fixed("hr_read","readbuf"),
                     fixed("write32","mutbuf")]).encode()
    with tempfile.TemporaryDirectory() as d:
        begin = time.perf_counter_ns()
        lib,build = loader.build_kernel(src,cc,Path(d))
        elapsed = time.perf_counter_ns()-begin
        require(not build["fallback_used"] and not build["python_emitter_used"],"wrong backend")
        def run(cases):
            req = dict(library=str(lib),artifact_sha256=build["artifact_sha256"],
                cases=[dict(name=k,wire_hex=raw.hex(),output_capacity=cap,scratch_capacity=11,
                coordinate_count=0) for k,(raw,cap,_,_) in cases.items()])
            proc = subprocess.run([sys.executable,"-I","-S","-B",str(Path(probe.__file__)),
                "--native-worker"],input=encoded(req),capture_output=True,timeout=45)
            require(not proc.returncode and not proc.stderr,proc.stderr.decode()[:800])
            reply = json.loads(proc.stdout)
            require(not reply["hepta_modules_loaded"] and
                    reply["artifact_sha256"]==build["artifact_sha256"],"worker")
            records = []
            for (k,(wire,cap,status,expect)),out in zip(cases.items(),reply["cases"],strict=True):
                want = expect.astype("<i8").tobytes() if expect is not None else b""
                if adjacent and expect is not None:
                    require(np.all((expect>0)&(expect<(1<<40))),"interval width")
                    want = b"".join(int(x).to_bytes(5,"little") for x in expect)
                require(out["name"]==k and out["abi_status"]==0 and out["status"]==status,
                        f"status {k}: {out['status']}")
                require(len(want)<=cap and bytes.fromhex(out["output_hex"])==want.ljust(cap,b"\xa5")
                        and out["input_and_guards_unchanged"] and out["scratch_suffix_unchanged"],
                        "wrong score or partial output: "+k)
                records.append((k,status,out["native_call_wall_ns"]))
            return records
        yield run,dict(source=probe.digest(src),compiler=meta["compiler_sha256"],build=build),elapsed


def smoke(chain,toolchain,compiler):
    with build(chain,toolchain,compiler) as (run,meta,_):
        checks = run(examples())
        return dict(meta=meta,status={k:status for k,status,_ in checks})


if __name__=="__main__":
    print(json.dumps(smoke(*map(Path,sys.argv[1:])),indent=2,sort_keys=True))
