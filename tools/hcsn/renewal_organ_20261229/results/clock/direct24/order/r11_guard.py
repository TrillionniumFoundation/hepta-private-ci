"""Terminal-aware, label-free admission for a future stream under a stated sensor model."""
from pathlib import Path
from fractions import Fraction as F
from math import ceil,floor
import json,sys
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
import r11_monitor as base
from r11_monitor import BOX,need,S,CAP,sha
RATE=192
PPM=10**6
LEFT=F(-10,1000)
RIGHT=F(40,1000)
LOOKS=tuple(64<<j for j in range(18))
SEED=int(sha(b'r11/late-change/stationary-contrast/v1')[:8],16)
def moments(X):
    import numpy as np
    need(X.ndim==2 and X.shape[1]==64 and np.all((X==1)|(X==-1)),'binary streams')
    V=X.astype('i1',copy=False)
    return (int((V[:,0:62:2]*V[:,1:62:2]).sum()),int((V[:,0:63:3]*V[:,2:63:3]).sum()),
            int((V[:,62]*V[:,63]).sum()))
def interval(total,n,k):
    a,b=base.interval(total,n)
    bias=F(2*(2+k)*RATE,PPM)
    return max(F(-1),a-bias),min(F(1),b+bias)
def infer(first,second,last,n,*,assumptions=False):
    need(n in LOOKS and type(n)is int,'fixed look')
    if assumptions is not True:return 'unidentified',None
    a,b=interval(first,31*n,1)
    c,d=interval(second,21*n,2)
    g,h=interval(last,n,1)
    (p0,p1),(h0,h1)=BOX
    lower,upper=(2*p0-1)**2,(2*p1-1)**2
    lo,hi=1-2*h1,1-2*h0
    if b<lower*lo or a>upper*hi or d<lower*lo**2 or c>upper*hi**2:
        return 'reject',None
    if min(a,c)<=0:return 'uncertain',None
    u=(a*a/d,min(F(1),b*b/c))
    v=(c/b,min(F(1),d/a))
    if min(u)<=0:return 'uncertain',None
    offsets=[x/(2*r)for x in (a-h,b-g)for r in u]
    w=(min(offsets),max(offsets))
    pairs=[(u,(lower,upper)),(v,(lo,hi)),(w,(LEFT,RIGHT))]
    stats=[[floor(x*S),ceil(y*S)]for (x,y),t in pairs]
    if any(x>y or y<l or x>r for (x,y),(l,r)in pairs):return 'reject',stats
    if all(l<=x<=y<=r for (x,y),(l,r)in pairs):return 'eligible',stats
    return 'uncertain',stats
class Guard:
    def __init__(self):self.used=0
    def decide(self,counts,n,*,assumptions=False):
        if self.used+3>CAP:return 'expired'
        self.used+=3
        return infer(*counts,n,assumptions=assumptions)[0]
def simulate():
    import numpy as np
    rng=np.random.Generator(np.random.PCG64(SEED))
    token=Guard();logs=[]
    a=b=t=w=seen=0
    for n in LOOKS:
        while seen<n:
            m=min(16384,n-seen)
            X,Y,E=base.batch(rng,m,800,180)
            i,j,k=moments(X)
            # Counterfactual terminal transition fixed to hold its prior state.
            alt=Y[:,62]*E[:,63]
            a+=i;b+=j;t+=k;w+=int((X[:,62]*alt).sum())
            seen+=m
        true=(a,b,t);shift=(a,b,w)
        current=token.decide(true,n,assumptions=True)
        masked=token.decide(shift,n,assumptions=True)
        old=base.infer(a+w,b,n,trusted=True)[0]if n in base.LOOKS else None
        need(token.decide(true,n)=='unidentified','trust required')
        logs.append(dict(n=n,normal=current,terminal=masked,pooled=old,counts=[a,b,t,w]))
        print(n,current,masked,old,flush=True,file=sys.stderr)
    base_case=infer(a,b,t,seen,assumptions=True)
    shift_case=infer(a,b,w,seen,assumptions=True)
    need(shift_case[0]=='reject'and any(l['pooled']=='eligible'for l in logs),'tail false acceptance')
    e=Guard();e.used=CAP
    need(e.decide(true,seen,assumptions=True)=='expired','out of budget')
    return dict(seed=SEED,rate=RATE,scale=S,delay=[[q.numerator,q.denominator]for q in (LEFT,RIGHT)],
        tests=token.used,limit=CAP,normal=base_case,terminal=shift_case,logs=logs)
if __name__=='__main__':print(json.dumps(simulate(),indent=1,sort_keys=True))
