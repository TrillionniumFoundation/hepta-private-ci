"""Gram completion by interrogated wall pairs; the diagonal remains observed."""
import numpy as np
def complete(K,A):
    A=np.asarray(A,dtype=int)
    W=K[np.ix_(A,A)]
    lam,U=np.linalg.eigh(W)
    if lam[0]<1e-8:raise ValueError('ill_conditioned_anchor_block')
    C=K[:,A]
    loading=(C@U)/np.sqrt(lam)
    G=loading@loading.T
    resid=np.diag(K)-np.diag(G)
    sd=np.linalg.norm(loading,axis=1)
    normalized=None if min(sd)==0 else ((loading/sd[:,None])*np.sqrt(np.diag(K))[:,None])
    return dict(gram=G,residual=resid,lower_eigen=lam[0],condition=lam[-1]/lam[0],
        normgram=normalized@normalized.T if normalized is not None else None)

def missing(n,A):
    s=np.array(sorted(set(range(n))-set(A)),dtype=int)
    i,j=np.triu_indices(len(s),1)
    return s[i],s[j]

def adjacent(n,A):
    return [(i,j) for i in range(n) for j in range(i+1,n) if i in A or j in A]

def masked(K,A):
    M=np.full_like(K,np.nan)
    np.fill_diagonal(M,np.diag(K))
    for i,j in adjacent(len(K),A):
        M[i,j]=M[j,i]=K[i,j]
    return M

def residual_bound(K,A):
    out=complete(masked(K,A),A)
    i,j=missing(len(K),A)
    rem=np.maximum(0,out['residual'])
    widths=np.sqrt(rem[i]*rem[j]);actual=(K-out['gram'])[i,j]
    assert np.all(abs(actual)<=widths+1e-10)
    return out,actual,widths
