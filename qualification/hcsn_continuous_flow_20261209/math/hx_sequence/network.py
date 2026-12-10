"""Clamped continuous cost-boundary RNN, using the R2 negative-drift cell."""
from pathlib import Path
import ctypes as ct
import numpy as np
from scipy.special import expit
import tempfile,subprocess,sys,os
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
sys.path.insert(0,str(HERE.parent/'matched_baselines'))
import run as benchmark
from label_boundary.study import phys
names=('Flow','NoWait','Mid','Risk','Equity','NoPrice','Gate')
width=26
MAXERR={}
def setup():
    global lib,table
    with tempfile.TemporaryDirectory() as work:
        so=Path(work)/'cell.so'
        subprocess.run(['gcc','-O3','-fno-fast-math','-ffp-contract=off','-std=c11','-fPIC','-shared',str(HERE/'physics.c'),'-o',str(so),'-lm'],check=True)
        lib=ct.CDLL(str(so))
    par=np.ctypeslib.ndpointer(dtype=np.float64,flags='C_CONTIGUOUS')
    lib.runstep.argtypes=[ct.c_int]*3+[par]*4
    lib.runstep.restype=ct.c_double
    p=phys().cell
    table=np.array([p.extension(.03+.1*j/1024.)[:2] for j in range(1025)])
    table[:,1]/=10240.
def init(name,seed):
    r=np.random.default_rng(seed)
    h=width
    P=dict(w=r.normal(size=(2,2*h))*.7,rec=r.normal(size=(h,2*h))/np.sqrt(h),
           b=np.zeros(2*h),out=r.normal(size=(8*h,10))*np.sqrt(2/(8*h+10)),intercept=np.zeros(10))
    if name in ('Flow','NoWait','Mid','Equity'):P['ug']=np.zeros(h)
    if name in ('Flow','NoWait','Mid','Risk'):P['wg']=np.zeros(h)
    return P
def gains(P):
    return np.ascontiguousarray(np.r_[P.get('ug',np.zeros(width)),P.get('wg',np.zeros(width))])
def step(proj,u,mode):
    m=len(proj)
    val=np.empty((m,width,10))
    err=lib.runstep(m,width,mode,np.ascontiguousarray(proj),u,table,val)
    if not 0<=err<1e-9:raise ArithmeticError(err)
    MAXERR[mode]=max(MAXERR.get(mode,0.),err)
    return val
def forward(x,P,mode):
    n=len(x)
    u=expit(gains(P))
    g=.0625+.375*u
    du=.375*u*(1.-u)
    prev=np.zeros((n,width))
    event=np.zeros_like(prev)
    trace=[]
    carry=(mode!=1)
    for i in range(8):
        proj=x[:,i]@P['w']+prev@P['rec']+P['b']
        tape=step(proj,g,mode)
        candidate=tape[:,:,0]
        prob=tape[:,:,1]
        alive=1.-event if carry else 1.
        gate=alive*prob
        state=prev+gate*(candidate-prev)
        trace.append((prev,alive,tape,gate,state))
        prev=state
        event=gate
    flat=np.concatenate([t[-1] for t in trace],axis=1)
    logits=flat@P['out']+P['intercept']
    def backward(dout):
        G={k:np.zeros_like(t) for k,t in P.items()}
        G['out']=flat.T@dout
        G['intercept']=dout.sum(0)
        dst=(dout@P['out'].T).reshape(n,8,width)
        dh=dp=0.
        for i in range(7,-1,-1):
            last,alive,tape,p,_=trace[i]
            dh=dh+dst[:,i]
            de=dp+dh*(tape[:,:,0]-last)
            dc,df=dh*p,de*alive
            dp=-de*tape[:,:,1] if carry else 0.
            dz=dc*tape[:,:,2]+df*tape[:,:,6]
            dq=dc*tape[:,:,3]+df*tape[:,:,7]
            for j,key in enumerate(('ug','wg')):
                if key in P:
                    G[key]+=(dc*tape[:,:,4+j]+df*tape[:,:,8+j]).sum(0)*du[width*j:width*(j+1)]
            D=np.concatenate((dz,dq),axis=1)
            G['b']+=D.sum(0)
            G['rec']+=last.T@D
            G['w']+=x[:,i].T@D
            dh=dh*(1.-p)+D@P['rec'].T
        return G
    return logits,backward,None
def attach():
    benchmark.initialize=init
    benchmark.MODELS=names
    benchmark.FORWARD={name:(lambda x,p,i=i:forward(x,p,i)) for i,name in enumerate(names)}
    benchmark.COUNTS={name:sum(a.size for a in init(name,123).values()) for name in names}
    benchmark.HERE=HERE
if __name__=='__main__':
    setup()
    attach()
    import json
    from threadpoolctl import threadpool_limits
    with threadpool_limits(limits=1):
        benchmark.run(Path(sys.argv[1]),Path(sys.argv[2]),sys.argv[3])
    benchmark.save(Path(sys.argv[2])/'MAXERR.json',MAXERR)
