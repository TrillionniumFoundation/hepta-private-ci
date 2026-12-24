"""A causal, differentiable four-date generator with irrevocable production and a carry."""
import itertools
import math
from typing import NamedTuple

import numpy as np
import torch
from torch import nn

from av_data import CUTS
from dates_data import TIMES
from dates_opt import FEES
from resource_opt import C, require

SEEDS = (6101, 6102, 6103)
STEPS = (0, 4, 16)
D = torch.float64


def tasks():
    for body, risk, content, seed in itertools.product(
            ("leak", "hx"), ("fixed", "forward"), ("prior", "ridge"), SEEDS):
        yield f"{body}_{risk}_{content}_{seed}", (body, risk, content, seed)


def simplex(x):
    v = x.sort(dim=-1, descending=True).values
    threshold = (v.cumsum(1)-1.) / torch.arange(1, v.shape[1]+1, device=v.device)
    live = (v > threshold).sum(1, keepdim=True)
    return torch.relu(x-threshold.gather(1, live-1))


class State(NamedTuple):
    carry: object
    spent: torch.Tensor
    remaining: torch.Tensor
    current: torch.Tensor


class Generator(nn.Module):
    def __init__(self, spec, scales):
        super().__init__()
        self.body, self.risk, self.content, seed = spec
        torch.manual_seed(seed)
        self.encoder = nn.Linear(111, 16, dtype=D)
        self.inject = nn.Linear(5, 16, bias=False, dtype=D)
        self.contract = nn.Parameter(torch.zeros((16, 2), dtype=D))
        self.decode = nn.Linear(16, 171, dtype=D)
        self.allocate = nn.Linear(26, 4, bias=False, dtype=D)
        self.schedule = nn.Parameter(torch.logit(torch.tensor([.18, .12, .10, .25], dtype=D))
                                     .unsqueeze(1).repeat(1, 4))
        if self.body == "hx":
            from hepta_flow import BoundaryFlow
            self.flow = BoundaryFlow(dtype=D, whiten=False)
        self.register_buffer("cost", torch.tensor(C, dtype=D))
        self.register_buffer("scales", torch.tensor(scales, dtype=D))
        self.register_buffer("step", torch.tensor(np.repeat(
            .5*np.sqrt(np.array(scales)*np.array([2./27., 1., 1., 1.])), np.diff(CUTS)), dtype=D))
        with torch.no_grad():
            self.decode.weight.mul_(.15)
            self.decode.bias.zero_()
            self.allocate.weight.mul_(.25)

    def dynamics(self, z, carry):
        if self.body == "hx":
            trace = self.flow(z, self.contract, state=carry)
            return trace.boundary[:, -1]*10., trace.state
        h = torch.zeros_like(z[:, 0]) if carry is None else carry
        gain, speed = self.contract.unbind(-1)
        lam = torch.sigmoid(speed)
        for x in z.unbind(1):
            h = h + lam*(torch.tanh(x+torch.tanh(gain)*h)-h)
        return h, h

    def initial(self, prior):
        return State(None, prior.new_zeros((len(prior), 4)), prior.new_full((len(prior), 1), 15.), prior)

    def update(self, state, chunk, prior, proposal, unseen, t, *, inject=True, adjust=True):
        carry, held, balance, draft = state
        history = torch.cat((held, 1.-balance/15.), 1)
        shift = self.inject(history if inject else 0.*history)
        z = self.encoder(chunk)+shift[:, None]
        h, successor = self.dynamics(z, carry)
        base = proposal if self.content == "ridge" else prior
        if adjust:
            v = base + self.step*self.decode(h)
            v = torch.cat([simplex(v[:, :27]), v[:, 27:].clamp(0., 1.)], 1)
        else:
            v = base
        # Proposal distance uses the visible draft and never the scoring target.
        distance = errors(v, draft)
        d = torch.log1p(distance/self.scales)
        features = torch.cat([h, d, held, balance/15., unseen], 1)
        gate = torch.sigmoid(self.allocate(features)+self.schedule[t])
        mask = torch.cat([1.-unseen, torch.ones_like(gate[:, 1:])], 1)
        raw = (1.-held)*gate*mask
        ratio = balance/(raw @ self.cost).clamp_min(1.e-14)[:, None]
        a = raw*ratio.clamp(0., 1.)
        amount = held+a
        remaining = (15.-amount @ self.cost)[:, None].clamp_min(0.)
        out = torch.cat([draft[:, l:r]+a[:, j:j+1]*(v[:, l:r]-prior[:, l:r])
                         for j, (l, r) in enumerate(zip(CUTS, CUTS[1:]))], 1)
        return State(successor, amount, remaining, out), a, v, h

    def forward(self, x, p, unseen, *, inject=True, adjust=True):
        initial = p[:, 4]
        state = self.initial(initial)
        rows, left = [], 0
        for t, right in enumerate(TIMES):
            proposal = p[:, t] if self.content == "ridge" else None
            state, a, v, h = self.update(state, x[:, left:right], initial, proposal, unseen, t,
                                         inject=inject, adjust=adjust)
            rows.append((state.current, a, v, h))
            left = right
        return tuple(torch.stack(items, 1) for items in zip(*rows))


def errors(y, target):
    return torch.stack([((y[..., l:r]-target[..., l:r])**2).sum(-1)/(2. if i == 0 else r-l)
                        for i, (l, r) in enumerate(zip(CUTS, CUTS[1:]))], -1)


def reward(net, current, a, y):
    loss = errors(current, y[:, None])
    q = 1.-loss/net.scales
    cost = (a @ net.cost).cumsum(1)
    score = q.sum(2)/8.+q.amin(2)/2.-(cost/16.+a.new_tensor(FEES))/256.
    return score, loss, cost


def tensors(subset, d):
    x, p, y = [torch.as_tensor(d[k], dtype=D) for k in ("x", "p", "y")]
    flag = torch.full((len(x), 1), float(subset == "script"), dtype=D)
    return x, p, flag, y


def chunks(inputs, size):
    for i in range(0, len(inputs[0]), size):
        yield i, tuple(z[i:i+size] for z in inputs)


@torch.no_grad()
def evaluate(net, inputs, size=96, **kw):
    result = []
    for _, (x, p, flag, y) in chunks(inputs, size):
        out, a, v, h = net(x, p, flag, **kw)
        netval, loss, cost = reward(net, out, a, y)
        result.append((netval, loss, cost, out, a, v, h))
    values = [torch.cat(k, 0).numpy() for k in zip(*result)]
    score, loss, cost, out, a, v, h = values
    require(all(np.isfinite(t).all() for t in values) and min(a.min(), out.min()) >= -1.e-10
            and out.max() <= 1.+1.e-10 and a.sum(1).max() <= 1.+1.e-10 and
            cost.max() <= 15.+1.e-10 and abs(out[:, :, :27].sum(2)-1.).max() < 1.e-10, "outputs")
    return values


def backward(net, inputs, score, marginal, size=96):
    gap = 0.
    for i, (x, p, flag, y) in chunks(inputs, size):
        out, a, *_ = net(x, p, flag)
        actual = reward(net, out, a, y)[0]
        take = slice(i, i+len(y))
        gap = max(gap, float(abs(actual.detach().numpy()-score[take]).max()))
        # The adjoint is computed at the current score over the entire population.
        (-actual*torch.as_tensor(marginal[take], dtype=D)).sum().backward()
    require(gap < 1.e-10, "same forward")
    return gap
