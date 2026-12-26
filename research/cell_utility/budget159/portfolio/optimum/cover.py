"""Post hoc separable upper bounds. Witness checked over exact rationals without an optimizer."""
from fractions import Fraction as F
from itertools import chain
import numpy as np
from ..select import value
from ...reproduce import require


def certificate(rows,ids,t):
    require(len(rows)==len(t) and min(t)>=0,"row thresholds")
    n = len(rows[0])
    require(0<len(ids)<=n and len(set(ids))==len(ids) and min(ids)>=0 and max(ids)<n,"support")
    weights = [sum(max(F(),row[j]-u) for row,u in zip(rows,t,strict=True)) for j in range(n)]
    top = sorted(weights,reverse=True)[:len(ids)]
    actual = value(rows,ids)
    bound = sum(t)+sum(top)
    require(actual<=bound,"invalid certificate")
    return bound-actual


def fit(rows,ids):
    from scipy.optimize import linprog
    from scipy.sparse import coo_matrix
    # sum(t) + k*l + sum(u_j) with u_j >= sum_i positive(x_ij-t_i)-l.
    m,n,k = len(rows),len(rows[0]),len(ids)
    edges = [(i,j) for i,row in enumerate(rows) for j,x in enumerate(row) if x>0]
    offset = m+n+1
    price = np.zeros(offset+len(edges))
    price[:offset] = 1.
    price[m] = k
    a,b,c = [],[],[]
    rhs = np.zeros(n+len(edges))
    def put(i,j,v):
        a.append(i)
        b.append(j)
        c.append(v)
    for j in range(n):
        put(j,m,-1.)
        put(j,m+j+1,-1.)
    for h,(i,j) in enumerate(edges):
        put(j,offset+h,1.)
        put(n+h,i,-1.)
        put(n+h,offset+h,-1.)
        rhs[n+h] = -float(rows[i][j])
    matrix = coo_matrix((c,(a,b)),shape=(len(rhs),len(price))).tocsr()
    ans = linprog(price,A_ub=matrix,b_ub=rhs,method="highs")
    require(ans.success,"construction")
    # Use only rational thresholds. Snapping to exact entries is optional for validity.
    return [min(chain((F(),),row),key=lambda q:abs(float(q)-s))
            if min(abs(float(q)-s) for q in chain((F(),),row))<=1.e-8 else F(float(s))
            for row,s in zip(rows,ans.x[:m],strict=True)]
