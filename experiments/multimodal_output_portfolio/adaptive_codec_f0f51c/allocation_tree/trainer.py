"""Differentiable finite-horizon four-way allocation with stochastic execution.

Independent of the rational enumerator. Uses no speech data or hidden labels.
"""

import json
import time
from pathlib import Path

import torch
from torch import nn
from torch.nn import functional as F

from qvi_torch import LOW, QVI, SPAN, validate

D = torch.float64


def binary(n, device):
    return (
        (torch.arange(n, device=device)[:, None] >> torch.arange(4, device=device)) & 1
    ).to(D)


class World:
    def __init__(self, device):
        z = binary(16, device)
        self.context = z
        self.state = z
        q = (2 + 3 * z[:, None]) / 8
        q = q + (1 - q) * z[None]
        self.deliver = (
            q.sum(2) / 8 + q.amin(2) / 2 - (q[:, :, 1] - q[:, :, 3]).square() / 16
        )
        idx = torch.arange(8, device=device)
        m = idx // 2
        rule = (idx % 2).to(D)
        self.next = torch.arange(16, device=device)[:, None] | (1 << m)
        self.p = (6 + 3 * z[:, None, m] + 2 * z[None, :, m ^ 1] + 5 * rule) / 16
        self.cost = (2 + m + 3 * rule) / 128
        self.chi = (1 + rule) / 32
        self.time = torch.eye(3, dtype=D, device=device)

    def offers(self, value):
        up = value[:, self.next]
        hold = value[:, :, None]
        # Expected utility of complete post-outcome continuation, not the
        # driver applied to its conditional mean.
        invest = (
            (1 - self.p) * (hold - self.chi * hold.square())
            + self.p * (up - self.chi * up.square())
            - self.cost
        )
        return torch.cat((self.deliver[:, :, None], invest), 2)

    def solve(self):
        tail = self.deliver
        goals = []
        for _ in range(3):
            value = self.offers(tail)
            goals.append(value)
            tail = value.amax(2)
        return tail[:, 0], torch.stack(goals)

    def evaluate(self, policy, trace=False):
        tail = self.deliver
        offers = []
        for step in range(3):
            value = self.offers(tail)
            offers.append(value)
            tail = (value * policy[step]).sum(2)
        return (tail[:, 0], offers) if trace else tail[:, 0]

    def manual(self, policy):
        """Adjoint with the nonlinear driver slope included at each successor."""
        _, values = self.evaluate(policy, True)
        batch = len(self.context)
        adj = torch.zeros_like(self.deliver)
        adj[:, 0] = 1 / batch
        deriv = torch.zeros_like(policy)
        for step in range(2, -1, -1):
            # Differentiate w.r.t. logits, then propagate incoming weight.
            row = values[step]
            pi = policy[step]
            deriv[step] = adj[:, :, None] * pi * (row - (pi * row).sum(2, keepdim=True))
            tail = (
                self.deliver
                if not step
                else (values[step - 1] * policy[step - 1]).sum(2)
            )
            flow = adj[:, :, None] * pi[:, :, 1:]
            same = flow * (1 - self.p) * (1 - 2 * self.chi * tail[:, :, None])
            win = flow * self.p * (1 - 2 * self.chi * tail[:, self.next])
            adj = same.sum(2).scatter_add(
                1,
                self.next.expand(batch, -1, -1).reshape(batch, -1),
                win.reshape(batch, -1),
            )
        return deriv


class Neuromotor(nn.Module):
    def __init__(self, kind, seed):
        super().__init__()
        self.kind = kind
        with torch.random.fork_rng(devices=[]):
            torch.random.default_generator.manual_seed(seed)
            self.encoder = nn.Linear(4, 5, dtype=D)
            self.head = nn.Sequential(
                nn.Linear(15, 48, dtype=D), nn.Tanh(), nn.Linear(48, 9, dtype=D)
            )
            if kind == "qvi":
                self.body = QVI(
                    torch.randn(76, dtype=D) * 0.2, torch.randn(8, 6, dtype=D) * 0.4
                )
            elif kind == "direct":
                self.body = nn.Linear(5, 8, dtype=D)
            else:
                raise ValueError("unknown encoder")

    def forward(self, w, check=False):
        drive = self.encoder(w.context * 2 - 1).tanh()
        if self.kind == "qvi":
            law = self.body.advance(self.body.begin(drive), drive, 4)
            if check:
                validate(law)
            root = (law[0] - LOW) * 2 / SPAN - 1
        else:
            root = self.body(drive).tanh()
        # The state of all four outputs and remaining time are observed.
        # Keep the root memory fixed; update the portfolio after each event.
        features = torch.cat(
            (
                root[None, :, None].expand(3, 16, 16, 8),
                (w.state[None, None] * 2 - 1).expand(3, 16, 16, 4),
                w.time[:, None, None].expand(3, 16, 16, 3),
            ),
            3,
        )
        return self.head(features)


def row_score(world, logits):
    soft = logits.softmax(3)
    hard = F.one_hot(logits.argmax(3), 9).to(D)
    return {
        "soft": float(world.evaluate(soft).mean()),
        "hard": float(world.evaluate(hard).mean()),
        "first": logits[2, :, 0].argmax(1).tolist(),
    }


def compare_gradient(w):
    generator = torch.Generator().manual_seed(94481)
    z = (
        torch.randn((3, 16, 16, 9), generator=generator, dtype=D)
        .to(w.context.device)
        .requires_grad_()
    )
    prob = z.softmax(3)
    mean = w.evaluate(prob).mean()
    gradient = torch.autograd.grad(mean, z)[0]
    with torch.no_grad():
        manual = w.manual(prob)
        direct = float((manual - gradient).abs().max())
        direction = torch.randn(z.shape, generator=generator, dtype=D).to(
            w.context.device
        )
        direction /= direction.norm()
        finite = float(
            (
                w.evaluate((z + 1e-4 * direction).softmax(3)).mean()
                - w.evaluate((z - 1e-4 * direction).softmax(3)).mean()
            )
            / 2e-4
        )
        gap = abs(finite - float((manual * direction).sum()))
        if direct > 1e-12 or gap > 1e-8:
            raise ArithmeticError("gradient mismatch")
        return {
            "coordinates": z.numel(),
            "manual_max_abs": direct,
            "directional_abs": gap,
        }


def train(w, kind, warmup, seed):
    start = time.perf_counter()
    model = Neuromotor(kind, seed).to(w.context.device)
    opt = torch.optim.AdamW(model.parameters(), lr=0.025, weight_decay=0.001)
    target, table = w.solve()
    # Exact model-based planner supervision; oracle access only in warm-up.
    labels = table.argmax(-1).flatten()
    for k in range(160):
        opt.zero_grad(set_to_none=True)
        logits = model(w, check=(k == 0))
        loss = (
            F.cross_entropy(logits.reshape(-1, 9), labels)
            if k < warmup
            else -w.evaluate(logits.softmax(3)).mean()
        )
        loss.backward()
        nn.utils.clip_grad_norm_(model.parameters(), 1, error_if_nonfinite=True)
        opt.step()
    with torch.no_grad():
        logits = model(w, check=True)
        result = row_score(w, logits)
        hard = F.one_hot(logits.argmax(3), 9).to(D)
        observed = w.evaluate(hard)
        if not torch.isfinite(logits).all() or (observed > target + 1e-12).any():
            raise ValueError("invalid deployed law")
        result.update(
            kind=kind,
            seed=seed,
            warmup=warmup,
            updates=160,
            params=sum(p.numel() for p in model.parameters()),
            exact_contexts=int(((target - observed).abs() <= 1e-12).sum()),
            hard_gap=float((target - observed).mean()),
            worst_context_gap=float((target - observed).max()),
            seconds=time.perf_counter() - start,
        )
        return result


def study(device):
    torch.set_num_threads(1)
    start = time.perf_counter()
    if device == "cuda" and not torch.cuda.is_available():
        raise RuntimeError("requested CUDA")
    w = World(device)
    opt, _ = w.solve()
    if opt.device.type != device:
        raise RuntimeError("wrong execution target")
    output = {
        "synthetic": True,
        "device": device,
        "torch": str(torch.__version__),
        "hardware": torch.cuda.get_device_name() if device == "cuda" else "CPU",
        "dp": opt.tolist(),
        "mean": float(opt.mean()),
        "gradient": compare_gradient(w),
        "fits": [],
    }
    for seed in (17, 71, 131):
        for kind in ("direct", "qvi"):
            for warmup in (0, 80):
                output["fits"].append(train(w, kind, warmup, seed))
    output["wall_s"] = time.perf_counter() - start
    return output


if __name__ == "__main__":
    result = study("cuda")
    Path("result.json").write_text(json.dumps(result, indent=2, allow_nan=False) + "\n")
