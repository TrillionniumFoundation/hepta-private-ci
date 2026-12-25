"""Fixed input maps independent of future arrivals and labels."""
from dataclasses import dataclass

import numpy as np
from scipy.linalg import solve_triangular
from scipy.spatial.distance import cdist

import hybrid as h

ARMS = ("unit", "rff96", "rff384", "nys96", "nys384", "unit_rff", "unit_nys")
FACTORS = (1/16, 1/4, 1.)
RIDGES = (.01, .1, 1., 10.)
WEIGHTS = ("row", "task")
JITTER = 1e-6
D = 96


def width(name):
    if name not in ARMS:
        raise ValueError("unknown feature family")
    return D if name == "unit" or name.endswith("96") else 384


def basis(name):
    return width(name) - D*name.startswith("unit")


def task_weight(rule, count):
    if count <= 0 or rule not in WEIGHTS:
        raise ValueError("invalid task weight")
    return 1. if rule == "row" else 336.9/count


def unit(x):
    if x.ndim != 2 or x.shape[1] != D or not np.isfinite(x).all():
        raise ValueError("wrong input")
    lengths = np.linalg.norm(x, axis=1, keepdims=True)
    return x/np.where(lengths > 0, lengths, 1.)


def median_sq(u):
    i, j = np.random.default_rng(19100).integers(len(u), size=(2, 10000))
    result = float(np.median(np.square(u[i]-u[j]).sum(axis=1)))
    if not np.isfinite(result) or result <= 0:
        raise ValueError("degenerate bandwidth")
    return result


def dictionary(u, leaves):
    if leaves <= 0 or len(u) < 8*leaves:
        raise ValueError("insufficient group size")
    if leaves == 1:
        return unit(u.mean(axis=0, keepdims=True))
    k = 3 if leaves % 3 == 0 else 2
    if leaves % k:
        raise ValueError("unsupported arity")
    column = np.argmax(np.var(u, axis=0))
    order = np.argsort(u[:, column], kind="stable")
    return np.vstack([dictionary(u[i], leaves//k) for i in np.array_split(order, k)])


def gaussian(u, v, sigma2):
    return np.exp(cdist(u, v, metric="sqeuclidean")/(-2*sigma2))


@dataclass
class Features:
    name: str
    seed: int
    sigma2: float
    centers: np.ndarray | None = None

    def __post_init__(self):
        m = basis(self.name)
        if not np.isfinite(self.sigma2) or self.sigma2 <= 0:
            raise ValueError("bad scale")
        self.freq = self.factor = None
        if "nys" in self.name:
            if (self.centers is None or self.centers.shape != (m, D)
                    or not np.isfinite(self.centers).all()):
                raise ValueError("wrong prototype count")
            g = gaussian(self.centers, self.centers, self.sigma2)
            self.factor = np.linalg.cholesky(g+JITTER*np.eye(m))
        elif self.centers is not None:
            raise ValueError("unexpected prototypes")
        elif "rff" in self.name:
            rng = np.random.default_rng(self.seed)
            self.freq = rng.standard_normal((D, m//2))/np.sqrt(self.sigma2)

    def transform(self, x):
        if x.ndim != 2 or x.shape[1] != D+1 or not (x[:, -1] == 1.).all():
            raise ValueError("input must carry exactly one intercept at last position")
        u = unit(x[:, :-1])
        if self.name == "unit":
            return h.augment(u)
        if self.freq is not None:
            a = u @ self.freq
            z = np.column_stack((np.cos(a), np.sin(a)))/np.sqrt(a.shape[1])
        else:
            a = gaussian(u, self.centers, self.sigma2)
            z = solve_triangular(self.factor, a.T, lower=True).T
        if self.name.startswith("unit_"):
            z = np.column_stack((u, z))/np.sqrt(2.)
        return h.augment(z)

    def storage(self):
        arrays = (self.freq, self.centers, self.factor)
        return sum(a.nbytes for a in arrays if a is not None)
