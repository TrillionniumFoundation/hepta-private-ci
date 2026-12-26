"""Independent enumeration of all vertices on binary marginal triples, including zero atoms."""
from itertools import combinations, product
import numpy as np
from audience_transport import Coupling, matrix, repair
from av_opt import ETA
from resource_opt import require


def vertices(v):
    m = matrix((2, 2, 2))
    rhs = (v/v.sum(1, keepdims=True)).ravel()
    points = []
    for cols in combinations(range(8), 4):
        a = m[:, cols]
        x, _, rank, _ = np.linalg.lstsq(a, rhs, rcond=None)
        if rank == 4 and x.min() >= -1.e-12 and abs(a @ x-rhs).max() < 1.e-12:
            p = np.zeros(8)
            p[list(cols)] = x
            points.append(p)
    return np.unique(np.round(points, 13), axis=0)


def verify():
    rng = np.random.default_rng(530951)
    count, worst = 0, 0.
    for seed in range(6):
        v = rng.integers(1, 10, (2, 3, 2))
        if seed == 0:
            v[:] = 1
        if seed == 1:
            v[0, 0, 0] = 0
        w = np.array([.3, .7])
        problem = Coupling(v, w, block=1 if seed%2 else 2)
        known = list(product(*map(vertices, v)))
        for i in range(5):
            a, b = np.exp(rng.normal(size=(2, 2, 8))*.5)
            if not i:
                b = a*1.2
            def total(p, x):
                return sum(m*(r @ s) for m, r, s in zip(w, p, x))
            values = [np.log(total(p, b)/total(p, a))/ETA for p in known]
            record = problem.contrast(problem.select(a), problem.select(b))
            worst = max(worst, abs(min(values)-record["lower"]), abs(max(values)-record["upper"]))
            count += len(values)
        for law in problem.laws:
            p = repair(rng.normal(.1, .03, int(np.prod(list(map(len, law))))), law)
            m = matrix(tuple(map(len, law)))
            require(abs(m @ p-np.concatenate(law)).max() < 1.e-12 and p.min() >= 0., "repair")
    require(worst < 1.e-10 and count > 100, "complete enumeration")
    print(count, worst)


if __name__ == "__main__":
    verify()
