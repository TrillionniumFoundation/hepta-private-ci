"""Use only a preceding calibration block. No labels required for the admission decision."""
from pathlib import Path
import sys,json
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from r11_guard import moments,base,infer,LOOKS,LEFT,RIGHT,CAP,need,S,sha,F
from r11_local import HAZARD,OFFSET
SEED=int(sha(b'r11/fresh/paired/terminal/policy-v1')[:8],16)
def select(summary,n,*,assumptions=False):
    status,v=infer(*summary,n,assumptions=assumptions)
    if v is None or status=='eligible':return status
    (a,b),(h,k),(c,d)=v
    if (S//4<=a<=b<=49*S//100 and 2*S//5<=h<=k<=S*(1-2*HAZARD)
        and OFFSET*S<=c<=d<=RIGHT*S):
        return 'eligible'
    if (b<S//4 or a>49*S//100 or k<2*S//5 or h>4*S//5 or
        c>S*RIGHT or d<S*OFFSET or (h>S*(1-2*HAZARD) and d<S*LEFT)):
        return 'reject'
    return 'uncertain'
class Monitor:
    def __init__(self):self.spent=0
    def inspect(self,summary,n,*,assumptions=False):
        if self.spent+3>CAP:return 'expired'
        self.spent+=3
        return select(summary,n,assumptions=assumptions)
def duel():
    import numpy as np
    rng=np.random.Generator(np.random.PCG64(SEED))
    count=Monitor()
    a=b=t=w=seen=0
    rows=[]
    for n in LOOKS:
        while seen<n:
            m=min(8192,n-seen)
            X,Y,E=base.batch(rng,m,800,180)
            i,j,k=moments(X)
            a+=i;b+=j;t+=k
            w+=int((X[:,62]*Y[:,62]*E[:,63]).sum())
            seen+=m
        normal=(a,b,t)
        forced=(a,b,w)
        cautious=infer(*normal,n,assumptions=True)[0]
        good=count.inspect(normal,n,assumptions=True)
        bad=count.inspect(forced,n,assumptions=True)
        rows.append(dict(n=n,counts=[a,b,t,w],initial=cautious,active=good,tail=bad))
        print(n,good,bad,cautious,file=sys.stderr,flush=True)
        if n>=1048576:break
    need(select(normal,n)=='unidentified'and good=='eligible'and bad=='reject','supported and unsupported')
    return dict(seed=SEED,spent=count.spent,rows=rows)
if __name__=='__main__':print(json.dumps(duel(),indent=1,sort_keys=True))
