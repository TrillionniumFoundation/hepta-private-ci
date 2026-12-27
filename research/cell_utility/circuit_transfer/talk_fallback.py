"""Resolve only contenders not excluded by integer score differences."""
from fractions import Fraction
import numpy as np

from talk_data import need
from talk_native import separation


def decide(z,w,q,table,bits,values):
    need(0<bits<=24 and table.shape[0]==w.shape[1] and w.shape==q.shape)
    need(np.all((table==0)|(table==1)) and table.dtype==np.int64)
    need(np.isfinite(w).all() and np.max(abs(w))<=2)
    need(np.array_equal(q,np.rint(w*(1<<bits))))
    need(z.shape[1]==w.shape[0] and np.array_equal(z.data,z.data.astype(np.int64)))
    need(values.shape==(z.shape[0],w.shape[1]) and values.dtype==np.int64)
    l1 = abs(z).sum(axis=1).A1.astype(np.int64)
    need(np.all(l1<=8192) and w.shape[1]<=157 and np.max(abs(values))<=2**40)
    scores = values@table
    leader = scores.argmax(axis=1)
    rows = np.arange(len(leader))
    compare = 2*(scores[rows,leader,None]-scores)
    alive = compare<=l1[:,None]*separation(table)[leader]
    resolved = leader.copy()
    totals = dict(fallback=0,contenders=0,terms=0,ties=0,changed=0)
    for i in np.flatnonzero(alive.sum(axis=1)>1):
        candidates = np.flatnonzero(alive[i])
        totals["fallback"] += 1
        totals["contenders"] += len(candidates)
        # Exact differences to the provisional winner. Common columns cancel.
        def delta(j):
            row = slice(z.indptr[i],z.indptr[i+1])
            out = Fraction(0)
            d = table[:,j]-table[:,leader[i]]
            for k in np.flatnonzero(d):
                for u,c in zip(z.indices[row],z.data[row]):
                    totals["terms"] += 1
                    out += int(c)*int(d[k])*Fraction.from_float(float(w[u,k]))
            return out
        exact = [delta(j) for j in candidates]
        best = max(exact)
        totals["ties"] += int(exact.count(best)>1)
        resolved[i] = candidates[exact.index(best)]
    totals["changed"] = int((resolved!=leader).sum())
    return resolved,totals
