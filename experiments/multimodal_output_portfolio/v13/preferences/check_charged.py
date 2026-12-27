"""Enumerate feasible extreme policies independently of the scalar dual grid."""
from itertools import combinations, product
import json
import numpy as np
from check import reference
from mixture import optimize


def check(seed=47501462):
    rng = np.random.default_rng(seed)
    gaps = []
    for _ in range(60):
        epsilon = .008
        gamma = rng.choice([2.,20.,200.])
        d = rng.dirichlet(np.ones(3),3)-rng.dirichlet(np.ones(3))
        g = rng.random((3,3))
        z = rng.uniform(-.002,.004,3)
        weights, value, upper = optimize(d,g,z,epsilon,gamma)
        # With three candidates and one implicit baseline, each nonzero
        # vertex is the intersection of sum(w)=1 and two binding planes.
        signed = np.array(list(product((-epsilon,epsilon),repeat=3)))
        targets = (g.T[:,None]+signed[None]).reshape(-1,3)
        matrix = np.vstack([np.eye(3),targets@d.T-1.e-8])
        assert min(matrix@weights) >= -1.e-10
        best = 0.
        for i,j in combinations(range(len(matrix)),2):
            # Cross product gives the intersection direction through the origin.
            w = np.cross(matrix[i],matrix[j])
            if abs(w.sum())<1.e-12:
                continue
            w /= w.sum()
            if min(matrix@w)<-1.e-10:
                continue
            w = np.maximum(w,0.)
            best = max(best,reference(z,w/w.sum(),gamma))
        assert value-1.e-9 <= best <= upper+1.e-9
        gaps.append((best-value,upper-best,best))
    return dict(seed=seed,trials=len(gaps),positive=sum(int(r[2]>1.e-10) for r in gaps),
                max_loss=max(r[0] for r in gaps), max_upper_excess=max(r[1] for r in gaps))


if __name__=="__main__":
    print(json.dumps(check(),indent=2,allow_nan=False))
