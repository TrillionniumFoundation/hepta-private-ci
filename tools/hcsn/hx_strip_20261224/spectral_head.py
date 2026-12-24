"""Represent covariance departures from a shared affine score in a small square layer."""

from typing import NamedTuple
import torch
from quadratic_readout import MIX


class SpectralHead(NamedTuple):
    linear: torch.Tensor
    bias: torch.Tensor
    projection: torch.Tensor
    shift: torch.Tensor
    sign: torch.Tensor

    def bytes(self):
        return sum(x.numel() * x.element_size() for x in self)

    def scores(self, X):
        base = X @ self.linear + self.bias
        if self.sign.numel() == 0:
            return base
        h = X @ self.projection + self.shift
        return base + (h.square().reshape(len(X), *self.sign.shape) * self.sign).sum(-1)


@torch.no_grad()
def compress(factors, affine, beta, rank, dtype=torch.float32):
    """Assumes affine and factors from identical class records. Order by discarded KL."""
    i = MIX.index(beta)
    W, b = affine
    p, n = W.shape
    if len(factors) != n or b.shape != (n,) or not 0 <= rank <= p:
        raise ValueError("incompatible layout or rank")
    blocks = []
    shifts = []
    signs = []
    omitted = []
    offsets = []
    for m, U, A, _ in factors:
        if U.shape != (p, p) or A.shape != (len(MIX), p) or m.shape != (p,):
            raise ValueError("invalid class shape")
        d = -0.5 / A[i]
        if not torch.isfinite(d).all() or d.min() <= 0:
            raise ValueError("nonpositive relative variance")
        kl = 0.5 * ((d - 1) - d.log())
        order = kl.argsort(descending=True, stable=True)
        keep = order[:rank]
        omitted.append(kl[order[rank:]].sum())
        scale = 0.5 * (1 - 1 / d[keep])
        block = U[:, keep] * scale.abs().sqrt()
        blocks.append(block)
        shifts.append(-(m @ block))
        signs.append(scale.sign())
        offsets.append(-0.5 * d[keep].log().sum())
    out = SpectralHead(
        W, b + torch.stack(offsets), torch.cat(blocks, 1), torch.cat(shifts), torch.stack(signs)
    )
    head = SpectralHead(*(a.to(dtype).contiguous() for a in out))
    if not all(torch.isfinite(a).all() for a in head):
        raise ArithmeticError("nonfinite head")
    return head, torch.stack(omitted)
