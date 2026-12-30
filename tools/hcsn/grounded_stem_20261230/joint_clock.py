"""Exact joint first/second moments for a stochastic HCSN extension with shared jumps."""
from __future__ import annotations
import itertools
import numpy as np
from scipy.linalg import expm
from .scale_replay import rates, require

STATES=np.array(list(itertools.product((0.,1.),repeat=2)))
PRODUCTS=((0,0),(0,1),(1,1))
K=.75
R=.5
KINDS=("independent","together","opposite","half")


def physical(drive):
    call,put,h=rates(np.asarray(drive,dtype=float))
    return (3*call+9*put)/16,h


def law(drive,mode):
    d,h=physical(drive)
    require(mode in KINDS,"unknown law")
    flip=(1-STATES)*R+STATES*h
    cap=flip.min(1)
    same=STATES[:,0]==STATES[:,1]
    fraction={"together":same,"opposite":~same,"independent":0.,"half":.5}[mode]
    shared=cap*fraction
    q=np.zeros((4,4))
    for j,v in enumerate(shared):
        q[j,j^3]=v
        q[j,j^2]=flip[j,0]-v
        q[j,j^1]=flip[j,1]-v
        q[j,j]=-q[j].sum()
    require(np.min(q-np.diag(q.diagonal()))>=0 and np.max(abs(q.sum(1)))<5.e-15,"invalid generator")
    target=d+STATES*h/4
    require(np.all((target>=0)&(target<=1)), "unbounded state")
    return q,target,shared


def operator(drive,mode):
    q,c,shared=law(drive,mode)
    # p(s), E[B_i 1_s], and three unconditional products
    M=np.zeros((15,15))
    M[:4,:4]=q.T
    for i in range(2):
        t=slice(4+4*i,8+4*i)
        M[t,:4]=np.diag(K*c[:,i])
        M[t,t]=q.T-K*np.eye(4)
    for j,(x,y) in enumerate(PRODUCTS):
        for a,b in ((x,y),(y,x)):
            M[j+12,4+4*a:8+4*a]+=K*c[:,b]
        M[j+12,j+12]=-2*K
    return M,shared


def initial(p=(.25,.25,.25,.25),b=(.5,.5)):
    p=np.asarray(p,dtype=float)
    require(p.shape==(4,) and np.all(p>=0) and abs(p.sum()-1)<1.e-13,"initial law")
    require(len(b)==2 and all(0<=v<=1 for v in b),"initial boundary")
    return np.r_[p,b[0]*p,b[1]*p,[b[i]*b[j] for i,j in PRODUCTS]]


def mean_cov(v):
    mean=np.array([v[4:8].sum(),v[8:12].sum()])
    cov=v[[[12,13],[13,14]]]-np.outer(mean,mean)
    require(abs(v[:4].sum()-1.)<2.e-12 and v[:4].min()>-2.e-13 and
            np.linalg.eigvalsh(cov)[0]>-2.e-13,"moment domain")
    return mean,cov


def advance(v,drive,dt,mode,speed=1.,correct=True):
    require(np.isfinite(dt) and dt>=0 and np.isfinite(speed) and speed>0,"invalid clock")
    M,shared=operator(drive,mode)
    # dtheta = speed * dt. Omitting the division is the intentional negative control.
    return expm((M/speed if correct else M)*(dt*speed))@v,shared


def flow(sequence,mode,start=None,clock="physical"):
    require(clock in ("physical","augmented","wrong"),"clock model")
    v=initial() if start is None else start.copy()
    writes=[]
    for drive,dt,speed in sequence:
        v,shared=advance(v,drive,dt,mode,1. if clock=="physical" else speed,clock!="wrong")
        writes.append(shared.tolist())
    return v,writes


def statistic(v,w=(1.,-1.),copies=1,risk=1.):
    require(type(copies)==int and copies>=1 and np.isfinite(risk) and risk>=0,"population")
    m,C=mean_cov(v)
    x=float(m@w)
    var=max(0.,float(np.asarray(w)@C@w)/copies)
    # NDU special case kappa=1, epsilon=0.
    return dict(mean=x,variance=var,utility=x-risk*var/(1.+np.sqrt(1.+var)))


def simulated(sequence,mode,n,seed):
    """Uniformisation with exact exponential boundary drift between events."""
    rng=np.random.default_rng(seed)
    state=rng.integers(0,4,size=n,dtype=np.int64)
    b=np.full((n,2),.5)
    ticks=changes=joint=0
    for drives,dt,_ in sequence:
        q,c,_=law(drives,mode)
        P=np.eye(4)+q/2.
        require((P>=0).all(),"insufficient dominating rate")
        cumul=P.cumsum(axis=1)
        cumul[:,-1]=1.
        active=np.arange(n)
        time=np.zeros(n)
        while len(active):
            left=dt-time[active]
            jumps=rng.exponential(.5,len(active))
            step=np.minimum(left,jumps)
            z=c[state[active]]
            b[active]=z+(b[active]-z)*np.exp(-K*step[:,None])
            time[active]+=step
            active=active[jumps<left]
            src=state[active]
            innovation=rng.random(len(active))
            dst=(innovation[:,None]>=cumul[src]).sum(axis=1)
            ticks+=len(dst)
            changes+=int((src!=dst).sum())
            joint+=int(((src^dst)==3).sum())
            state[active]=dst
    return b,dict(proposals=ticks,transitions=changes,shared=joint)
