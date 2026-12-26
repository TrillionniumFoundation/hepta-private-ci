"""One directed four-score message per enabled pair, one scalar readout per endpoint."""
import numpy as np

from ...model import check
from ..contrasts import PAIRS


def orient(mask):
    # Add an auxiliary endpoint to make all degrees even. Direct closed
    # trails in each component. Deleting the auxiliary edges unbalances
    # each odd-degree endpoint by one, optimal by pigeonhole.
    edges = {PAIRS[i] for i in np.flatnonzero(mask)}
    adj = [set() for _ in range(9)]
    for i,j in edges:
        adj[i].add(j)
        adj[j].add(i)
    for i in range(8):
        if len(adj[i])%2:
            adj[i].add(8)
            adj[8].add(i)
    runs = []
    for start in range(9):
        while adj[start]:
            i = start
            while adj[i]:
                j = min(adj[i])
                adj[i].remove(j)
                adj[j].remove(i)
                if max(i,j)<8:
                    runs.append((i,j))
                i = j
            check(i==start,"unfinished trail")
    check({tuple(sorted(x)) for x in runs}==edges and len(runs)==len(edges),"orientation")
    count = np.zeros((2,8),dtype=int)
    for i,j in runs:
        count[0,i] += 1
        count[1,j] += 1
    check(np.max(np.abs(count[0]-count[1]))<=1,"unbalanced direction")
    return runs,dict(maximum=int(count.max()),sends=count[0].tolist(),receives=count[1].tolist())


def predict(x,local,weights,runs):
    partial = np.einsum("nci,ci->in",x.reshape(-1,40,8),weights[1:321].reshape(40,8))
    gamma = weights[321:].reshape(-1,4,4)
    payload = 0
    for i,j in runs:
        a = gamma[PAIRS.index(tuple(sorted((i,j))))]
        msg = local[i].astype("<f4").tobytes()
        received = np.frombuffer(msg,"<f4").reshape(-1,4).astype(float)
        payload += len(msg)
        partial[j] += np.einsum("ni,ni->n",received @ (a if i<j else a.T),local[j])
    check(payload==len(runs)*len(x)*16,"wire")
    out = partial.astype("<f8").tobytes()
    return np.clip(np.frombuffer(out,"<f8").reshape(8,-1).sum(axis=0)+weights[0],0.,1.)
