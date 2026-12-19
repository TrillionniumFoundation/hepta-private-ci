"""Audit all partition summaries and timing traces. Refit exact compact controls independently."""
from pathlib import Path
import os
os.sched_setaffinity(0,{0})
import hashlib,itertools,json,sys
import numpy as np
from scipy.spatial.distance import pdist,squareform,cdist
from ..audio.run import data,sha
from ..audit import read,sha as digest,setup,peak
here=Path(__file__).resolve().parent

def audit(path):
    r=read(here/'RESULT.json')
    orig=read(here/'SOURCE_MANIFEST.json')
    assert r['manifest']==digest(here/'SOURCE_MANIFEST.json')
    for p,h in orig['files'].items():assert digest(here.parent.parent/p)==h
    x,y,g=data(path,orig)
    _,params=setup()
    result=dict(script=digest(Path(__file__)),source=digest(here/'RESULT.json'),sets={})
    def gaussian(X,Q,T,labels=None):
        D=pdist(X,'sqeuclidean')
        bandwidth=2*np.median(D)
        if labels is None:
            C=X
            gram=np.exp(-squareform(D)/bandwidth)
            U=np.linalg.solve(gram+.001*len(T)*np.eye(len(T)),T)
        else:
            C=np.vstack([X[labels==j].mean(0) for j in range(10)])
            H=np.exp(-cdist(X,C,'sqeuclidean')/bandwidth)
            G=np.exp(-cdist(C,C,'sqeuclidean')/bandwidth)
            R=np.linalg.cholesky(G)
            Z=np.linalg.solve(R,H.T).T
            U=np.linalg.solve(R.T,np.linalg.solve(Z.T@Z+.001*len(T)*np.eye(10),Z.T@T))
        return (np.exp(-cdist(Q,C,'sqeuclidean')/bandwidth)@U).argmax(1)
    for rep,a in [('flat',x),('centered',x-x.mean(1,keepdims=True))]:
        expected=r['cross'][rep]['models']
        for name,row in expected.items():
            if name.endswith(('_sigmoid','_hx')):
                assert row['hash']==expected[name.split('_')[0]+'_exact']['hash']
                assert row['reference_flips']==0
            assert len(row['counts'])==70 and sum(row['counts'])==sum(row['totals'])
            assert max(row['counts'])==row['maximum'] and min(row['counts'])==row['minimum']
            assert abs(sum(row['counts'])/33600-row['accuracy'])<1e-12
        Z=a.reshape(960,96)
        names=['lda','full','fisher_hx','discriminant_hx']
        sums={k:np.zeros(8,dtype=int) for k in names}
        hashes={k:hashlib.sha256() for k in names}
        frequencies=np.zeros(8)
        for fold,idx in enumerate(itertools.combinations(range(8),4)):
            fit=np.isin(g,idx)
            frequencies+=np.bincount(g[~fit],minlength=8)
            A=(Z-Z[fit].mean(0))/Z[fit].std(0)
            Y=y[fit]
            T=np.where(Y[:,None]==np.arange(10),*params['targets'][::-1])
            X=A[fit]
            Q=A[~fit]
            C=np.vstack([X[Y==j].mean(0) for j in range(10)])
            W=np.cov(X-C[Y],rowvar=False,bias=True)
            L=np.linalg.cholesky(W+np.eye(96)*np.trace(W)/96)
            whiten=np.linalg.solve(L,(C-X.mean(0)).T)
            F=np.linalg.solve(L.T,whiten)
            R,s,V=np.linalg.svd(whiten,full_matrices=False)
            P=np.linalg.solve(L.T,R[:,:9])
            direct=cdist(np.linalg.solve(L,Q.T).T,np.linalg.solve(L,C.T).T,'sqeuclidean').argmin(1)
            pred=dict(lda=direct,full=gaussian(X,Q,T),fisher_hx=gaussian(X@F,Q@F,T,Y),
                      discriminant_hx=gaussian(X@P,Q@P,T,Y))
            for name,w in pred.items():
                success=(w==y[~fit])
                assert expected[name]['counts'][fold]==int(success.sum())
                sums[name]+=np.bincount(g[~fit][success],minlength=8)
                hashes[name].update(w.astype('u1').tobytes())
                if fold==0 and rep=='flat' and name!='discriminant_hx':
                    for trace in r['benchmark']['traces']:
                        assert trace[name]['winner_digest']==sha(w.astype('u1').tobytes())
        assert np.all(frequencies==4200)
        result['sets'][rep]={k:dict(hash_agreement=hashes[k].hexdigest()==expected[k]['hash'],
             group_counts_agree=sums[k].tolist()==expected[k]['totals']) for k in names}
    traces=r['benchmark']['traces']
    assert len(traces)==20
    for k in traces[0]:
        for stat in ('wall_ms','process_ms'):
            assert np.median([v[k][stat] for v in traces])==r['benchmark']['median'][k][stat]
    result['paired_speed']={}
    for k in ('full','lda','fisher_exact','fisher_sigmoid'):
        ratios=[v[k]['wall_ms']/v['fisher_hx']['wall_ms'] for v in traces]
        result['paired_speed'][k]=dict(median=float(np.median(ratios)),min=min(ratios),max=max(ratios),
              p25=float(np.quantile(ratios,.25)),p75=float(np.quantile(ratios,.75)))
    return result
if __name__=='__main__':
    out=audit(Path(sys.argv[1]))
    print(out)
    with Path(sys.argv[2]).open('x') as f:json.dump(out,f,indent=2)

