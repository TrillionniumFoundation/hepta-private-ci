"""Post-hoc score enclosures with per-coordinate errors and query-direction residuals."""
from dataclasses import dataclass

import numpy as np
from scipy.linalg import cho_solve

from .. import bound as b, low


def inflate(value):
    return value*b.PAD+b.TINY


def norms(vectors):
    return inflate(np.sqrt(np.sum(vectors*vectors, axis=0)))


@dataclass(frozen=True)
class Budget:
    gram: float
    rhs: float
    multiplier: float

    @classmethod
    def initial(cls, gram, rhs):
        g = b.gamma(2*(b.MAX_ROWS+b.MAX_DELETIONS)+8, 53)
        h = b.gamma(2*len(gram)+4, 53)
        if (gram.dtype != np.float64 or rhs.dtype != np.float64
                or not np.isfinite(gram).all() or not np.isfinite(rhs).all()
                or np.any(gram < 0.) or np.any(rhs < 0.)):
            raise ValueError("expected valid nonnegative initial moments")
        return cls(float(inflate(np.linalg.norm(gram)/(1.-g))),
                   float(inflate(b.max_column_norm(rhs)/(1.-g))),
                   float(inflate(2.*g+(1.+2.*g)*h)))

    def error(self, column_norms, target):
        return inflate(self.multiplier*(self.gram*column_norms+target))


@dataclass(frozen=True)
class Local:
    audit: b.Audit
    model: float
    residual: float
    uncertainty: float
    budget: Budget


def refine(state, gram, rhs, budget=None):
    """One low-precision solve and a fresh double residual. No feedback to the endpoint."""
    simple = b.audit(gram, rhs, state.w)
    improved = low.refine(state, simple.residual)
    checked = b.audit(gram, rhs, improved)
    if budget is None:
        return checked
    model = b.max_column_norm(checked.weights)
    residual = b.max_column_norm(checked.residual)
    uncertainty = budget.error(model, budget.rhs)
    local = b.Audit(checked.weights, checked.residual, float(inflate(residual+uncertainty)))
    return Local(local, model, residual, uncertainty, budget)


def fast_radius(z, meta, anchor, deployed):
    """O(nnz) per query after constructing the version's two vectors."""
    low.float32(deployed)
    columns = np.column_stack((np.max(np.abs(anchor.weights-deployed), axis=1),
                               np.max(np.abs(deployed), axis=1)))
    local = z @ columns
    dots = local[:, 0]+b.gamma(2*meta.nnz+4, 24)*local[:, 1]
    return inflate(b.MAX_NORM*anchor.radius+dots)


@dataclass(frozen=True)
class Direction:
    estimate: np.ndarray
    residual: np.ndarray

    def subset(self, mask):
        return Direction(self.estimate[:, mask], self.residual[:, mask])


def correct(gram, factor32, local, x, prior=None):
    """Approximate A^-1 x and use its verified residual for the remaining score error.

    x has a column per query. A poor low-precision solve can affect coverage but its
    accuracy is not assumed by the a posteriori bound.
    """
    low.float32(factor32)
    if x.dtype != np.float64 or gram.dtype != np.float64:
        raise ValueError("expected trusted binary64 features and moments")
    source = x if prior is None else prior.residual
    delta = cho_solve((factor32, False), source.astype(np.float32))
    low.float32(delta)
    v = delta.astype(np.float64)
    if prior is not None:
        v += prior.estimate
    rho = x-gram @ v
    scores = x.T @ local.audit.weights+v.T @ local.audit.residual
    v_norm = norms(v)
    eta = inflate(norms(rho)+local.budget.error(v_norm, b.MAX_NORM))
    dot = b.gamma(4*len(gram)+8, 53)*(b.MAX_NORM*local.model+v_norm*local.residual)
    radius = inflate(v_norm*local.uncertainty+eta*local.audit.radius+dot)
    if not np.isfinite(scores).all() or not np.isfinite(radius).all():
        raise ArithmeticError("invalid query correction")
    return scores, radius, Direction(v, rho)
