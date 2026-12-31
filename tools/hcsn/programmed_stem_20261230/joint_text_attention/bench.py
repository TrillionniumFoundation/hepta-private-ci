from pathlib import Path
import sys,json,hashlib,time
D=Path(__file__).resolve().parent
E=D.parent
W=E.parent/"work"
sys.path[:0]=[str(D),str(W/"np"),str(E/"joint_books"),str(E/"joint_story")]

import ctypes as C
import os,subprocess,tempfile,statistics
from books import np,sha,step,require
from attention import expand
MODES=("sty2","ready","kv64","kv8","packed8","factored8","shift")
BYTES=dict(zip(MODES,(64,32,2816,352,8,8,8)))
FLAGS="-O3 -std=c11 -fPIC -fno-fast-math -ffp-contract=off -Wall -Wextra -Werror -shared".split()
def precompute(c):
    x,t=c.x,c.dt
    u=.825-x
    y=u.clip(min=0)
    r=np.exp(-y)
    f=np.where(u>=0,(.625+.5*y)*(r*r),1-.375*np.exp(2*np.minimum(u,0)))
    lam=.5+f
    e=np.exp(-.75*t)
    w=np.exp(-lam*t)
    gap=(lam-.75)*t
    small=abs(gap)<1e-4
    v=np.where(small,gap,0)
    integral=t*np.where(small,e*(1+v*(-.5+v*(1/6-v/24))),
                np.where(gap>=0,e,w)*(-np.expm1(-abs(gap))/np.where(small,1,abs(gap))))
    m=.1875*f*integral
    rb,ra=step(x,t,np.zeros_like(x),np.zeros_like(x))
    coef=np.concatenate([e,m,rb,w,ra,c.eq,np.array([c.r])])
    require(coef.dtype==np.float32 and coef.shape==(13,))
    return coef

class Engine:
    def __init__(self,c,weights):
        require(sys.byteorder=="little")
        d=W/"joint_text_attention"
        d.mkdir(parents=True,exist_ok=True)
        with tempfile.TemporaryDirectory(dir=d) as tmp:
            path=Path(tmp)/"ops.so"
            subprocess.run(["cc",*FLAGS,str(D/"kernels.c"),"-lm","-o",str(path)],
                env={**os.environ,"TMPDIR":tmp},check=True)
            self.lib=C.CDLL(str(path))
        f=self.lib.replay
        f.argtypes=[C.c_int]*3+[C.c_void_p]*3+[C.c_float]+[C.c_void_p]*3
        f.restype=None
        self.f=f
        self.coef=precompute(c)
        q,k,v=weights
        self.gamma=float(8*q[3,0,2])
        require(self.gamma==.0625)
        z=np.arange(9,dtype="f4")*.25-1
        a=np.exp(-np.arange(8,dtype="f4")**2)
        b=np.exp(self.gamma*(z[:,None]*z))
        val=2*np.unpackbits(np.arange(256,dtype="u1")[:,None],axis=1,bitorder="little").astype("f4")-1
        self.table=np.r_[a,b.ravel(),(b[:,:,None]*a).ravel(),val.ravel()]
        require(self.table.shape==(89+648+2048,) and self.table.dtype==np.float32)

    def call(self,mode,x,every=True,history=False):
        require(x.dtype==np.uint8 and x.ndim==2 and x.shape[1]==64 and x.flags.c_contiguous)
        rows=len(x)
        require(0<rows<=65536 and every in (False,True))
        output=np.empty((rows,64 if every else 1),"<u8")
        final=np.empty((rows,8),"f4")
        trace=np.empty((rows,64,8),"f4") if history else None
        require(not history or mode=="sty2")
        args=(MODES.index(mode),int(every),rows,x.ctypes.data,self.coef.ctypes.data,
              self.table.ctypes.data,self.gamma,output.ctypes.data,final.ctypes.data,
              trace.ctypes.data if history else None)
        t=time.perf_counter_ns()
        self.f(*args)
        elapsed=time.perf_counter_ns()-t
        digest=sha(trace.tobytes()+final.tobytes()) if history else None
        return output,elapsed,digest

    def check(self,x,keys,digest):
        for m in MODES:
            v,_,s=self.call(m,x,history=m=="sty2")
            if s is not None:require(digest==s,"STY2 state trajectory")
            require(np.array_equal(expand(v),keys),m+" online")
            out,_,_=self.call(m,x,False)
            require(np.array_equal(v[:,-1:],out),m+" terminal")
        return len(MODES)

    def timing(self,x,repeat=9):
        out={}
        for every,tag in [(False,"prefill_terminal"),(True,"online_every")]:
            ref=self.call("shift",x,every)[0]
            rows={m:[] for m in MODES}
            for i in range(repeat+1):
                j=i%len(MODES)
                order=MODES[j:]+MODES[:j]
                for m in order[::1 if i%2==0 else -1]:
                    pred,ns,_=self.call(m,x,every)
                    require(np.array_equal(pred,ref),m)
                    if i:rows[m].append(ns)
            out[tag]={m:dict(raw_ns=times,median_ns=statistics.median(times),
                      ns_per_input=statistics.median(times)/x.size,
                      ns_per_output=statistics.median(times)/ref.size) for m,times in rows.items()}
        return out
