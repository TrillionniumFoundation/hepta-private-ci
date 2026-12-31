"""Independent float64 generator, terminal ledger and exhaustive stage-two policy control."""
from pathlib import Path
import json
import numpy as np
from scipy.linalg import expm
import itertools
D=Path(__file__).resolve().parent
def ensure(b):
    if not b:raise ValueError('independent comparison failed')
states=list(itertools.product(range(4),range(2),range(2)))
m,a,b=np.array(states).T
bits=np.arange(16)
def construct(w,k,f,r):
    T=np.zeros((16,16))
    A=np.where(a==0,.5,.625)
    B=.75*np.abs(9/16+w+5*a/32-b)
    active=bits[(m==0)|(m==2)]
    sync=np.where(np.where(a==b,1,-1)==k,A*B,0)
    for shift,rate in [(2,A-sync),(1,B-sync),(3,sync)]:
        T[active,active^shift]=rate[active]
    T[active,active+4]=f*(b[active]+1)/2
    T[4:8,10]=r
    T[bits,bits]=-T.sum(axis=1)
    P=expm(T)
    ensure(np.min(P)>-1e-13 and np.max(np.abs(P.sum(axis=1)-1))<1e-13)
    return P
paid=np.choose(m,[0,2/32,3/32,5/32])
score=np.where(m==3,-1.5,-.5*((1-b)+(a^b)+(m==1)))
def value(p,v,cost):
    mu=(v*p).sum(axis=-1)
    var=((v-np.expand_dims(mu,-1))**2*p).sum(axis=-1)
    return np.clip((mu-.5*(np.sqrt(1+var)-1)-cost)*8/9,-2,0)
def candidates(P,cost):
    end=score[None,:]-paid[None,:]+paid[:,None]
    return np.where(m==3,score,value(P,end,cost))-paid
def initial(P):return .625*P[2]+.375*P[3]

def verify():
    data=json.loads((D/'RESULTS.json').read_bytes())
    revert=((np.arange(4096)[:,None]>>bits)&1).astype(bool)
    base=construct(0,0,1/32,3/4)
    parent=value(initial(base),candidates(base,0),0)
    back=candidates(base,1/128)
    maxdiff=0
    checks=0
    ties=0
    unreachable=[]
    variations=[]
    for k,f,r in itertools.product((-1,0,1),(0,1/32,1/16,1/8,3/8),(0,3/4)):
        row=data['grid'][checks//4096]
        P=construct(1/8,k,f,r)
        keep=candidates(P,0)
        policy=np.where(revert,back[None,:],keep[None,:])
        gains=value(initial(P),policy,1/128)-parent
        idx=sum(1<<j for j in row['revert'])
        gap=gains[idx]
        expect=[float(v) for v in row['gap']]
        maxdiff=max(maxdiff,abs(gap-np.mean(expect)),abs(gains.max()-gap))
        ensure(abs(gains.max()-gap)<1e-12)
        ensure((gap>0)==(row['decision']=='gain') and row['unclear']==[])
        ensure(abs(gains[0]-float(row['keep_gap'][0]))<1e-12)
        n=int((gains.max()-gains<1e-12).sum())
        # Exact support: all active bit pairs, a first failure iff f>0, a reset iff f>0 and r>0.
        missing=8 if f==0 else (4 if r==0 else 0)
        ensure(n==1<<missing and (initial(P)[:12]==0).sum()==missing)
        unreachable.append(missing)
        variations.append(n)
        ties+=int(n>1)
        checks+=len(gains)
    ensure(maxdiff<1e-12 and checks==30*4096)
    return dict(policies_per_mode=4096,modes=30,checked=checks,
             max_f64_discrepancy=maxdiff,near_ties_by_mode=variations,
             modes_with_near_ties=ties,unreachable_choices=unreachable,threshold=1e-12)
if __name__=='__main__':
    print(json.dumps(verify(),sort_keys=True,separators=(',',':')))
