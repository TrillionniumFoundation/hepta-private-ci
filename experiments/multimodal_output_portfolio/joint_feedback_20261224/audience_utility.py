"""Ordered characters, continuous forecasts and the expected Brier loss against a sampled vote."""
import numpy as np
from av_data import simplex
from dates_opt import FEES
from resource_opt import C, require


CUTS = (0, 216, 286, 308, 378)
SPANS = list(zip(CUTS, CUTS[1:]))
BLOCKS = ((0, 64), (64, 80), (80, 144))


def target(panel):
    y = [panel["order"].reshape(-1, 216)]
    for i, (l, r) in enumerate(BLOCKS):
        votes = panel["votes"][:, i]
        y.extend([panel["physical"][:, l:r], votes/votes.sum(1)[:, None]])
    out = np.column_stack(y)
    check(out)
    return out


def project(x):
    y = [simplex(x[:, :216].reshape(-1, 27)).reshape(-1, 216)]
    for l, r in SPANS[1:]:
        y.extend([x[:, l:r-6].clip(0., 1.), simplex(x[:, r-6:r])])
    return np.column_stack(y)


def check(x):
    require(x.shape[-1] == 378 and np.isfinite(x).all() and x.min() >= -1.e-10
            and x.max() <= 1.+1.e-10, "output domain")
    for z in (x[..., :216].reshape(-1, 27), *(x[..., r-6:r] for _, r in SPANS[1:])):
        require(abs(z.sum(-1)-1.).max() < 1.e-10, "probability law")


def rates(scale):
    return np.r_[np.full(216, 1./16.), *[np.r_[np.full(r-l-6, .5/((r-l-6)*s)), np.full(6, .25)]
                                          for (l, r), s in zip(SPANS[1:], scale, strict=True)]]


def noise(y):
    return np.column_stack([np.zeros(len(y)), *[.25*(1.-(y[:, r-6:r]**2).sum(1)) for l, r in SPANS[1:]]])


def distance(x, y, scale):
    v = (x-y)**2*rates(scale)
    return np.stack([v[..., l:r].sum(-1) for l, r in SPANS], -1)


def gram(offers, y, scale):
    x = offers.copy()
    x[:, :4] -= offers[:, 4:]
    x[:, 4] -= y
    x *= np.sqrt(rates(scale))
    q = np.stack([x[:, :, l:r] @ x[:, :, l:r].transpose(0, 2, 1) for l, r in SPANS], 1)
    q[:, :, 4, 4] += noise(y)
    return q


def deliver(offer, amount):
    base = offer[:, 4:]
    return np.concatenate([base[:, :, l:r]+np.cumsum(
        (offer[:, :4, l:r]-base[:, :, l:r])*amount[:, :, j:j+1], 1)
        for j, (l, r) in enumerate(SPANS)], 2)


def classify(out, y, scale):
    check(out)
    x = out[:, :, :216].reshape(len(out), 4, 8, 27)
    truth = y[:, None, :216].reshape(len(y), 1, 8, 27)
    char = (x.argmax(3) == truth.argmax(3))
    text = .5*((x-truth)**2).sum(3).mean(2)
    physical, expected, hits = [], [], []
    for l, r in SPANS[1:]:
        physical.append(((out[:, :, l:r-6]-y[:, None, l:r-6])**2).mean(2))
        u = out[:, :, r-6:r]
        law = y[:, None, r-6:r]
        costs = .5*(1.+(u*u).sum(2, keepdims=True))-u
        expected.append((law*costs).sum(2))
        hits.append(np.take_along_axis(law, u.argmax(2, keepdims=True), axis=2)[:, :, 0])
    raw, vote, hit = [np.stack(z, 2) for z in (physical, expected, hits)]
    loss = np.concatenate([text[:, :, None], .5*(raw/scale+vote)], 2)
    require(abs(loss-distance(out, y[:, None], scale)-noise(y)[:, None]).max() < 1.e-10,
            "Brier variance")
    return loss, dict(text=text, characters=char.mean(2), exact=char.all(2).astype(float),
                      physical=raw, brier=vote, hit=hit)


def evaluate(y, out, amount, scale):
    loss, scores = classify(out, y, scale)
    cost = np.cumsum(amount @ C, 1)
    require(amount.min() >= -1.e-11 and amount.sum(1).max() <= 1.+1.e-10
            and cost.max() <= 15.+1.e-10, "portfolio budget")
    q = 1.-loss
    net = q.sum(2)/8.+q.min(2)/2.-(FEES+cost/16.)/256.
    return net, loss, cost, scores
