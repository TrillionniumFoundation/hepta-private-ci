"""Spatial variation tests with original HCSN rates and positive theta spectrum."""
import sys,json,hashlib
from pathlib import Path
import numpy as np

HERE=Path(__file__).resolve().parent
ENGINE=HERE.parent
sys.path.insert(0,str(ENGINE))
LOCK='97d3e85f4c4bfe050e9a6dd84c270840d7fdd496aa1cf742f1b6b9b00fad8aad'


def need(ok,what):
    if not ok:
        raise ValueError(what)


def sha(b):
    return hashlib.sha256(b).hexdigest()


raw=(HERE/'FROZEN.json').read_bytes()
need(sha(raw+(HERE/'PROTOCOL_ZH.md').read_bytes())==LOCK,'protocol')
PLAN=json.loads(raw)
for k,pin in PLAN['pins'].items():
    if not k.startswith('data/'):
        need(sha((ENGINE/k).read_bytes())==pin,k)
from knowledge_distill.compress import D,compress,quant
import stem

modes=stem.ThetaMemory(backend='f64')
rates,weights=modes.rates,modes.weights
K=.75
need(np.min(abs(rates-K))>.2,'theta rates must be separated from boundary rate')


def lengths(x):
    return np.linalg.norm(x[:,1:]-x[:,:-1],axis=-1)


def resample(path):
    """Whole polygon, no original marks. Repeated positions have zero measure."""
    n=len(path)
    d=lengths(path)
    s=np.column_stack([np.zeros(n),np.cumsum(d,axis=1)])
    u=s[:,-1:]*np.arange(8)/7
    j=np.sum(s[:,None,1:]<u[:,:,None],axis=2).clip(0,path.shape[1]-2)
    row=np.arange(n)[:,None]
    den=d[row,j]
    t=np.divide(u-s[row,j],den,out=np.zeros_like(u),where=den!=0).clip(0,1)
    val=path[row,j]+t[:,:,None]*(path[row,j+1]-path[row,j])
    val[:,0],val[:,-1]=path[:,0],path[:,-1]
    val[s[:,-1]==0]=path[s[:,-1]==0,:1]
    return val.clip(-1,1)


def view(knots,which):
    need(knots.ndim==3 and knots.shape[1:]==(8,2) and np.isfinite(knots).all()
         and abs(knots).max()<=1,'eight points')
    if which=='lossy':
        f=7*(np.arange(8)/7)**2
        j=f.astype(int).clip(0,6)
        t=f-j
        knots=(knots[:,j]*(1-t[None,:,None])+knots[:,j+1]*t[None,:,None]).clip(-1,1)
    fractions=PLAN['views'][which]
    obs=[knots[:,0]]
    times=[2.]
    ends=[0]
    for i in range(1,8):
        total=14.*(2*i-1)/49 if which=='warp' else 2.
        prev=0.
        for f in fractions:
            pt=knots[:,i] if f==1 else (1-f)*knots[:,i-1]+f*knots[:,i]
            obs.append(pt)
            times.append(2. if f==0 else total*(f-prev))
            prev=f
        ends.append(len(times)-1)
    return np.stack(obs,axis=1).clip(-1,1),np.array(times),ends


def drivers(x):
    v=.5*np.diff(x,axis=1,prepend=x[:,:1])
    diag=x@np.array([[.5,.5],[.5,-.5]])
    tan=.7*(v/np.sqrt(np.sum(v*v,axis=2,keepdims=True)+.01))
    return np.pad(np.concatenate([x,v,diag,tan],axis=2),((0,0),(0,0),(0,8)))


def coeff(x):
    z=.825-x
    y=np.maximum(z,0.)
    e=np.exp(-y)
    d=-np.expm1(-y)
    call=d*d*((469/2474)*(2+e)+(2944/11133)*(3+2*e+e*e))
    call+=(640/3711)*(y*e**4-d)
    put=(1+3*y)*np.exp(-3*y)
    hit=np.where(z>=0,(.625+.5*y)*e*e,1-.375*np.exp(2*np.minimum(z,0)))
    nu=.5+hit
    eq=.5/nu
    steady=(3*np.clip(call,0,1)+9*put+4*eq*hit)/16
    return nu,eq,steady,hit


def convolution(p,q,t):
    """Integral exp(-p(t-s))*exp(-q*s), including equal rates."""
    w=abs(p-q)*t
    r=np.divide(-np.expm1(-w),w,out=np.ones_like(w),where=w!=0)
    return t*np.exp(-np.minimum(p,q)*t)*r


def advance(x,b,a,t):
    nu,eq,steady,h=coeff(x)
    lag=convolution(K,nu,t)
    y=b+(-np.expm1(-K*t))*(steady-b)+.1875*h*lag*(a-eq)
    z=a+(-np.expm1(-nu*t))*(eq-a)
    return y,z,(nu,eq,steady,h,lag)


def coupled(memory,b,a,info,t):
    nu,eq,steady,h,lag=info
    t=t[...,None]
    gain=-np.expm1(-rates*t)
    simple=rates*convolution(rates,K,t)
    second=(rates/(rates-K))*(lag[...,None]-convolution(rates,nu[...,None],t))
    y=memory*(1-gain)+steady[...,None]*gain
    y+=(b-steady)[...,None]*simple
    y+=(.1875*h*(a-eq))[...,None]*second
    return y


def encode(knots,which,method,mean_length):
    need(method in PLAN['methods'] and which in PLAN['views'],'profile')
    path,times,marks=view(knots,which)
    if method=='arc':
        return D.field(D.pen(resample(path)),'full')
    n=len(path)
    if method in ('locked','coarsened','coupled'):
        # Original marked endpoint and net displacement are available at block close.
        indices=np.searchsorted(marks,np.arange(path.shape[1]))
        x=D.pen(path[:,marks])[:,indices]
    else:
        x=drivers(path)
    d=lengths(path)
    total=d.sum(axis=1,keepdims=True)
    denominator=mean_length if method=='absolute' else total
    dt=np.divide(14*d,denominator,out=np.zeros_like(d),where=total>0)
    dt=np.column_stack([np.full(n,2.),dt])
    if method=='external':
        dt[:]=times
    if method=='nominal':
        dt.fill(2.)
    duration=np.concatenate([dt,dt],axis=0)
    b=np.full((2*n,16),.375)
    a=np.ones_like(b)
    memory=np.zeros((*b.shape,len(rates)))
    elapsed=np.zeros((2*n,1))
    hist=[]
    for j in range(path.shape[1]):
        u=.6*np.concatenate([x[:,j],-x[:,j]])
        t=duration[:,j,None]
        b0,a0=b,a
        b,a,info=advance(u,b,a,np.full_like(t,2.) if method=='theta' else t)
        if method=='coupled':
            memory=coupled(memory,b0,a0,info,t)
        else:
            elapsed+=t
            if method!='coarsened' or j in marks:
                gain=-np.expm1(-elapsed[...,None]*rates)
                memory=memory*(1-gain)+b[...,None]*gain
                elapsed.fill(0.)
        if j in marks:
            output=memory@weights
            hist.append(np.concatenate([4*(b-.375),2*(.75-a),3*(output-.375)],axis=1))
    need(np.isfinite(memory).all() and memory.min()>-1e-12 and memory.max()<1+1.e-12,
         'mode range')
    hi,lo=np.split(np.stack(hist,1),2)
    z=hi-lo
    z[:,1:,:16]-=np.exp(-1.5)*z[:,:-1,:16].copy()
    raw=z.reshape(n,-1)
    scale=np.linalg.norm(raw,axis=1,keepdims=True)
    need(np.min(scale)>1.e-12,'degenerate representation')
    return (raw/scale).astype('<f4')


def batch(x,which,method,mean_length):
    return np.vstack([encode(x[a:a+256],which,method,mean_length)
                      for a in range(0,len(x),256)])
