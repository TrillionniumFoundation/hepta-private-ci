"""Find and verify synthetic opposing decisions using only integer event ticks."""
from pathlib import Path
import json, sys, hashlib, runpy
HERE=Path(__file__).resolve().parent
def pinned(name,h):
    p=HERE/name
    if hashlib.sha256(p.read_bytes()).hexdigest()!=h:raise ValueError(name)
    return runpy.run_path(str(p))

ref=pinned("history_av_clock_poly.py","b893c8990b9171b54c198e4c79fe8b6f6f5594e1b7d305acd404e30c495010bc")
clock=ref["clock"]
np=ref["np"]
need=ref["need"]
driver=pinned("history_av_clock_event.py","5f6855c922bc5b4c824c66e9c4f36bb360231a28fbf6f24c0da8822d66fb815f")
DEG=(1,3,5,7)

def approximate(seq):
    """Floating proposal only. The saved witnesses are rechecked exactly and natively."""
    shape=seq.shape[:-1]
    x=seq.reshape(-1,21)
    cols=[]
    for j in range(2):
        table=np.array([ref["coefficients"](j,m) for m in (0,1)],float)
        m=np.zeros((4,len(x)),float)
        m[0]=.5
        d=np.zeros_like(m)
        s=d.copy()
        a=np.full((len(x),2),.5)
        b=a.copy()
        for u in x.T:
            z=clock.TABLE[u+1,j]
            b=z[:,0]*b+z[:,1]*a+z[:,2]
            a=z[:,3]*a+z[:,4]
            p,q,v,c,r,g,h,t=table[abs(u)].T
            u=u[None]
            sn=r*s+g*d+h*u*m
            sn[0]+=t*u[0]
            dn=p*d+q*u*m
            dn[0]+=c*u[0]
            mn=p*m
            mn[0]+=v
            mn[1:]+=q*u*d[:-1]/4
            m,d,s=mn,dn,sn
        cols.append(np.vstack([a[:,0]-a[:,1],np.cumsum(d,0)]))
        cols.append(np.vstack([b[:,0]-b[:,1],np.cumsum(s,0)]))
    f,_,t,s=cols
    return clock.quant(-4*f-3*t-1.5*s).reshape((5,)+shape)

def expand(signs):
    a=[32,32,32]
    for v in signs:a.append(max(a[-3:])+1 if v>0 else min(a[-3:])-1)
    return a

def search():
    # Three identical lags amplify a one-unit final discrepancy to three units.
    rng=np.random.default_rng(6094171)
    bins={}
    found={}
    for trial in range(64):
        if trial%4==0:
            samples=rng.integers(0,256,size=(4096,24),dtype=np.int64)
            seq=np.stack([np.sign(samples[:,3:]-samples[:,3-j:24-j]) for j in (1,2,3)],1)
            z=approximate(seq).sum(2)
            for i in np.flatnonzero(np.all(z[0]==z[1:],axis=0)):
                bins.setdefault(int(z[0,i]),samples[i].tolist())
        masks=np.arange(16384*trial,16384*(trial+1),dtype=np.int64)+(1<<20)
        seq=2*((masks[:,None]>>np.arange(20,-1,-1))&1)-1
        z=approximate(seq)*3
        for j,k in enumerate(DEG,1):
            if k in found:continue
            for i in np.flatnonzero(z[0]!=z[j]):
                center=int(z[0,i]+np.sign(z[j,i]-z[0,i]))
                if center in bins:
                    f=np.full((24,4),32,np.int64)
                    f[22,:2]=[64,0]
                    f[:,2]=expand(seq[i])
                    f[:,3]=bins[center]
                    found[k]=f
                    print("candidate",k,trial,flush=True)
                    break
        if len(found)==len(DEG):break
    return found

def verify(x,k,native):
    signed=clock.symbols(x[None])
    exact=ref["truncated"](signed,k,[k])[k]
    actual=native.fields(signed)[...,3]
    need(np.array_equal(actual,ref["direct"](signed)))
    a,b=[int((v*q).sum()) for v,q in (ref["project"](z) for z in (actual,exact))]
    need(a*b<0)
    return dict(degree=k,synthetic_input=x.tolist(),actual=a,truncated=b)

if __name__=="__main__":
    n=driver["Native"](Path(sys.argv[1]))
    found=search()
    result=[verify(x,k,n) for k,x in sorted(found.items())]
    clock.emit(Path(sys.argv[2]),dict(witnesses=result,synthetic_only=True,receipt=n.receipt()))
