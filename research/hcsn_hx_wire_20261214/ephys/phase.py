"""Smooth periodic state with projected equity and loss forces."""
import ctypes as ct
from pathlib import Path
import itertools,json,subprocess,sys,tempfile
import numpy as np
import benchmark as b
import shifts
from scipy.interpolate import CubicHermiteSpline

def make():
    with tempfile.TemporaryDirectory() as d:
        path=Path(d)/"osc.so"
        subprocess.run(["g++","-std=c++17","-shared","-fPIC","-O3",str(b.HERE/"phase.cc"),"-o",str(path)],check=True)
        f=ct.CDLL(str(path)).phase
        arr=np.ctypeslib.ndpointer(np.float64,flags=("ALIGNED","C_CONTIGUOUS"))
        f.argtypes=[arr,ct.c_double,ct.c_double,arr,ct.c_int,arr,ct.c_int,ct.c_double,
                    np.ctypeslib.ndpointer(np.uint8,flags=("ALIGNED","C_CONTIGUOUS")),arr]
        f.restype=ct.c_int
        return f

def main(folder=None):
    current,y=b.data(folder)
    f=make()
    fitter=shifts.build()
    offset=np.random.default_rng(1983).integers(0,2000,(1024,5),dtype=np.int32)
    offset[0]=0
    out={}
    for panel in "AB":
        h,q=b.contract(**b.PANELS[panel])
        for mode,k,g in (("both",.8,.65),("off",0.,0.),("call",.8,0.),("loss",0.,.65)):
            if panel=="B" and mode=="off":continue
            z=np.arange(5121)/1024
            c,p,dc,dp=b.pair(h,q,z)
            op=CubicHermiteSpline(z,np.stack([c,p],1),np.stack([dc,dp],1))
            table=np.ascontiguousarray(op.c.transpose(1,0,2))
            cfg=np.array([(.1/t,r,k,g,1. if tau==0 else -np.expm1(-.1/tau))
                          for t,r,tau in itertools.product(np.geomspace(2.5,17.,11),np.linspace(1.,9.,12),np.linspace(0,10,8))])
            def sim(params,gain=1.,n=b.N):
                ev=np.empty((len(params),n),np.uint8)
                stats=np.empty((len(params),4))
                assert f(table,*op(.32),current,n,params,len(params),gain,ev,stats)==0
                assert np.isfinite(stats).all() and np.max(stats[:,3])<1.5
                return ev,stats
            pred,stats=sim(cfg)
            result=b.test(y,pred,cfg)
            audit=np.empty((len(offset),5,5),np.int32)
            fitter(pred,len(cfg),y.astype(np.int32),len(y),offset,len(offset),audit)
            selected=cfg[result["selected"]]
            tol=1e-5
            _,a=sim(selected,1.+tol,500)
            _,c=sim(selected,1.-tol,500)
            _,r=sim(selected,1.,500)
            diff=abs((a[:,1]-c[:,1])/(2*tol)-r[:,2])
            rel=float(np.max(diff/(1.+abs(r[:,2]))))
            sensitivity={}
            for phi in (.98,.995,1.005,1.02):
                e,_=sim(selected,phi)
                held=np.concatenate([e[i,b.L*i:b.L*(i+1)] for i in range(5)])
                sensitivity[str(phi)]=b.metrics(b.foldscore(y,held,40).sum(0))
            out[panel+"_"+mode]=dict(result,peak=float(stats[result["selected"],0].max()),
                prefix_error=rel,max_step=float(stats[:,3].max()),gain=sensitivity,
                random_shift=shifts.reduce([audit],[mode]))
    return out
if __name__=="__main__":
    print(json.dumps(main(*sys.argv[1:]),separators=(",",":"),allow_nan=False))
