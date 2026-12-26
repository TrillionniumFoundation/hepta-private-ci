"""Forward local-gradient sensitivity study using causal eligibility filters."""
from local import (train, data, mixer, roll, local_gradient, V, D, B, T,
                   Path, sys, np, initialize, clock, HERE)
from run import channels
import json
import ctypes as ct
from tempfile import TemporaryDirectory
import subprocess


class Eligibility:
    def __init__(self,mode):
        if mode=="tanh":
            self.args=(0.,0.,1.,1.)
        else:
            dc,dp=channels("two_hits" if mode=="two_hits" else "put")[2](.32)[2:]
            call=0 if mode=="leak" else .8*dc
            panic=0 if mode in ("leak","no_put") else .65*dp
            self.args=(.62-.38*(call+panic),.152*panic,.171,2.6)
        with TemporaryDirectory(dir=HERE) as tmp:
            so=Path(tmp)/"elig.so"
            subprocess.run(["c++",*train.FLAGS,str(HERE/"trace.cpp"),"-o",str(so)],check=True)
            self.lib=ct.CDLL(str(so))
        fp=np.ctypeslib.ndpointer(np.float64,flags=("C_CONTIGUOUS","ALIGNED"))
        ids=np.ctypeslib.ndpointer(np.uint8,flags=("C_CONTIGUOUS","ALIGNED"))
        self.lib.forward_trace.argtypes=[ct.c_int,ids,fp,ct.c_void_p,fp]+4*[ct.c_double]
        self.lib.forward_trace.restype=None

    def response(self,ids,m,prev=None):
        n=len(ids)
        if (ids.shape!=(n,T) or m.shape!=(n*T,D) or ids.max()>=V or n>B or
                (prev is not None and (prev.shape!=(n*T,V+D) or
                  prev.dtype!=np.float64 or not prev.flags.c_contiguous))):
            raise ValueError("lag response shape")
        f=np.empty((n*T,V+D))
        self.lib.forward_trace(n,ids,m,None if prev is None else prev.ctypes.data,f,*self.args)
        return f


def direction(op,p,f,elig,scale,depth):
    now,y,m,v=f
    z=v@p["h"]+p["b"]
    z-=z.max(1,keepdims=True)
    np.exp(z,out=z)
    z/=z.sum(1,keepdims=True)
    z[np.arange(len(z)),y]-=1.
    z/=len(z)
    u=(z@p["h"].T)*(1-v*v)
    local=np.vstack((op.scatter(now,u.reshape(-1,T,D)),m.T@u))
    a=None
    for _ in range(depth):
        a=elig.response(now,m,a)
        u=scale*(u@p["w"].T)
        local+=a.T@u
    return dict(e=local[:V],w=local[V:],h=v.T@z,b=z.sum(0))


def fit(op,tag,reader,elig,rows,seed,rounds,batch,rate,depth,scale,offset=12,cosine=False):
    p=initialize(rows)
    first,second=[{k:np.zeros_like(v) for k,v in p.items()} for _ in range(2)]
    ix=np.random.default_rng(seed*173).permutation(len(rows))[:rounds*batch].reshape(rounds,batch)
    for step,idx in enumerate(ix,1):
        data=roll(op,tag,p,rows[idx],True)
        grad=direction(op,p,data,elig,scale,depth)
        old={k:v.copy() for k,v in p.items()}
        train.update(p,grad,first,second,step,rounds if cosine else 610)
        factor=rate*min(1.,step/offset)/min(1.,step/32)
        for k in p:
            p[k][:]=old[k]+factor*(p[k]-old[k])
    return p


GRID=[
    (112,48,6.,0,0.),(144,32,6.,0,0.),(160,32,8.,0,0.),
    (112,48,6.,1,.65),(144,32,6.,1,.65),(160,32,8.,1,.65),
    (144,32,6.,1,.95),(144,32,6.,2,.65)
]


if __name__=="__main__":
    x,valid,_,_=train.read(Path(sys.argv[1]))
    rows=data.windows(x)
    op,tag,reader=mixer("put")
    elig=Eligibility("put")
    log=[]
    for config in GRID:
        started=clock()
        p=fit(op,tag,reader,elig,rows,13,*config)
        v,_=train.evaluate(op,reader,p,valid)
        r=dict(settings=config,val=float(v.mean()),cpu_s=clock()-started)
        log.append(r)
        Path(sys.argv[2]).write_text(json.dumps(log,indent=2)+"\n")
        print(r,flush=True)
