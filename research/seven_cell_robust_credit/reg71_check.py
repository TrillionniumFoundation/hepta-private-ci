"""Independent CPU traversal with HIA calls and a per-prefix score array."""
import ctypes as c
from hashlib import sha256
from pathlib import Path
import subprocess
import sys
import tempfile
import numpy as np
from lineage_source import check,wire
from reg67_pool import U,load
from reg70_share import leaf


def run(n70,n67):
    first,mean,step=load(n67)
    second,shrink=leaf(n70)
    check(first and second)
    n=1<<20
    values=np.full((n,6),-1,dtype="<i8")
    with tempfile.TemporaryDirectory() as d:
        target=Path(d)/"tree.so"
        subprocess.run(["c++","-O2","-Wall","-Wextra","-Werror","-std=c++17","-fPIC","-shared",
                        "-Wl,-z,noexecstack",Path(__file__).with_name("reg71_tree.cc"),
                        "-o",target],check=True)
        lib=c.CDLL(str(target))
        compute=lib.enumerate20
        compute.argtypes=[c.c_void_p]*4
        compute.restype=c.c_uint64
        check(compute(mean,step,shrink,values.ctypes.data)==2*n-1)
    check(np.all((values>=0)&(values<=80*U**2)) and np.all(values[:,5]==20*U**2))
    ids=np.arange(n,dtype=np.uint32)
    edges=(ids^(ids>>1))&((1<<19)-1)
    boundary=np.bitwise_count(edges&((1<<4)|(1<<9)|(1<<14)))
    switches=np.bitwise_count(edges)
    def summarize(mask):
        x=values[mask]
        return [len(x),*x.sum(0).tolist()]
    delta=values[:,0:1]-values
    lo,hi=np.argmin(delta,0),np.argmax(delta,0)
    examples=sorted({*lo.tolist(),*hi.tolist(),0,n-1,*range(1,n,65537)})
    witness={str(i):values[i].tolist() for i in examples}
    return dict(h=20,unit=4*U**2,methods=["share","reset","inherit","mid","kt0","half"],
                states=n,total=values.sum(0).tolist(),wins=(delta<0).sum(0).tolist(),
                losses=(delta>0).sum(0).tolist(),argmin=lo.tolist(),argmax=hi.tolist(),
                switches=[summarize(switches==k) for k in range(20)],
                boundary=[summarize(boundary==k) for k in range(4)],witness=witness,
                score_sha256=sha256(values.tobytes()).hexdigest())


if __name__=="__main__":
    sys.stdout.buffer.write(wire(run(Path(sys.argv[1]),Path(sys.argv[2]))))
