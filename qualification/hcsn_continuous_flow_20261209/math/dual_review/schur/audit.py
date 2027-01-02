"""Independent replay of all 80 fits using block means, Cholesky, and boundary bisection."""
from pathlib import Path
import os
os.sched_setaffinity(0,{0})
import sys,json,numpy as np
from scipy.linalg import cho_factor,cho_solve
from ..check import read,sha,oracle
from hidden_solve.audio.run import data,sha as hashbytes
from hidden_solve.audit import setup
here=Path(__file__).resolve().parent

def field():
    o=oracle()
    b,n,p,C,K0=map(float,(o.b,o.negative,o.positive,o.f_minus/o.r,o.s*o.reset_equity))
    lower=-.016
    upper=-.004
    alpha=1.5
    def odds(v):
        w=np.exp(v/2.)
        e=b*w*w
        en=n/(w*w*w)
        ep=p*w**4
        slope=e-alpha*en+2*ep
        price=K0-(e+en+ep+C)-slope*(-np.expm1(-3/320-alpha*(.2-v)))/alpha
        return price,slope*w*w*w/alpha
    h,z0=odds(lower)
    l,z1=odds(upper)
    def physical(inputs):
        lo=np.full_like(inputs,lower)
        hi=np.full_like(inputs,upper)
        for i in range(46):
            c=(lo+hi)*.5
            k,z=odds(c)
            L=(h-k)/(h-l)
            q=1.5*np.exp(alpha*(c-upper))-.5*(z-z0)/(z1-z0)
            lo=np.where(L/q<inputs,c,lo)
            hi=np.where(L/q<inputs,hi,c)
        B=b*np.exp((lo+hi)*.5)
        return np.column_stack(((B-B[:480].mean(0))/B[:480].std(0),np.ones(len(B))))
    return physical

def audit(path):
    pin=read(here/'SOURCE_MANIFEST.json')
    for f,h in pin['files'].items():assert sha(here.parent.parent/f)==h
    old=read(here.parent/'edit/RESULT.json')
    new=read(here/'RESULT.json')
    assert sha(here/'SOURCE_MANIFEST.json')==new['manifest']
    x,y,g=data(path,pin)
    Z=x.reshape(960,96)
    Z=(Z-Z[:480].mean(0))/Z[:480].std(0)
    fit=Z[:480]
    indices=[np.flatnonzero((g==k)&(y==i))[0] for k in range(4) for i in range(10)]
    labels=y[:480].copy()
    labels[indices]=(labels[indices]+1)%10
    _,cal=setup()
    phys=field()
    def means(X):
        return np.vstack([X[labels==k].sum(0)/(labels==k).sum() for k in range(10)])
    def unit(A):return A/np.sqrt(np.diag(A@A.T))[:,None]
    triangular=np.triu_indices(480,1)
    def model(kind):
        centers=means(fit)
        W=np.cov(fit-centers[labels],rowvar=False,bias=True)
        lam=1. if kind=='fixed' else np.mean(W.diagonal())
        M=cho_solve(cho_factor(W+lam*np.eye(96)),(centers-fit.mean(0)).T)
        Q=unit(Z@M)
        C=unit(means(Q[:480]))
        gamma=.5/np.median((1.-Q[:480]@Q[:480].T)[triangular])
        H=phys(np.exp(-gamma*(1.-Q@C.T)))
        return H
    def evaluate(H):
        target=np.where(labels[:,None]==np.arange(10),*cal['targets'][::-1])
        a,b=np.linalg.qr(np.vstack((H[:480],np.sqrt(.48)*np.eye(11))),mode='reduced')
        W=np.linalg.solve(b,a[:480].T@target)
        return (H[480:]@W).argmax(1)
    F=model('fixed')
    assert (evaluate(F)==y[480:]).sum()==old['initial']
    results={'fixed':0,'variable':0,'frozen':0}
    for j,i in enumerate(indices):
        labels[i]=y[i]
        for kind in ['fixed','variable']:
            w=evaluate(model(kind))
            expected=new['edits'][j][kind]
            digest=hashbytes(w.astype('u1').tobytes())
            assert digest==expected['winners'] and (w==y[480:]).sum()==expected['count']
            results[kind]+=len(w)
            if kind=='fixed':
                previous=old['pairs'][j]
                assert digest==previous['winner_hash']
                v=evaluate(F)
                assert (v==y[480:]).sum()==previous['readout_only_correct']
                assert (v!=w).sum()==previous['readout_disagrees']
                results['frozen']+=1
        if j%10==9:print(j+1,flush=True)
    for kind in ['fixed','variable']:
        for name in ['directions','all']:
            for j,clock in enumerate(('wall','cpu')):
                f=np.array([v[kind]['full'][name][j] for v in new['edits']])
                e=np.array([v[kind]['edit'][name][j] for v in new['edits']])
                actual=new['summary'][kind+'_'+name+'_'+clock]
                assert abs(np.median(f/e)-actual['median_speed'])<1.e-12 and int((e<f).sum())==actual['edit_faster']
                assert abs(new['cache_build'][kind][j]+e.sum()-actual['total_edit_plus_cache'])<1.e-10
    return dict(script=sha(Path(__file__)),results=sha(here/'RESULT.json'),original=sha(here.parent/'edit/RESULT.json'),
                winners_fixed=results['fixed'],winners_variable=results['variable'],frozen_counts=results['frozen'],
                timings_checked=True)
if __name__=='__main__':
    result=audit(Path(sys.argv[1]))
    print(result)
    with Path(sys.argv[2]).open('x') as f:json.dump(result,f,indent=2)

