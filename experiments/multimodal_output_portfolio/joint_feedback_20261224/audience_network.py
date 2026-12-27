"""Trainable four-date ordered text and audience controller with a single physical ledger."""
from itertools import product
import numpy as np
import torch
from torch import nn

from audience_utility import SPANS, rates
from conditional_roll import Conditional
from dates_opt import FEES
from joint_dates import D, SEEDS, State, simplex
from resource_opt import require
from roll_bank import Reissue

BODIES = ("leak", "roll", "local")


def tasks():
    for spec in product(BODIES, ("fixed", "forward"), SEEDS):
        yield "_".join(map(str, spec)), spec


def project(x):
    blocks = [simplex(x[:, :216].reshape(-1, 27)).reshape(-1, 216)]
    for l, r in SPANS[1:]:
        blocks.extend([x[:, l:r-6].clamp(0., 1.), simplex(x[:, r-6:r])])
    return torch.cat(blocks, 1)


def losses(squared):
    return torch.stack([squared[..., l:r].sum(-1) for l, r in SPANS], -1)


def batch(d):
    return tuple(torch.as_tensor(d[k], dtype=D) for k in ("x", "lookup", "matched", "y"))


def network(spec, scale, schedule):
    cls = Conditional if spec[0] == "local" else Reissue
    model = cls(spec, [1.]*4)
    model.decode = nn.Linear(16, 378, dtype=D)
    costs = rates(scale)
    step = np.r_[np.full(216, .05), *[np.r_[np.full(r-l-6, .5*np.sqrt(s)), np.full(6, .10)]
                                      for (l, r), s in zip(SPANS[1:], scale, strict=True)]]
    model.step = torch.tensor(step, dtype=D)
    model.register_buffer("metric", torch.tensor(costs, dtype=D))
    model.register_buffer("fee", torch.tensor(FEES, dtype=D))
    left = 1.-np.vstack((np.zeros(4), schedule.cumsum(0)[:-1]))
    raw = np.divide(schedule, left, out=np.zeros_like(schedule), where=left > 1.e-10)
    require(raw.min() >= -1.e-10 and raw.max() <= 1.+1.e-7, "schedule")
    with torch.no_grad():
        model.decode.weight.mul_(.15)
        model.decode.bias.zero_()
        model.schedule.copy_(torch.logit(torch.tensor(raw.clip(.02, .98), dtype=D)))
    return model


def update(net, state, chunk, prior, candidate, match, t, adjust=True, scale=True):
    carry, held, cash, draft = state
    drive = net.encoder(chunk)+net.inject(torch.cat((held, 1.-cash/15.), 1))[:, None]
    hidden, successor = net.dynamics(drive, carry)
    if scale:
        hidden = ((hidden-net.center[t])/(2.*net.width[t])).clamp(-2., 2.)
    content = project(candidate+net.step*net.decode(hidden)) if adjust else candidate
    distances = losses((content-draft).square()*net.metric)
    signal = torch.cat([hidden, torch.log1p(distances), held, cash/15., match[:, None]], 1)
    request = (1.-held)*torch.sigmoid(net.allocate(signal)+net.schedule[t])
    total = (request @ net.cost).clamp_min(1.e-14)[:, None]
    a = request*(cash/total).clamp(0., 1.)
    amount = held+a
    left = (15.-amount @ net.cost)[:, None].clamp_min(0.)
    out = torch.cat([draft[:, l:r]+a[:, m:m+1]*(content[:, l:r]-prior[:, l:r])
                     for m, (l, r) in enumerate(SPANS)], 1)
    return State(successor, amount, left, out), a, content, hidden


def forecast(net, x, p, match, adjust=True, scale=True):
    prior = p[:, 4]
    state = net.initial(prior)
    start = 0
    rows = []
    for t, end in enumerate((4, 5, 6, 8)):
        state, a, content, h = update(net, state, x[:, start:end], prior, p[:, t], match[:, t], t,
                                      adjust, scale)
        rows.append((state.current, a, content, h))
        start = end
    return tuple(torch.stack(z, 1) for z in zip(*rows))


def reward(net, out, amount, y):
    loss = losses((out-y[:, None]).square()*net.metric)
    variance = torch.stack([torch.zeros_like(y[:, 0]), *[
        .25*(1.-y[:, r-6:r].square().sum(-1)) for l, r in SPANS[1:]]], 1)
    q = 1.-loss-variance[:, None]
    return q.sum(2)/8.+q.amin(2)/2.-(net.fee+(amount @ net.cost).cumsum(1)/16.)/256.


@torch.no_grad()
def evaluate(net, data, adjust=True, scale=True, size=96):
    rows = []
    for i in range(0, len(data[0]), size):
        x, p, match, y = (v[i:i+size] for v in data)
        out, a, proposal, h = forecast(net, x, p, match, adjust, scale)
        rows.append((reward(net, out, a, y), out, a, proposal, h))
    return [torch.cat(z, 0).numpy() for z in zip(*rows)]


@torch.no_grad()
def calibrate(net, data, w):
    hidden = evaluate(net, data, scale=False)[4]
    m = np.einsum("i,ijk->jk", w, hidden)
    s = np.sqrt(np.einsum("i,ijk->jk", w, (hidden-m)**2))
    net.center.copy_(torch.tensor(m))
    net.width.copy_(torch.tensor(s.clip(.001, None)))
    require(np.isfinite(s).all(), "readout scale")
    return dict(mean=m.mean(1).tolist(), width=s.mean(1).tolist(), floored=int((s < .001).sum()))


def backward(net, inputs, scores, marginal, size=96):
    actual = 0.
    for i in range(0, len(inputs[0]), size):
        ix = slice(i, i+size)
        x, p, match, y = (v[ix] for v in inputs)
        out, a, *_ = forecast(net, x, p, match)
        v = reward(net, out, a, y)
        actual = max(actual, float(abs(scores[ix]-v.detach().numpy()).max()))
        (-v*torch.tensor(marginal[ix], dtype=D)).sum().backward()
    require(actual < 1.e-10, "global path")
    return actual
