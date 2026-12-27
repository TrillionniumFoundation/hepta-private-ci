"""Host preparation for the packed HIA transition. Load only the pinned pair."""
import ctypes as C
import json
from pathlib import Path
import subprocess
import sys
import time

import numpy as np

from artifact_set import sealed_load
from pair_minimax import require
from pair_nearest import nearest
from pair_review import exact,pack
from scope_panel import sha

HERE = Path(__file__).resolve().parent
SOURCE = "ffc5f8003140fbd249653fe8c0ef897a2de2a3e354f9fbcf7c4781b448bd30de"


def prepare(u,v):
    # Separate closed-form preparation in binary64, with no state update.
    x = .825-u.astype(float)
    dt = .05+.95/(1+np.exp(-v.astype(float)))
    y = np.maximum(x,0)
    z = np.exp(-y)
    j = 1-z
    call = j*j*((469/2474)*(2+z)+(2944/11133)*(3+2*z+z*z))+(640/3711)*(y*z**4-j)
    put = (1+3*y)*z**3
    hit = np.where(x>=0,(.625+.5*y)*z*z,1-.375*np.exp(2*np.minimum(x,0)))
    call,put,hit = [np.clip(item,0,1) for item in (call,put,hit)]
    rate = hit+.5
    steady = .5/rate
    decay = np.exp(-.75*dt)
    other = np.exp(-rate*dt)
    q = (rate-.75)*dt/2
    ratio = np.sinh(q)/np.where(abs(q)<1e-8,1,q)
    f = np.where(abs(q)<1e-8,1.,ratio)
    g = (.75/4)*hit*dt*np.sqrt(decay*other)*f
    b = (1-decay)*((3*call+9*put+4*hit*steady)/16)-g*steady
    a = (1-other)*steady
    return np.stack((decay,g,b,other,a),axis=0)


class Owner:
    def __init__(self,native,build):
        manifest = (HERE/"pair_renew.json").read_bytes()
        require((native/"manifest.json").read_bytes()==manifest)
        entry = json.loads(manifest)["artifacts"]["pair_renew"]
        require(sha((HERE/entry["source"]).read_bytes())==entry["source_sha256"])
        self.owned = []
        self.fns = sealed_load(native/"pair_renew.so",entry,self.owned,{"renew24":4,"renew31":4})
        require(sha((HERE/"scope_batch.c").read_bytes())==SOURCE)
        build.mkdir()
        target = build/"batch.so"
        subprocess.run(["cc","-std=c11","-O3","-Wall","-Wextra","-Werror","-fPIC","-shared",
                        "-Wl,-z,noexecstack","-o",target,HERE/"scope_batch.c"],check=True)
        self.host = sha(target.read_bytes())
        lib = C.CDLL(str(target.resolve()))
        self.batch = lib.scope_batch
        f64 = np.ctypeslib.ndpointer(dtype=np.float64,flags="C_CONTIGUOUS")
        u64 = np.ctypeslib.ndpointer(dtype=np.uint64,flags=("C_CONTIGUOUS","WRITEABLE"))
        self.batch.argtypes = [C.c_void_p,f64,C.c_size_t,C.c_size_t,C.c_size_t,C.c_int,C.c_int,u64]
        self.batch.restype = C.c_int
        self.convert = lib.scope_words
        self.convert.argtypes = [f64,C.c_int,C.c_int,u64]
        self.convert.restype = C.c_int
        self.profile(24,0)

    def profile(self,n,tight):
        require(n in (24,31) and tight in (0,1))
        self.n,self.tight = n,tight
        self.count = self.ns = 0

    def steps(self,c):
        require(c.ndim==4 and c.shape[0]==5)
        d = c.shape[1:]
        out = np.empty(d,dtype=np.uint64)
        fn = self.fns["renew"+str(self.n)]
        t = time.monotonic_ns()
        status = self.batch(fn,c,*d,self.n,self.tight,out)
        self.ns += time.monotonic_ns()-t
        if status:
            raise ValueError(f"batch rejected {status}")
        self.count += out.size
        return out

    def flow(self,u,v,gate):
        words = self.steps(prepare(u,v))
        b = (words>>32).astype(float)/(1<<self.n)
        return (6*(b-.375)/(1+np.exp(-gate.astype(float)))).astype("<f4")


def selftest(owner):
    rng=np.random.default_rng(8307554)
    x=rng.uniform(-8,8,size=(7,9,67))
    y=rng.uniform(-15,15,size=x.shape)
    c=prepare(x,y)
    counts = []
    for n in (24,31):
        for tight in (0,1):
            owner.profile(n,tight)
            actual=owner.steps(c)
            q=1<<n
            for i,j,k in np.ndindex(actual.shape):
                inputs=np.ascontiguousarray(c[:,i,j,k])
                coef=np.empty(5,dtype=np.uint64)
                require(owner.convert(inputs,n,tight,coef)==0)
                row=tuple(float(x) for x in inputs)
                if tight:
                    pair=nearest(row[:3],n)[0]+nearest(row[3:],n)[0]
                    # The word driver works on a Q56 truncation.
                    ref=tuple(int(x*(1<<56))/(1<<56) for x in row)
                    require(pair==(nearest(ref[:3],n)[0]+nearest(ref[3:],n)[0]))
                else:
                    pair=tuple(int(x*q) for x in row)
                require(tuple(coef.tolist())==pair)
                prev=(q//2,q//2) if j==0 else divmod(int(actual[i,j-1,k]),1<<32)
                require(pack(exact(prev,pair,n))==int(actual[i,j,k]))
            counts.append(owner.count)
    rejections=0
    for bad in ((1.,0.,0.,.5,0.),(0.,0.,1.01,.5,0.),(0.,0.,0.,.8,.21),
                (0.,0.,0.,.1,float("nan")),(0.,-.01,.3,.4,.1)):
        for n in (24,31):
            for tight in (0,1):
                require(owner.convert(np.array(bad),n,tight,np.empty(5,dtype=np.uint64))!=0)
                rejections+=1
    return dict(exact_counts=counts,refused=rejections,host=owner.host)


if __name__=="__main__":
    print(json.dumps(selftest(Owner(Path(sys.argv[1]),Path(sys.argv[2]))),sort_keys=True))
