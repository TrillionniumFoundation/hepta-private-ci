"""Two hard, finite-bit hidden layers trained against terminal labels."""
from dataclasses import dataclass
from pathlib import Path
import sys

import numpy as np
from scipy.special import logit

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'direct_bias'))
from study import ridge, table

FEATURE_SCALE = 4096
WEIGHT_SCALE = 256
BOUND = 2 * WEIGHT_SCALE
WIDTH1, WIDTH2 = 8, 6


@dataclass
class Lookup:
    cuts: np.ndarray
    centers: np.ndarray
    values: np.ndarray

    def codes(self, z):
        return np.searchsorted(self.cuts, z, side='right')

    def surrogate(self, z):
        pos = z / (FEATURE_SCALE * WEIGHT_SCALE)
        slopes = np.diff(self.values / FEATURE_SCALE, axis=0) / np.diff(self.centers)[:, None]
        segment = np.clip(np.searchsorted(self.centers, pos) - 1, 0, len(slopes) - 1)
        active = (pos > self.centers[0]) & (pos < self.centers[-1])
        return slopes[segment] * active[..., None]


def lookup(name):
    if name == 'native':
        cut, center, values = table()
    elif name == 'plain':
        u = (np.arange(4) + 0.5) / 4
        cut, center = logit(np.arange(1, 4) / 4), logit(u)
        values = np.column_stack([u**2, -(2 * u - u**2)])
    else:
        raise ValueError(name)
    return Lookup(np.ceil(cut * FEATURE_SCALE * WEIGHT_SCALE).astype(np.int64), center,
                  np.rint(values * FEATURE_SCALE).astype(np.int64))


def with_bias(x):
    return np.column_stack([x, np.full(len(x), FEATURE_SCALE, dtype=np.int64)])


def normalized(x, mean, scale):
    return with_bias(np.rint((x - mean) / scale * FEATURE_SCALE).astype(np.int64))


def initialize(seed):
    rng = np.random.default_rng(seed)
    def layer(n_in, n_out):
        weight = rng.normal(size=(n_in, n_out))
        weight /= np.linalg.norm(weight, axis=0)
        return np.vstack([np.rint(WEIGHT_SCALE * weight).astype(np.int64), np.zeros(n_out, dtype=np.int64)])
    return layer(16, WIDTH1), layer(2 * WIDTH1, WIDTH2)


def forward(x, w1, w2, t):
    z1 = x @ w1
    h1 = with_bias(t.values[t.codes(z1)].reshape(len(x), -1))
    z2 = h1 @ w2
    h2 = t.values[t.codes(z2)].reshape(len(x), -1) / FEATURE_SCALE
    return z1, h1, z2, h2


def choose_grid(offset, slope, costs, cuts, prior, bound=BOUND):
    """Each signed row changes at its first eligible *grid* index, including isolated points."""
    delta = np.diff(costs, axis=1)
    jumps = np.zeros(2 * bound + 1, dtype=np.float64)
    for positive in (False, True):
        mask = slope > 0 if positive else slope < 0
        if not np.any(mask):
            continue
        x, a = slope[mask, None], offset[mask, None]
        if positive:
            # First integer k with a+x*k >= cut. Negative floor implements signed ceiling.
            k = -((a - cuts) // x)
            change = delta[mask]
        else:
            # First integer k AFTER the last equality. At equality this row is still in the upper bin.
            k = (a - cuts) // (-x) + 1
            change = -delta[mask]
        take = (k > -bound) & (k <= bound)
        jumps += np.bincount(k[take] + bound, weights=change[take], minlength=len(jumps))
    relative = np.cumsum(jumps)
    minimum = relative.min()
    # Costs differ from the absolute objective by a constant. Protect tied states from roundoff.
    slack = 2e-12 * (1 + np.max(np.abs(relative)))
    choices = np.flatnonzero(relative <= minimum + slack) - bound
    return int(choices[np.argmin(np.abs(choices - prior))])


def layer1_costs(z2_other, pair, t, coef, bias, target):
    costs = np.empty((len(target), len(t.values)))
    for code, values in enumerate(t.values):
        z2 = z2_other + values @ pair
        embedding = t.values[t.codes(z2)].reshape(len(target), -1) / FEATURE_SCALE
        scores = embedding @ coef + bias
        costs[:, code] = np.square(scores - target).sum(axis=1)
    return costs


def layer2_costs(pred_other, head_pair, t, target):
    code_score = (t.values / FEATURE_SCALE) @ head_pair
    return np.column_stack([np.square(pred_other + v - target).sum(axis=1) for v in code_score])


def update_unit(z, x, w, cuts, costs, order):
    for k in order:
        offset = z - x[:, k] * w[k]
        w[k] = choose_grid(offset, x[:, k], costs, cuts, w[k])
        z = offset + x[:, k] * w[k]
    return z


def direct_sweep(x, target, w1, w2, t, head, order):
    coef, bias = head
    z1, h1, z2, _ = forward(x, w1, w2, t)
    for j in order.permutation(w1.shape[1]):
        columns = slice(2*j, 2*j+2)
        pair = w2[columns]
        other = z2 - h1[:, columns] @ pair
        costs = layer1_costs(other, pair, t, coef, bias, target)
        z1[:, j] = update_unit(z1[:, j], x, w1[:, j], t.cuts, costs, order.permutation(x.shape[1]))
        h1[:, columns] = t.values[t.codes(z1[:, j])]
        z2 = other + h1[:, columns] @ pair
    h2 = t.values[t.codes(z2)].reshape(len(x), -1) / FEATURE_SCALE
    pred = h2 @ coef + bias
    for j in order.permutation(w2.shape[1]):
        columns = slice(2*j, 2*j+2)
        pair = coef[columns]
        other = pred - h2[:, columns] @ pair
        costs = layer2_costs(other, pair, t, target)
        z2[:, j] = update_unit(z2[:, j], h1, w2[:, j], t.cuts, costs, order.permutation(h1.shape[1]))
        h2[:, columns] = t.values[t.codes(z2[:, j])] / FEATURE_SCALE
        pred = other + h2[:, columns] @ pair


def ste_gradients(x, target, w2, t, cache, head):
    z1, h1, z2, h2 = cache
    coef, bias = head
    error = 2 * (h2 @ coef + bias - target) / len(x)
    back2 = (error @ coef.T).reshape(len(x), w2.shape[1], 2)
    dz2 = np.sum(back2 * t.surrogate(z2), axis=2)
    back1 = (dz2 @ (w2[:-1].T / WEIGHT_SCALE)).reshape(len(x), -1, 2)
    dz1 = np.sum(back1 * t.surrogate(z1), axis=2)
    return (x.T @ dz1) / FEATURE_SCALE, (h1.T @ dz2) / FEATURE_SCALE


class Adam:
    def __init__(self, weights):
        self.latent = [w / WEIGHT_SCALE for w in weights]
        self.first = [np.zeros_like(w) for w in self.latent]
        self.second = [np.zeros_like(w) for w in self.latent]
        self.step = 0

    def update(self, weights, grads):
        self.step += 1
        for latent, first, second, w, grad in zip(self.latent, self.first, self.second, weights, grads):
            first *= .9
            first += .1 * grad
            second *= .999
            second += .001 * grad**2
            m = first / (1 - .9**self.step)
            v = second / (1 - .999**self.step)
            np.clip(latent - .015 * m / (np.sqrt(v) + 1e-8), -2, 2, out=latent)
            w[:] = np.rint(WEIGHT_SCALE * latent).astype(np.int64)
