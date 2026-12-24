"""Map centered one-hot ridge scores to equal-penalty LDA using only class counts and means.

Matrix convention: scores are row vectors. The edit routine accepts just a lower
triangle with k*(k+1)/2 numbers. No encoder, examples, feature covariance or gradient
enters that routine. The collection phase requires *training* scores and labels.
"""

from math import isqrt
from typing import NamedTuple
import torch


class Edit(NamedTuple):
    transform: torch.Tensor
    offset: torch.Tensor
    probabilities: torch.Tensor
    ridge_gap: torch.Tensor
    lda_gap: torch.Tensor

    def apply(self, scores):
        return scores.double() @ self.transform + self.offset

    def fold(self, weight, bias):
        if weight.ndim != 2 or bias.shape != (weight.size(0),):
            raise ValueError("an affine readout is required")
        return self.transform.T @ weight.double(), self.apply(bias)

    def mix(self, fraction):
        if not 0 <= fraction <= 1:
            raise ValueError("fraction outside [0, 1]")
        if min(self.ridge_gap.item(), self.lda_gap.item()) <= 0:
            raise ValueError("non-positive scaled margin")
        a = (1.0 - fraction) / self.ridge_gap
        b = fraction / self.lda_gap
        G = self.transform
        return self._replace(
            transform=b * G + a * torch.eye(len(G), device=G.device, dtype=G.dtype),
            offset=b * self.offset,
        )


@torch.no_grad()
def collect(scores, labels):
    if scores.ndim != 2 or labels.shape != (len(scores),) or len(scores) == 0:
        raise ValueError("expected a nonempty training matrix")
    n, k = scores.shape
    if k < 2 or labels.dtype != torch.long or labels.min() < 0 or labels.max() >= k:
        raise ValueError("class index outside range")
    if not scores.is_floating_point() or not scores.isfinite().all():
        raise ValueError("invalid scores")
    P = torch.zeros(k, k, dtype=torch.float64, device=scores.device)
    P.index_add_(0, labels, scores.double())
    p = torch.bincount(labels, minlength=k).double() / n
    if (p == 0).any():
        raise ValueError("one or more classes absent")
    middle = P / n - p.outer(p)
    if (
        max((middle - middle.T).abs().max(), middle.sum(0).abs().max(), middle.sum(1).abs().max())
        > 2e-5
    ):
        raise ValueError("training moments inconsistent with one-hot ridge fit")
    # Enforce the row-sum identity before storing the symmetric triangle.
    M = (middle + middle.T) / 2
    M.diagonal().sub_(M.sum(1))
    R = p.diag() - M
    i, j = torch.tril_indices(k, k, device=R.device)
    return R[i, j]


@torch.no_grad()
def edit(packet):
    size = packet.numel()
    k = (isqrt(1 + 8 * size) - 1) // 2
    if (
        packet.ndim != 1
        or k < 2
        or k * (k + 1) // 2 != size
        or not packet.is_floating_point()
        or not torch.isfinite(packet).all()
    ):
        raise ValueError("invalid symmetric packet")
    K = packet.new_zeros((k, k), dtype=torch.float64)
    i, j = torch.tril_indices(k, k, device=K.device)
    K[i, j] = packet.double()
    K[j, i] = packet.double()
    p = K.sum(1)
    if p.min() <= 0 or abs(p.sum().item() - 1) > 1e-5:
        raise ValueError("invalid reconstructed prior")
    L, info = torch.linalg.cholesky_ex(K)
    if info.item():
        raise ValueError("nonpositive residual moment")
    A = torch.cholesky_inverse(L)
    if not torch.isfinite(A).all():
        raise ValueError("unstable inverse")
    shift = p.log() - 0.5 * (A.diagonal() - 1 / p)
    b = shift - p @ A
    # Expected training difference between score for the true class and
    # mean score across all classes. Recovered without re-reading the rows.
    ridge_gap = p.square().sum() + 1 - K.trace() - 1 / k
    lda_gap = p @ shift + p @ A.diagonal() - k - shift.mean()
    return Edit(A, b, p, ridge_gap, lda_gap)
