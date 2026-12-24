"""Pack one class at a time and evaluate four shared-covariance mixtures in a common basis."""

from typing import NamedTuple
import torch

MIX = (0.5, 0.0, 0.9, 1.0)


class ClassRecord(NamedTuple):
    n: int
    values: torch.Tensor

    def bytes(self):
        return 4 + self.values.numel() * 2


@torch.no_grad()
def pack_class(X):
    if X.ndim != 2 or not X.numel() or len(X) >= 2**32 or not X.isfinite().all():
        raise ValueError("nonempty finite feature matrix required")
    x = X.double()
    m = x.mean(0)
    z = x - m
    C = z.T @ z / len(z)
    floor = 0.15 * C.diagonal().mean() + 1e-6
    C.mul_(0.85).diagonal().add_(floor)
    L = torch.linalg.cholesky(C)
    i, j = torch.tril_indices(len(m), len(m), device=x.device)
    block = torch.cat([m, L[i, j]]).half()
    if not block.isfinite().all() or not (L.diagonal().half() > 0).all():
        raise ArithmeticError("class cannot be represented")
    return ClassRecord(len(x), block)


def unpack_class(record, p):
    a = record.values
    if (
        not 0 < record.n < 2**32
        or a.shape != (p + p * (p + 1) // 2,)
        or a.dtype != torch.half
        or not a.isfinite().all()
    ):
        raise ValueError("invalid class record")
    i, j = torch.tril_indices(p, p, device=a.device)
    L = a.new_zeros(p, p, dtype=torch.double)
    L[i, j] = a[p:].double()
    if L.diagonal().min() <= 0:
        raise ValueError("invalid class factor")
    return a[:p].double(), L @ L.T


@torch.no_grad()
def factor(records, p):
    mus, covs = zip(*(unpack_class(r, p) for r in records))
    prior = covs[0].new_tensor([r.n for r in records])
    prior = prior / prior.sum()
    pool = sum(c * w for c, w in zip(covs, prior, strict=True))
    L = torch.linalg.cholesky(pool)
    inv = torch.linalg.solve_triangular(
        L, torch.eye(p, dtype=L.dtype, device=L.device), upper=False
    )
    mix = L.new_tensor(MIX)[:, None]
    result = []
    for m, c, w in zip(mus, covs, prior, strict=True):
        S = inv @ c @ inv.T
        eigen, Q = torch.linalg.eigh((S + S.T) * 0.5)
        diag = eigen[None, :] * (1 - mix) + mix
        if diag.min() <= 0:
            raise ArithmeticError("nonpositive mixture")
        offset = w.log() - 0.5 * diag.log().sum(-1)
        result.append((m, inv.T @ Q, -0.5 / diag, offset))
    return result


def scoring(factors, x):
    # Differences against absolute log likelihood omit the same constant for every class.
    return torch.stack([((x - m).matmul(U)).square() @ A.T + b for m, U, A, b in factors], -1)


def lower_cost_linear(records, p):
    """The full-pooling endpoint has a single affine classifier."""
    mu, C = zip(*(unpack_class(r, p) for r in records))
    prob = C[0].new_tensor([r.n for r in records])
    prob = prob / prob.sum()
    A = sum(w * g for w, g in zip(prob, C, strict=True))
    m = torch.stack(mu)
    coef = torch.cholesky_solve(m.T, torch.linalg.cholesky(A))
    return coef, prob.log() - 0.5 * (coef.T * m).sum(-1)
