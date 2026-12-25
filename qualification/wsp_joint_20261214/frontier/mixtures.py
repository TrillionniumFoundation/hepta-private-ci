"""Global randomized control over an enumerated set of whole-path decisions.
LP proposes a pair of distributions, rational arithmetic checks the saddle gap.
There is no reliance on the numeric optimizer for validity of the reported bounds.
"""
from fractions import Fraction as F
import numpy as np
from scipy.optimize import linprog


def integer_probabilities(x, denom=10**9):
    x = np.clip(x,0.,1.)
    n = np.rint(denom*x/x.sum()).astype('int64')
    n[n.argmax()] += denom-int(n.sum())
    assert n.min()>=0 and n.sum()==denom
    return [F(int(i),denom) for i in n]


def saddle(A):
    if A.ndim != 2 or not np.isfinite(A).all() or not A.size:
        raise ValueError('need complete nonempty paths')
    n,k = A.shape
    # Rows are control policies, columns are stress objectives.
    z = linprog([0.]*n+[-1.],A_ub=np.c_[-A.T,np.ones(k)],b_ub=np.zeros(k),
        A_eq=np.array([[1.]*n+[0.]]),b_eq=[1.],bounds=[(0,1)]*n+[(None,None)])
    if not z.success:
        raise RuntimeError(z.message)
    p = integer_probabilities(z.x[:-1])
    q = integer_probabilities(-z.ineqlin.marginals)
    active = [(i,w) for i,w in enumerate(p) if w]
    adverse = [(j,w) for j,w in enumerate(q) if w]
    lo = min(sum(w*F(float(A[i,j])) for i,w in active) for j in range(k))
    hi = max(sum(w*F(float(A[i,j])) for j,w in adverse) for i in range(n))
    assert lo<=hi and hi-lo < F(1,10**5)
    return dict(verified_lower=str(lo),verified_upper=str(hi),lower=float(lo),upper=float(hi),
                strictly_positive=lo>0,strictly_excluded=hi<=0,
                support=[[i,str(w)] for i,w in active],stress=[[i,str(w)] for i,w in adverse])


def mixtures(z, labels):
    # For complete plans, all three time lags have usable outcomes.
    # Columns are ordered by scenario, within it cash then utility.
    assert not z[:,:,:,3].any()
    full = z[:,:,:,:2].sum(axis=2).reshape(len(z),-1)
    each = z[:,:,:,:2].reshape(len(z),-1)
    result = {}
    for kind,m in [('whole_window',full),('daywise',each)]:
        d = saddle(m)
        d['support'] = [dict(left=labels[i][0],right=labels[i][1],
                mix=str(labels[i][2]),probability=x) for i,x in d['support']]
        result[kind] = d
    return result
