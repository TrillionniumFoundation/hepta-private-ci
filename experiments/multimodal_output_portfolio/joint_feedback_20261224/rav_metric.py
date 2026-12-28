"""Assess only ordered letters and three physical predictions, on one external scoring clock."""
import numpy as np
from scipy.special import logsumexp
from audience_utility import SPANS
from av_opt import ETA
from dates_opt import FEES
from debit import PRICES, UNIT
from nested_game import coefficients
from resource_opt import require


def measure(out, receipt, target, scale):
    x = out[:, :, :216].reshape(len(out), 4, 8, 27)
    truth = target[:, None, :216].reshape(len(out), 1, 8, 27)
    text = .5*((x-truth)**2).sum(3).mean(2)
    hit = x.argmax(3) == truth.argmax(3)
    physical = []
    start = 216
    for l, r in SPANS[1:]:
        last = start+r-l-6
        physical.append(((out[:, :, l:r-6]-target[:, None, start:last])**2).mean(2))
        start = last
    require(start == target.shape[1] == 360, "physical targets")
    err = np.stack(physical, 2)
    loss = np.concatenate((text[:, :, None], err/scale), 2)
    q = receipt[:, :, :4]
    prod = (q @ PRICES).cumsum(1)
    due = 16*UNIT-prod-(FEES*UNIT).astype(np.int64)
    require(np.array_equal(receipt[:, :, 4], due) and due.min() >= 0 and q.min() >= 0 and
            q.sum(1).max() <= UNIT, "receipt")
    amount = prod/(16.*UNIT)
    net = 1.-loss.sum(2)/8.-loss.max(2)/2.-(amount+FEES)/256.
    require(np.isfinite(net).all(), "paid value")
    return dict(value=net, text=text, exact=hit.all(-1).astype(float), characters=hit.mean(-1),
                frame=err[:, :, 0], energy=err[:, :, 1], motion=err[:, :, 2],
                production=amount, observation=FEES[None]+np.zeros_like(amount))


def certainty(history, w, value, adaptive=True):
    """Deadline payoff [record, seed, date], averaging seeds within each terminal lottery."""
    require(value.shape[0] == len(w) and value.shape[2] == 4 and history.shape == (len(w), 4)
            and abs(w.sum()-1.) < 1.e-10 and w.min() > 0. and np.isfinite(value).all(), "panel")
    rate = coefficients(adaptive)
    parent = np.full(len(w), -np.inf)
    mass = None
    for t in reversed(range(4)):
        current = np.bincount(history[:, t], w, minlength=2**(t+1))
        scores = np.full(len(current), -np.inf)
        for j in np.flatnonzero(current):
            choose = history[:, t] == j
            r = rate[t][j]
            weight = w[choose]/current[j]/value.shape[1]
            now = logsumexp(-r*value[choose, :, t]+np.log(weight[:, None]))
            if t == 3:
                scores[j] = now
            else:
                children = np.arange(2*j, 2*j+2)
                children = children[mass[children] > 0]
                require(abs(mass[children].sum()-current[j]) < 1.e-10, "mass")
                future = logsumexp(np.log(mass[children]/current[j])+r/rate[t+1][children]*parent[children])
                scores[j] = np.logaddexp(now, np.log(3-t)+future)-np.log(4-t)
        parent, mass = scores, current
    live = np.flatnonzero(mass)
    return -float(logsumexp(np.log(mass[live])+ETA/rate[0][live]*parent[live]))/ETA


def evaluate(hist, w, ids, samples, end):
    """The action path freezes, even though the separate evaluator observes later time windows."""
    when = np.minimum(end[:, None], np.arange(4))
    outcome = lambda k: np.stack([np.take_along_axis(r[k], when, axis=1) for r in samples], 1)
    stats = {k: float(w @ outcome(k).mean((1, 2))) for k in samples[0]}
    value = outcome("value")
    player = []
    for actor in np.unique(ids):
        pick = ids == actor
        player.append(certainty(hist[pick], w[pick]/w[pick].sum(), value[pick]))
    return dict(**stats, ce=certainty(hist, w, value), saved=float(1.5-w @ when.mean(1)),
                windows=float(w @ np.array([4, 5, 6, 8])[when].mean(1))), np.array(player)
