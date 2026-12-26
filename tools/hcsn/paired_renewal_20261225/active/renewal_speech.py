"""Multi-frame CtMC output passed to the head through two exact contract boundaries per cell."""

from pathlib import Path
from hashlib import sha256
import torch
from torch import nn
from torch.nn import functional as F
from target_repair import standard
from direct_pairs import readout
from renewal_hit import green_factors, green
from hit_label import exact, table
from hit_scale import unit, quote
from quotes import B0, BPRIME, DQ
from dual_hit import rates
from soft_record import encode

ARMS = ("renew", "reset", "sigmoid", "linear", "option", "lowpass", "lif")
DIM = 24
RHO = 1.6 / (1.6 + 0.8)
LAM = 0.8
N = 32


def sources(*extra):
    paths = [
        "RENEWAL_SPEECH_PLAN.md",
        "renewal_speech.py",
        "shd_reversible.py",
        "hear_search.py",
        "../clock.json",
        "target_repair.py",
        "direct_pairs.py",
        "renewal_hit.py",
        "dual_hit.py",
        "hit_label.py",
        "hit_scale.py",
        "contact_contract.py",
        "contract_table.py",
        "abandonment.py",
        "../quotes.py",
        "soft_record.py",
        "vocab_model.py",
        *extra,
    ]
    return {f: sha256(Path(f).read_bytes()).hexdigest() for f in paths}


def axes(x, y, front):
    z = x.flatten(0, 1)
    g = z.T @ z / len(z)
    g.diagonal().add_(0.01)
    if front == "pca":
        p = standard(torch.linalg.eigh(g)[1][:, -DIM:].flip(1))
    elif front == "weighted":
        W = (
            readout(x.flatten(1), y)[0]
            .reshape(16, 70, 20)
            .transpose(0, 1)
            .reshape(70, -1)
        )
        L = torch.linalg.cholesky(g)
        U = torch.linalg.svd(L.T @ W, full_matrices=False).U
        p = torch.linalg.solve_triangular(L.T, standard(U[:, :DIM]), upper=True)
    else:
        raise ValueError(front)
    return p / (z @ p).square().mean(0).sqrt()


def motion(r):
    d, s = r.chunk(2, -1)
    return torch.stack([1.1 * (2 * d - 1), 0.35 + 0.45 * s], -1)


def sequence(theta, *, reset=False, trace=None):
    """12 walks per row. Common reset atom and identical recovery rates."""
    b = theta.new_tensor(1.0)
    if reset:
        k, g = rates(*theta.unbind(-1), b, N, LAM).unbind(-1)
        return torch.stack([(16 * k).exp(), (-16 * k).exp()], -1) / (
            2 * (16 * g).cosh()[..., None]
        )
    H, c = green_factors(theta, b, N, LAM)
    e = torch.eye(N - 1, dtype=theta.dtype, device=theta.device)[N // 2 - 1]
    p = e
    rest = theta.new_zeros(())
    output = []
    for h, d in zip(H.unbind(1), c.unbind(1), strict=True):
        a = p + RHO * rest * e
        A = (a[..., None] * h).sum(-2)
        center = h[..., N // 2 - 1, :]
        total = A.sum(-1, keepdim=True) / (1 - RHO * center.sum(-1, keepdim=True))
        q = A + RHO * total * center
        w = a + RHO * total * e
        output.append(q / w.sum(-1, keepdim=True))
        p = LAM * green(w, h, d)
        rest = (1 - RHO) * (rest + total)
        if trace is not None:
            trace.append((p, rest, q))
    return torch.stack(output, 1)


def priced(h):
    code = unit(h.log(), "odds")
    return ((quote(code) - B0) / (DQ * BPRIME)).flatten(-2)


class Pulse(torch.autograd.Function):
    @staticmethod
    def forward(ctx, t):
        ctx.save_for_backward(t)
        return (t >= 0).to(t.dtype)

    @staticmethod
    def backward(ctx, g):
        return g / (1 + 5 * ctx.saved_tensors[0].abs()).square()


def feature(z, arm, co=None, *, trace=None):
    u = z * 0.75
    if arm == "linear":
        return u
    if arm == "lif":
        v = torch.zeros_like(u[:, 0])
        out = []
        for inp in torch.sigmoid(2 * u).unbind(1):
            v = 0.75 * v + inp
            s = Pulse.apply(v - 1)
            v = v - s
            out.append(s)
        return torch.stack(out, 1)
    if arm == "sigmoid":
        r = (2 * u).sigmoid()
    else:
        r = exact(u) if co is None else table(u, co)
    if arm == "option":
        return r
    if arm == "lowpass":
        v = torch.zeros_like(r[:, 0])
        out = []
        for inp in r.unbind(1):
            v = 0.5 * (v + inp)
            out.append(v)
        return torch.stack(out, 1)
    if arm not in ("renew", "reset", "sigmoid"):
        raise ValueError(arm)
    h = sequence(motion(r), reset=arm == "reset", trace=trace)
    return priced(h)


def batch(x, p, arm, co):
    return torch.cat([feature(a @ p, arm, co).flatten(1) for a in x.split(128)])


def report(z, y, person=None):
    assert torch.isfinite(z).all()
    pred = z.argmax(1)
    hit = pred == y
    res = dict(n=len(hit), hits=int(hit.sum()), pred=encode(pred.byte().cpu().numpy()))
    if person is not None:
        res["held"] = [int(hit[person == i].sum()) for i in (4, 5)]
    return res


class Encoder(nn.Module):
    def __init__(self, p, arm, co):
        super().__init__()
        self.proj = nn.Parameter(p.clone())
        self.bias = nn.Parameter(p.new_zeros(DIM))
        self.arm = arm
        self.register_buffer("co", co)
        if arm == "attention":
            self.qkv = nn.Linear(DIM, DIM * 3, bias=False, dtype=p.dtype)
            self.out = nn.Linear(DIM, DIM, bias=False, dtype=p.dtype)

    def forward(self, x):
        z = x @ self.proj + self.bias
        if self.arm != "attention":
            return feature(z, self.arm, self.co).flatten(1)
        z = z * 0.75
        q, k, v = self.qkv(z).chunk(3, -1)
        a = F.scaled_dot_product_attention(
            q.unsqueeze(1), k.unsqueeze(1), v.unsqueeze(1), is_causal=True
        ).squeeze(1)
        return (z + self.out(a)).flatten(1)
