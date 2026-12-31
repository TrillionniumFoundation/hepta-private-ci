"""Blind to labels. Authorize only an externally supported homogeneous binary HMM."""
from pathlib import Path
from fractions import Fraction as F
from math import isqrt,ceil,floor
import json,sys
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from r11_plan import BOX,LOOKS,GRID,N,need,sha
K=24
CAP=32768
S=10**9
SEED=int(sha(b'r11/pre-label/transfer/v1')[:8],16)
def radius(n):
    q=(2*K*S*S+n-1)//n
    return F(1+isqrt(q-1),S)
def interval(total,n):
    need(type(total)is int and abs(total)<=n and (total-n)%2==0,'moments')
    x=F(total,n);r=radius(n)
    return max(-1,x-r),min(1,x+r)
def infer(u1,u2,n,*,trusted=False):
    need(n in LOOKS,'scheduled look')
    if not trusted:return 'unidentified',None
    a,b=interval(u1,32*n)
    c,d=interval(u2,21*n)
    (p0,p1),(h0,h1)=BOX
    upper=(2*p1-1)**2
    lower=(2*p0-1)**2
    v,w=1-2*h1,1-2*h0
    # Compare even before dividing, ruling out weak or negative autocorrelation.
    if b<lower*v or a>upper*w or d<lower*v*v or c>upper*w*w:
        return 'reject',None
    if min(a,c)<=0:return 'uncertain',None
    r=(max(0,a*a/d),min(1,b*b/c))
    t=(max(0,c/b),min(1,d/a))
    summary=[[floor(lo*S),ceil(hi*S)]for lo,hi in [r,t]]
    if (r[0]>r[1]or t[0]>t[1]or r[0]>upper or r[1]<lower or t[0]>w or t[1]<v):
        return 'reject',summary
    if lower<=r[0]<=r[1]<=upper and v<=t[0]<=t[1]<=w:
        return 'eligible',summary
    return 'uncertain',summary
class Budget:
    def __init__(self):self.used=0
    def check(self,u1,u2,n,*,trusted=False):
        if self.used+2>CAP:return 'expired',None
        self.used+=2
        return infer(u1,u2,n,trusted=trusted)
def observe(X):
    import numpy as np
    need(X.ndim==2 and X.shape[1]==N and np.all((X==1)|(X==-1)),'binary streams')
    A=X.astype('i1',copy=False)
    return int((A[:,0::2]*A[:,1::2]).sum()),int((A[:,0:63:3]*A[:,2:63:3]).sum())
def batch(rng,n,p,h):
    import numpy as np
    start=rng.integers(2,size=n,dtype='i1')*2-1
    change=1-2*(rng.integers(1000,size=(n,63),dtype='i2')<h).astype('i1')
    truth=np.cumprod(np.column_stack((start,change)),axis=1,dtype='i1')
    err=2*(rng.integers(1000,size=(n,N),dtype='i2')<p).astype('i1')-1
    return truth*err,truth,err
def run(rng,p,h,budget):
    trace=[];u1=u2=0;prev=0
    first=None
    for n in LOOKS:
        X,Y,E=batch(rng,n-prev,p,h)
        a,b=observe(X)
        if p==800 and h==180:
            # Opposite labels with reversed emission convention give identical observations.
            need(((-Y)*(-E)==X).all(),'observational twin')
        u1+=a;u2+=b
        status,iv=budget.check(u1,u2,n,trusted=True)
        if first is None and status in ('eligible','reject'):first=[n,status]
        trace.append([n,status])
        prev=n
    need(infer(u1,u2,prev)[0]=='unidentified','untested law')
    return dict(p=p,h=h,trace=trace,first=first,last=status,corr_sums=[u1,u2],bounds=iv)
def main():
    import numpy as np
    rng=np.random.Generator(np.random.PCG64(SEED))
    b=Budget()
    events=[run(rng,int(p*10),int(h*10),b)for p,h in GRID]
    for e in events:print(e['p'],e['h'],e['first'],e['last'],file=sys.stderr,flush=True)
    path=[(800,180),(800,180),(900,180),(900,180),(800,380),(800,180)]
    track=[]
    for p,h in path:
        n=32768
        x,y,_=batch(rng,n,p,h)
        v=observe(x)
        label,bounds=b.check(*v,n,trusted=True)
        track.append(dict(p=p,h=h,n=n,sums=v,decision=label,bounds=bounds))
    e=Budget();e.used=CAP
    need(e.check(0,0,64,trusted=True)[0]=='expired','finite tests')
    return dict(seed=SEED,looks=LOOKS,budget=CAP,spent=b.used,hoeffding_constant=K,
       error_upper=[CAP,1<<(K-1)],probability_scale=1000,moment_scale=S,panels=events,stream=track)
if __name__=='__main__':print(json.dumps(main(),indent=1,sort_keys=True))
