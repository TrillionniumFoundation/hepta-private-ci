"""Optional witness discovery only. Exact checks in proof.py do not import SciPy."""
import os
for key in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS'):
    os.environ[key]='1'
import numpy as np
from scipy.optimize import milp, LinearConstraint, Bounds
from scipy.sparse import csr_matrix


def solve(edges, loops):
    use = sorted(set(edges)-loops)
    idx = {x:i for i,x in enumerate(use)}
    neighbors = [{idx[y] for y in edges[x] if y in idx} for x in use]
    pairs = {(i,j) for i,hs in enumerate(neighbors) for j in hs if i<j and i in neighbors[j]}
    triples = {(i,j,k) for i,hs in enumerate(neighbors) for j in hs if i<j and i not in neighbors[j]
               for k in neighbors[j] if i<k and i in neighbors[k] and j not in neighbors[k] and k not in hs}
    cycles = sorted(pairs) + sorted(triples)
    if not cycles:
        return [], []
    a,b = zip(*[(i,j) for i,cycle in enumerate(cycles) for j in cycle])
    matrix = csr_matrix((np.ones(len(a)),(a,b)),shape=(len(cycles),len(use)))

    def choose(objective, constraint):
        result = milp(c=objective, integrality=1, bounds=Bounds(0,1), constraints=constraint,
                      options={'mip_rel_gap':0.0,'time_limit':5.})
        assert result.success
        return np.flatnonzero(result.x>.5)

    cut = choose(np.ones(len(use)), LinearConstraint(matrix,1,np.inf))
    packing = choose(-np.ones(len(cycles)), LinearConstraint(matrix.T,-np.inf,1))
    assert len(cut) == len(packing)
    return [use[k] for k in cut], [[use[k] for k in cycles[j]] for j in packing]
