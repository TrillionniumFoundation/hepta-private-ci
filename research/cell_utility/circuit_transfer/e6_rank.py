"""Exact rank lower and structural upper bounds for saved E6 linear comparisons."""
from fractions import Fraction as F
from math import isqrt
import json
from pathlib import Path
import sys

import numpy as np

from e6_matrix import features, problem, weights, TARGETS, MATRIX
from registered_replay import verify

PRIME = 1000003


def modular(x):
    p = PRIME
    verify(all(p%i!=0 for i in range(2,isqrt(p)+1)),"prime")
    inv = {}
    def word(a):
        if not a:
            return 0
        n,d = float(a).as_integer_ratio()
        if d not in inv:
            inv[d] = pow(d,-1,p)
        return (n*inv[d])%p
    return np.fromiter((word(v) for v in x.flat),dtype=np.int64,count=x.size).reshape(x.shape)


def pivots(a):
    """A pivot product nonzero modulo an odd prime witnesses an exact minor."""
    p = PRIME
    work = modular(a)
    m,n = work.shape
    order = list(range(m))
    k = 0
    cols = []
    product = 1
    for j in range(n):
        candidates = np.flatnonzero(work[k:,j])
        if not len(candidates):
            continue
        i = k+int(candidates[0])
        if i!=k:
            order[k],order[i] = order[i],order[k]
            work[[i,k]] = work[[k,i]]
        v = int(work[k,j])
        product = product*v%p
        cols.append(j)
        lead = work[k,j:]*pow(v,-1,p)%p
        rest = work[k+1:,j:]
        rest[:] = (rest-rest[:,0:1]*lead)%p
        k += 1
        if k==m:
            break
    verify(product!=0 and not np.any(work[k:]),"echelon")
    return order[:k],cols,product


def structure(A):
    hidden,tags = features(A)
    nonzero = np.any(tags!=0,axis=1)
    tags = tags[nonzero]
    blocks = [len(np.unique(hidden[tags[:,k]!=0],axis=0)) for k in range(3)]
    upper = sum(min(49,x) for x in blocks)
    return dict(block_unique=blocks,distinct_features=len(np.unique(hidden,axis=0)),
                rank_cap=min(A.shape[0],upper))


def certify(X,cap):
    idx,cols,prod = pivots(X)
    lower = len(cols)
    verify(lower<=cap,"structural bound")
    s = np.linalg.svd(X,compute_uv=False)
    rank = int((s>max(X.shape)*s[0]*np.finfo(float).eps).sum())
    # Publish positions and the ordered minor residue only. No weights or features.
    return dict(lower=lower,upper=cap,rows=idx,columns=cols,ordered_minor_mod_p=prod,
                svd_rank=rank,largest_sv=float(s[0]),last_detectable_sv=float(s[rank-1]),
                singular_ratio=float(s[0]/s[rank-1]))


def exact_shifts(A,b,old,new):
    delta = [F(float(y))-F(float(x)) for x,y in zip(old,new)]
    den = max(v.denominator for v in delta)
    coeff = [int(v*den) for v in delta]
    values = []
    for row in A:
        nn = [(coeff[j],*float(row[j]).as_integer_ratio()) for j in np.flatnonzero(row)]
        scale = max((d for _,_,d in nn),default=1)
        values.append(F(sum(c*u*(scale//d) for c,u,d in nn),scale*den))
    slack = [v-F(float(c)) for v,c in zip(values,b)]
    summary = dict(nonzero=sum(bool(x) for x in values),
                   maximum_absolute_change=float(max(map(abs,values),default=F(0))),
                   violated=sum(v<0 for v in slack),
                   tight=sum(v==0 for v in slack))
    if slack:
        summary.update(minimum_slack=float(min(slack)))
    return summary


def audit(source,archive):
    pairs = problem(archive)
    before,after = weights(source,archive)
    diff = [F(float(v))-F(float(u)) for u,v in zip(before,after)]
    verify(sum(bool(x) for x in diff)==147,"actual direct edit")
    report = dict(prime=PRIME,matrix=MATRIX,equality={},anchor_tests={},
                  saved_delta_radius_squared=str(sum(x*x for x in diff)),
                  saved_direct_wait={k:exact_shifts(a,b,before,after) for k,(a,b) in pairs.items()})
    for kind in ("safety","old_occupancy"):
        A,b = pairs[kind]
        H,signs = features(A)
        details = structure(A)
        details["features"] = certify(H,49)
        details["comparisons"] = certify(A,details["rank_cap"])
        tests = {}
        for k in TARGETS:
            a,b = pairs[k]
            tests[k] = []
            for row,rhs in zip(a,b):
                if rhs<=0:
                    continue
                extended = np.vstack((A,row))
                lower = len(pivots(extended)[1]) if details["comparisons"]["lower"]<147 else 147
                upper = structure(extended)["rank_cap"]
                tests[k].append(dict(positive_rhs=float(rhs),appended_lower=lower,appended_upper=upper,
                    implied_zero=upper==details["comparisons"]["lower"],
                    independent=lower>details["comparisons"]["upper"]))
        report["equality"][kind] = details
        report["anchor_tests"][kind] = tests
    return report


if __name__=="__main__":
    print(json.dumps(audit(*map(Path,sys.argv[1:])),sort_keys=True))
