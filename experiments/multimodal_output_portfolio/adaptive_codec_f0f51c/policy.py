"""Finite-horizon output portfolios. Policy code never sees rewards or targets."""

import math
from itertools import permutations

import torch
from torch import nn
from torch.nn import functional as F

from qvi_torch import LOW, QVI, SPAN, validate

MODES = tuple(range(4))
STOP = 4
PATHS = ((),) + tuple((a,) for a in MODES) + tuple(permutations(MODES, 2))
DTYPE = torch.float64


def pooled(log_prob, reward, eta):
    """Uniform context distribution. No averaging conditional certainty equivalents."""
    if (
        not math.isfinite(eta)
        or eta < 0
        or reward.shape != log_prob.shape
        or log_prob.ndim != 2
        or not log_prob.numel()
        or not torch.isfinite(reward).all()
        or not torch.isfinite(log_prob).all()
        or log_prob.logsumexp(1).abs().max() > 1.0e-10
    ):
        raise ValueError("expected a complete finite reward law")
    if eta == 0:
        return (log_prob.exp() * reward).sum(1).mean()
    if eta < 1.0e-5:
        center = (log_prob.exp() * reward).sum(1).mean()
        residual = (
            (log_prob.exp() * torch.expm1(-eta * (reward - center))).sum(1).mean()
        )
        return center - torch.log1p(residual) / eta
    return (
        -(
            torch.logsumexp((log_prob - eta * reward).flatten(), 0)
            - math.log(len(reward))
        )
        / eta
    )


class Portfolio(nn.Module):
    """Five-dimensional control, physical carry, and a second decision after decoding."""

    def __init__(self, variant, seed):
        super().__init__()
        if variant not in ("qvi", "open", "direct"):
            raise ValueError("unknown controller")
        self.variant = variant
        with torch.random.fork_rng(devices=[]):
            torch.random.default_generator.manual_seed(seed)
            self.stem = nn.Linear(3072, 5, dtype=DTYPE)
            self.observe = nn.Linear(16 + 4, 5, dtype=DTYPE)
            self.actor = nn.Linear(8 + 4, 5, dtype=DTYPE)
            if variant == "direct":
                self.direct = nn.Linear(5, 8, dtype=DTYPE)
                self.recur = nn.Linear(13, 8, dtype=DTYPE)
            else:
                self.body = QVI(
                    torch.randn(76, dtype=DTYPE) * 0.3,
                    torch.randn(8, 6, dtype=DTYPE) * 0.4,
                )

    def begin(self, embedding):
        if (
            embedding.ndim != 3
            or embedding.shape[1:] != (4, 768)
            or len(embedding) == 0
            or embedding.dtype != DTYPE
            or not torch.isfinite(embedding).all()
        ):
            raise ValueError("expected four finite 768-d embeddings")
        drive = torch.tanh(self.stem(embedding.flatten(1) * math.sqrt(768)))
        if self.variant == "direct":
            state = torch.tanh(self.direct(drive))
            features = state
        else:
            state = self.body.advance(self.body.begin(drive), drive, 4)
            validate(state)
            features = 2 * (state[0] - LOW) / SPAN - 1
        return self.actor(F.pad(features, (0, 4))), state, drive

    def resume(self, state, drive, first, feedback):
        if (
            first.shape != (len(drive),)
            or first.dtype != torch.long
            or first.min() < 0
            or first.max() >= 4
            or feedback.shape != (len(drive), 16)
            or feedback.dtype != DTYPE
            or not torch.isfinite(feedback).all()
        ):
            raise ValueError("incomplete observed event")
        action = F.one_hot(first, 4).to(drive)
        obs = torch.zeros_like(feedback) if self.variant == "open" else feedback
        held = torch.tanh(drive + self.observe(torch.cat((obs, action), 1)))
        if self.variant == "direct":
            features = torch.tanh(self.recur(torch.cat((state, held), 1)))
        else:
            child = self.body.advance(state, held, 4)
            validate(child)
            features = 2 * (child[0] - LOW) / SPAN - 1
        logits = self.actor(torch.cat((features, action), 1))
        return logits.masked_fill(F.pad(action.bool(), (0, 1)), float("-inf"))

    def forward(self, embedding, feedback):
        """Counterfactual tree for training or verification, never charged as one path."""
        if feedback.shape != (len(embedding), 4, 16):
            raise ValueError("one feedback vector per repair")
        initial, state, drive = self.begin(embedding)
        repeated = (
            state.repeat_interleave(4, 0)
            if self.variant == "direct"
            else tuple(t.repeat_interleave(4, 0) for t in state)
        )
        child = self.resume(
            repeated,
            drive.repeat_interleave(4, 0),
            torch.arange(4, device=embedding.device).repeat(len(drive)),
            feedback.flatten(0, 1),
        ).reshape(len(drive), 4, 5)
        r = initial.log_softmax(1)
        c = child.log_softmax(2)
        return torch.stack(
            [
                r[:, STOP]
                if not path
                else r[:, path[0]] + c[:, path[0], STOP if len(path) == 1 else path[1]]
                for path in PATHS
            ],
            1,
        )


def fit(model, embedding, feedback, reward, eta, steps, lr):
    """Exact finite-law gradients for policy and physical parameters with frozen experts."""
    opt = torch.optim.AdamW(model.parameters(), lr=lr, weight_decay=0.001)
    history = []
    norms = {}
    for step in range(steps):
        opt.zero_grad(set_to_none=True)
        law = model(embedding, feedback)
        value = pooled(law, reward, eta)
        (-value).backward()
        if step == 0:
            norms = {k: float(p.grad.norm()) for k, p in model.named_parameters()}
        nn.utils.clip_grad_norm_(model.parameters(), 1.0, error_if_nonfinite=True)
        opt.step()
        history.append(float(value.detach()))
    with torch.no_grad():
        history.append(float(pooled(model(embedding, feedback), reward, eta)))
    return {
        "initial": history[0],
        "final": history[-1],
        "first_gradient_norm": norms,
        "updates": steps,
    }
