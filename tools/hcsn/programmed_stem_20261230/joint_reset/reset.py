"""Causal evidence-only meta-selector. Compare two consistent predictive distributions."""
from pathlib import Path
import sys
D=Path(__file__).resolve().parent
sys.path[:0]=[str(D.parent/'joint_series')]
from integer_mix import np,check,Q,means,apportion,K

def infer(lm,m,h,e,*,hazard=1/128,initial=.1):
    n,t,k=lm.shape
    check(h.shape==e.shape==(n,t) and lm.shape==m.shape and k==K)
    check(0<=hazard<.5 and 0<initial<1)
    g=np.full(n,float(initial))
    f=np.full((n,k),Q//K,dtype='<u4')
    logits={key:np.empty((n,t),'f8') for key in ['prior','posterior','combined','cold','series','log_ratio','loss']}
    for j in range(t):
        peak=lm[:,j].max(axis=1)
        x=np.exp(lm[:,j]-peak[:,None])
        z=m[:,j]
        a=x*f/Q
        b=x/K
        active=means(a,z)
        reset=means(b,z)
        evidence=a.sum(1)
        null=b.sum(1)
        normal=g*evidence+(1-g)*null
        post=g*evidence/normal
        joint=post*active+(1-post)*reset
        logits['prior'][:,j]=g
        logits['posterior'][:,j]=post
        logits['combined'][:,j]=joint
        logits['series'][:,j]=active
        logits['cold'][:,j]=reset
        logits['log_ratio'][:,j]=np.log(evidence/null)
        logits['loss'][:,j]=-peak-np.log(normal)
        f=apportion(a)
        g=hazard+(1-2*hazard)*post
    def vote(z):return np.where(z>0,1,-1).astype('i1')
    def fallback(z):return vote(np.where(abs(z)<.125,h,z))
    c=logits['combined'];p=logits['series'];u=logits['cold']
    logits.update(primary=fallback(c),bare=vote(c),persistent=fallback(p),unconditional=fallback(u),
         ewma=vote(np.where(abs(c)<.125,e,c)),previous=fallback(logits['prior']*p+(1-logits['prior'])*u),
         hard=fallback(np.where(logits['posterior']>.5,p,u)),cold_bare=vote(u),persistent_bare=vote(p))
    return logits
