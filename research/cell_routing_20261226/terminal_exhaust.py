"""Exhaust all degenerate rectangles on the finite terminal grid in bounded batches."""
import ctypes as ct
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from time import perf_counter_ns as clock

from count_gate import kernel
from native_residual import PINS
from prefix import HERE,require
from terminal_box import SCALE as S


def counts(lo,hi):
    # For a fixed offset the two submission actions have disjoint winning sets.
    wins = 0
    for y in range(lo,hi):
        z = min(2*S,max(0,y-2*S))
        cut = S*(S+5*min(S,z))//(2*S+5*z)
        wins += S-cut
    total = (hi-lo)*(S+1)
    return [total,0,0,total-wins,wins,0,total-wins,0,wins,total-2*wins,wins,wins]


def main(chain,upstream,boot,checkout):
    helper = checkout/"hia_residual_probe.py"
    require(sha256(helper.read_bytes()).hexdigest()==PINS[helper.name],"compiler helper")
    sys.path.insert(0,str(checkout))
    import hia_residual_probe as h
    _,exe,_ = h.pinned_source(chain,upstream,boot/"native-compiler")
    source = (HERE/"terminal_fast.hepta").read_bytes()
    fixed = ("terminal_exhaust.cc","terminal_fast.hepta","terminal_exhaust.py","terminal_box.py",
             "native_residual.py","count_gate.py")
    result = dict(code={k:sha256((HERE/k).read_bytes()).hexdigest() for k in fixed},ranges=[],ns=[])
    with TemporaryDirectory() as t:
        d = Path(t)
        lib,info = h.build_kernel(source,exe,d)
        require(not info["fallback_used"] and not info["python_emitter_used"],"native")
        result["hia"] = info
        so = d/"exhaust.so"
        subprocess.run(["g++","-std=c++17","-O3","-shared","-fPIC","-Wall","-Wextra","-Werror",
                        str(HERE/"terminal_exhaust.cc"),"-o",str(so)],check=True)
        result["comparison"] = sha256(so.read_bytes()).hexdigest()
        fn = kernel(lib,"f0")
        test = ct.CDLL(str(so)).exhaust
        test.restype = ct.c_int
        test.argtypes = [ct.c_void_p,ct.c_int,ct.c_int,ct.POINTER(ct.c_uint64)]
        combined = [0]*12
        for lo in range(0,6*S+1,2048):
            hi = min(lo+2048,6*S+1)
            buf = (ct.c_uint64*12)()
            start = clock()
            status = test(fn,lo,hi,buf)
            elapsed = clock()-start
            require(status==0 and list(buf)==counts(lo,hi),"grid")
            combined = [a+b for a,b in zip(combined,buf,strict=True)]
            result["ranges"].append([lo,hi,list(buf)])
            result["ns"].append(elapsed)
            print(f"offsets {lo}..{hi-1} complete, cumulative {sum(combined)}",file=sys.stderr,flush=True)
        require(combined==counts(0,6*S+1) and sum(combined)==(6*S+1)*(S+1)*4,"partition")
        result.update(total=sum(combined),by_mask=[combined[k:k+3] for k in range(0,12,3)])
    print(json.dumps(result,indent=2,sort_keys=True))


if __name__=="__main__":
    main(*(Path(p).resolve() for p in sys.argv[1:]))
