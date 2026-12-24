"""Actual 4,096-frame endpoint difference and gradients with respect to the selected head."""

from hashlib import sha256
import numpy as np
import torch
import roll_weak as wk
import roll_bits as rb
import roll_fisher as field
import roll_switch as sw
from roll_dither import WIDTH, endpoint
from write_bipolar import features
from roll_decision import save


def trial():
    a, t, _, _ = rb.material()
    # First seed, predetermined single-edit policy and one independent payload.
    w = np.load("roll_cache/weak_bipolar_0.npy", allow_pickle=False)[wk.DIRECT.index("single")]
    assert (
        sha256(w.tobytes()).hexdigest()
        == sw.read("roll_weak_0")["bipolar"]["rows"]["single"]["digest"]
    )
    views = features([r[192:] for r in a])
    xx, yy = wk.labels(t[192:], rb.SEEDS[0] + 69000)
    z = field.design(*[v - v.mean(1, keepdims=True) for v in views])
    v = torch.tensor(z.reshape(len(z), 36, -1))
    w0 = torch.tensor(w.ravel(), requires_grad=True)
    order = torch.tensor(sw.orders())
    x = torch.tensor((xx + 1) / 2)
    y = torch.tensor(yy)

    def prob(u):
        p = (((v @ u) @ order.T).softmax(-1) @ order).reshape(len(z), 6, 6)
        return (p @ x[:, :, None]).squeeze(-1)

    p = prob(w0)
    rng = torch.Generator().manual_seed(2271)
    noise = 0.4 * torch.rand(len(z), 4100, 6, dtype=torch.double, generator=rng) - 0.2
    slopes = endpoint(p.detach(), noise)
    length = 1 + 2 * WIDTH
    assert torch.equal(slopes[0], torch.full_like(p, 1 / length))
    grads = torch.autograd.grad((y * slopes[0] * p).mean(), w0)[0]
    scores = (v @ w0.detach()) @ order.T
    reward = (y.unsqueeze(-1) * x.unsqueeze(1)).reshape(len(z), 36) @ order.T
    reward = reward / (length * 6)
    q = scores.softmax(1)
    cov = q * (reward - (q * reward).sum(1, keepdims=True))
    adj = (v.transpose(1, 2) @ (cov @ order).unsqueeze(-1)).squeeze(-1).mean(0)
    error = float((adj - grads).abs().max())
    assert error < 1e-10
    base = p.detach()
    gain = float((y * (base - 0.5)).mean() / length)

    def increment(m):
        return float((y * (prob(m) - base)).mean() / length)

    errs = []
    for direction in torch.randn(7, len(adj), dtype=torch.double, generator=rng):
        d = direction / direction.norm()
        h = 1e-5
        a = w0.detach()
        fd = (increment(a + h * d) - increment(a - h * d)) / (2 * h)
        errs.append(abs(fd - float(adj @ d)))
    assert max(errs) < 1e-8
    return dict(
        groups=len(z),
        width=WIDTH,
        pressure=[float(slopes[1].min()), float(slopes[1].max())],
        improvement=gain,
        l2=float(adj.norm()),
        maximum=error,
        directional=errs,
        least=float(p.detach().min()),
        largest=float(p.detach().max()),
    )


if __name__ == "__main__":
    torch.set_num_threads(1)
    result = trial()
    print(result)
    save("weak_terminal", result)
