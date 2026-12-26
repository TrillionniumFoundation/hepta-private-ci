"""Input-conditioned HCSN or matched direct control with exactly five legal paths.

No observations or posterior features from the future are made available to
the corresponding decision network. Training may enumerate both first actions.
"""

import math

import torch
from torch import nn
from torch.nn import functional as F

from policy import pooled
from qvi_torch import LOW, QVI, SPAN, validate

# Endpoints 0 no purchase, 1 A, 2 V, 3 AV, 4 VA.
TERMINALS = (0, 1, 2, 3, 3)
FEES = (0.0, 1 / 64, 2 / 64, 3 / 64, 3 / 64)
FEATURES = 259
T = torch.float64


def quality(q):
    if (
        q.ndim != 3
        or q.shape[1:] != (4, 4)
        or not torch.isfinite(q).all()
        or q.min() < 0
        or q.max() > 1
    ):
        raise ValueError("four bounded scores per available terminal required")
    return q.sum(2) / 8 + q.amin(2) / 2


def payoffs(q):
    return quality(q)[:, TERMINALS] - q.new_tensor(FEES)


class Planner(nn.Module):
    """Act either on a shared direct state or on an input-dependent probability law."""

    def __init__(self, kind, seed):
        super().__init__()
        if kind not in ("qvi", "direct", "open", "fixed"):
            raise ValueError("unrecognized kind")
        self.kind = kind
        with torch.random.fork_rng(devices=[]):
            torch.random.default_generator.manual_seed(seed)
            self.encoder = nn.Linear(FEATURES, 5, dtype=T)
            self.close = nn.Linear(8, 3, dtype=T)
            self.after = nn.Linear(8 + 8 + 2, 2, dtype=T)
            self.update = nn.Linear(12, 5, dtype=T)
            if kind == "direct":
                self.start = nn.Linear(5, 8, dtype=T)
                self.cell = nn.Linear(13, 8, dtype=T)
            else:
                self.physical = QVI(
                    torch.randn(76, dtype=T) * 0.25, torch.randn(8, 6, dtype=T) * 0.4
                )
                if kind == "fixed":
                    self.physical.adapter.data.zero_()
                    self.physical.adapter.requires_grad_(False)

    def encode(self, v):
        if (
            v.dtype != T
            or v.ndim != 2
            or v.shape[1] != FEATURES
            or not torch.isfinite(v).all()
        ):
            raise ValueError("invalid visible state")
        return torch.tanh(self.encoder(v))

    def begin(self, visible):
        d = self.encode(visible)
        if self.kind == "direct":
            state = torch.tanh(self.start(d))
            f = state
        else:
            state = self.physical.advance(self.physical.begin(d), d, 4)
            validate(state)
            f = 2 * (state[0] - LOW) / SPAN - 1
        return self.close(f), (state, d, f)

    def resume(self, carry, bought, visible):
        state, drive, f = carry
        if (
            bought.dtype != torch.long
            or bought.shape != (len(drive),)
            or bought.min() < 1
            or bought.max() > 2
            or len(visible) != len(drive)
        ):
            raise ValueError("expected one authorized observation")
        grant = F.one_hot(bought - 1, 2).to(drive)
        x = drive if self.kind == "open" else self.encode(visible)
        delta = torch.tanh(self.update(torch.cat((drive, x, grant), 1)))
        if self.kind == "direct":
            h = torch.tanh(self.cell(torch.cat((state, delta), 1)))
        else:
            state = self.physical.advance(state, delta, 4)
            validate(state)
            h = 2 * (state[0] - LOW) / SPAN - 1
        return self.after(torch.cat((f, h, grant), 1))

    def logits(self, x):
        if x.ndim != 3 or x.shape[1:] != (4, FEATURES):
            raise ValueError("four terminal layouts")
        # x[:,3] is deliberately unused in the actor. Both observations have
        # already been paid for when this terminal is reached.
        r, (state, d, f) = self.begin(x[:, 0])
        repeated = (
            state.repeat_interleave(2, 0)
            if self.kind == "direct"
            else tuple(s.repeat_interleave(2, 0) for s in state)
        )
        c = self.resume(
            (repeated, d.repeat_interleave(2, 0), f.repeat_interleave(2, 0)),
            torch.tensor([1, 2], device=x.device).repeat(len(d)),
            x[:, 1:3].flatten(0, 1),
        )
        return r, c.reshape(len(x), 2, 2)

    def forward(self, x):
        root, child = self.logits(x)
        a = root.log_softmax(1)
        b = child.log_softmax(2)
        return torch.cat((a[:, :1], a[:, 1:] + b[:, :, 0], a[:, 1:] + b[:, :, 1]), 1)

    @torch.no_grad()
    def greedy(self, x):
        root, child = self.logits(x)
        return decide(root, child)


def decide(root, child):
    a = root.argmax(1)
    continue_first = child.argmax(2).gather(1, (a - 1).clamp_min(0)[:, None])[:, 0]
    return a + 2 * continue_first * (a != 0)


def train(model, x, q, eta, steps, rate, recursion=False):
    """Full tree policy derivative; q is an offline, frozen payoff table."""
    opt = torch.optim.AdamW(
        (p for p in model.parameters() if p.requires_grad), lr=rate, weight_decay=0.002
    )
    reward = payoffs(q)
    if recursion:
        if eta != 4:
            raise ValueError("fixed recursive risk profile")
        reward = backward(q)
    log = []
    for epoch in range(steps):
        opt.zero_grad(set_to_none=True)
        law = model(x)
        value = pooled(law, reward, eta)
        (-value).backward()
        norm = nn.utils.clip_grad_norm_(
            model.parameters(), 1.0, error_if_nonfinite=True
        )
        opt.step()
        if epoch == 0 or epoch + 1 == steps:
            log.append([epoch, float(value.detach()), float(norm)])
    with torch.no_grad():
        log.append([steps, float(pooled(model(x), reward, eta)), None])
    return log


def backward(q):
    """A fixed cash-flow discount per information action, applied at its time.

    This computes path return before the outer entropic risk transform, not
    recursively nested constant-risk CE. See the risk schedule in the protocol.
    """
    g = quality(q)
    beta = 0.98
    a, v = FEES[1:3]
    return torch.stack(
        (
            g[:, 0],
            beta * g[:, 1] - a,
            beta * g[:, 2] - v,
            beta * (beta * g[:, 3] - v) - a,
            beta * (beta * g[:, 3] - a) - v,
        ),
        1,
    )


def posterior_gain(q, eta):
    """Paired exponential-moment reductions, including future counterfactuals."""
    if eta < 0 or not math.isfinite(eta):
        raise ValueError("risk parameter")
    r = payoffs(q)
    v = -torch.expm1(-eta * r) / eta if eta else r
    return v - v[:, :1]
