import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from native import *
import subprocess,statistics
NAMES=("dictionary","attention","dictionary8","attention8","strict8","hia")
class Driver:
    def __init__(self,w,path):
        self.hia=Engine(w,path)
        output=Path(path)/"controls.so"
        args=["c++","-std=c++17","-O3","-Wall","-Wextra","-Werror","-shared","-fPIC",
            "-ffp-contract=off","-fno-fast-math",str(D/"cores.cpp"),"-o",str(output)]
        subprocess.run(args,check=True,env={**os.environ,"TMPDIR":str(path)})
        self.lib=ct.CDLL(str(output))
        self.fn=self.lib.contest
        self.fn.argtypes=[ct.c_int,ct.c_void_p,ct.c_int,ct.c_void_p,ct.c_void_p]
        self.fn.restype=ct.c_int
    def run(self,name,b):
        n=len(b)//8
        need(1<=n<=4096 and len(b)==8*n)
        if name=="hia":
            raw=self.hia.raw(b)
            return raw[:560],list(struct.unpack("<"+"Q"*n,raw[560:])),(0,0,0)
        out=(ct.c_uint64*n)()
        stats=(ct.c_uint64*3)()
        mode=NAMES.index(name)
        need(self.fn(mode,b,n,out,stats)==0)
        return None,list(out),tuple(stats)
    def benchmark(self,batches):
        rows={m:[] for m in NAMES}
        out={m:[] for m in NAMES}
        # Bulk Python/ABI wall time, same immutable prepacked commands.
        for j in range(8):
            k=j%len(NAMES)
            for mode in NAMES[k:]+NAMES[:k]:
                start=time.perf_counter_ns()
                ys=[self.run(mode,b)[1] for b in batches]
                delta=time.perf_counter_ns()-start
                if not j:out[mode]=ys
                else:
                    need(ys==out[mode])
                    rows[mode].append(delta)
        return dict(ns=rows,stories=len(batches),commands=sum(map(len,batches))//8,
                    questions=sum(sum(b[i]==4 for i in range(0,len(b),8)) for b in batches))
