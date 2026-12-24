"""Analytic class-conditional proposals with rank-one add/drop exchanges."""
import hashlib

import numpy as np

import hybrid as h
from . import g1

VARIANTS = ("P", "S", "U")


def regions(rows, rng):
    """Bisect each class twice with deterministic seeded two-means."""
    parts = [rows]
    for _ in range(2):
        children = []
        for part in parts:
            if len(part) < 2:
                continue
            first = part[rng.integers(len(part))]
            second = part[np.sum((part-first)**2, axis=1).argmax()]
            for _ in range(5):
                mask = (part-.5*(first+second)) @ (first-second) >= 0.
                if np.all(mask) or not np.any(mask):
                    break
                left, right = part[mask], part[~mask]
                first, second = left.mean(axis=0), right.mean(axis=0)
            if mask.any() and not mask.all():
                children.extend((left, right))
        parts = children
        yield from children


def moments(rows):
    return len(rows), rows.sum(axis=0), rows.T @ rows


def discriminant(left, right):
    """Regularized pooled within-group scatter and a midpoint intercept."""
    a, u, uu = left
    b, v, vv = right
    first, second = u/a, v/b
    scatter = .5*(uu/a-np.outer(first, first)+vv/b-np.outer(second, second))
    diff = first-second
    normal = np.linalg.solve(scatter+.02*np.eye(len(diff)), diff)
    normal /= max(.5*(diff @ normal), 1e-8)
    return np.r_[normal, -.5*((first+second) @ normal)]


def dictionary(x, y, seed, variant):
    if variant not in VARIANTS:
        raise ValueError("unknown variant")
    rng, initial, _ = g1.init(x, y, seed)
    inputs, classes = x[:, :-1], y.argmax(axis=1)
    full = moments(inputs)
    groups = [inputs[classes == j] for j in np.unique(classes)]
    if len(groups) < 2:
        raise ValueError("need at least two classes")
    stats = [moments(g) for g in groups]
    directions = []
    if variant in ("P", "U"):
        directions.extend(discriminant(stats[i], stats[j]) for i, j in
                          zip(*np.triu_indices(len(stats), 1), strict=True))
    if variant in ("S", "U"):
        for group, own in zip(groups, stats, strict=True):
            # All other labels are negatives. Omitted siblings are neither sign.
            rest = tuple(a-b for a, b in zip(full, own, strict=True))
            directions.append(discriminant(own, rest))
            directions.extend(discriminant(moments(block), rest) for block in regions(group, rng))
    basis = np.column_stack(directions)
    bank = np.column_stack((initial, .75*basis, 1.8*basis, 4.*basis))
    if bank.shape[1] > 512 or not np.isfinite(bank).all():
        raise ValueError("dictionary outside capacity")
    return bank


class Exchange:
    """Exact score of every eligible one-for-one exchange in a fixed bank."""

    def __init__(self, x, y, bank):
        self.bank = bank
        self.hidden = h.hidden(x, bank)
        self.gram = self.hidden.T @ self.hidden
        self.gram.flat[::len(self.gram)+1] += h.RIDGE
        self.rhs = self.hidden.T @ y
        self.y2 = float(np.sum(y*y))
        self.cost = h.RIDGE*np.sum(bank*bank, axis=0)
        self.active = np.r_[np.arange(h.WIDTH), bank.shape[1]]
        self.idle = np.arange(h.WIDTH, bank.shape[1])
        self.swaps = self.scored = 0
        self.stopped = False
        self.reset()

    def reset(self):
        a = self.gram[np.ix_(self.active, self.active)]
        self.inv = np.linalg.solve(a, np.eye(len(a)))

    def model(self):
        return self.bank[:, self.active[:-1]], self.hidden[:, self.active]

    def objective(self):
        rhs = self.rhs[self.active]
        return self.y2 - np.sum(rhs*(self.inv @ rhs)) + np.sum(self.cost[self.active[:-1]])

    def gains(self):
        # Never project the response back to an input parameter. These are the
        # block normal equations on already generated candidate activations.
        cross = self.gram[np.ix_(self.active, self.idle)]
        coeff = self.inv @ cross
        s = self.gram.diagonal()[self.idle] - np.einsum("ij,ij->j", cross, coeff)
        if not np.isfinite(s).all() or s.min() <= 0:
            raise ArithmeticError("invalid addition pivot")
        weights = self.inv @ self.rhs[self.active]
        q = self.rhs[self.idle] - cross.T @ weights
        q2 = np.einsum("ij,ij->i", q, q)
        increase = q2/s - self.cost[self.idle]
        w, a = weights[:-1], coeff[:-1]
        ratio = a/s
        numer = (np.einsum("ij,ij->i", w, w)[:, None]
                 + ratio*(ratio*q2 - 2.*(w @ q.T)))
        denom = self.inv.diagonal()[:-1, None] + a*ratio
        gains = increase + self.cost[self.active[:-1], None] - numer/denom
        if not np.isfinite(gains).all() or denom.min() <= 0:
            raise ArithmeticError("invalid deletion pivot")
        return gains, coeff, s

    def step(self):
        if self.stopped:
            return 0.
        gains, coeff, s = self.gains()
        self.scored += gains.size
        i, j = np.unravel_index(gains.argmax(), gains.shape)
        gain = float(gains[i, j])
        if gain <= 1e-10:
            self.stopped = True
            return 0.
        # In the augmented inverse, swap the new column into the old slot
        # before deleting the old one. The intercept never moves.
        v = np.r_[coeff[:, j], -1.]
        updated = np.outer(v, v)/s[j]
        updated[:-1, :-1] += self.inv
        keep = np.arange(len(self.active))
        keep[i] = len(keep)
        off = updated[keep, i]
        self.inv = updated[np.ix_(keep, keep)] - np.outer(off, off)/updated[i, i]
        self.active[i], self.idle[j] = self.idle[j], self.active[i]
        self.swaps += 1
        return gain

    def nbytes(self):
        return sum(a.nbytes for a in (self.bank, self.hidden, self.gram, self.rhs, self.cost,
                                      self.active, self.idle, self.inv))


def train(data, seed, variant, checkpoints=h.CHECKPOINTS):
    x, y, dev, truth = data
    library = Exchange(x, y, dictionary(x, y, seed, variant))
    previous, error = np.inf, 0.
    predicted = library.objective()
    for step in range(max(checkpoints)+1):
        if step:
            predicted -= library.step()
        if step in checkpoints:
            b, active = library.model()
            w = h.readout(active, y)
            scores = h.inspect(active, y, b, w, dev, truth)
            expected = scores["fit"] * (2*len(x))
            drift = max(abs(predicted-expected), abs(library.objective()-expected))/(2*len(x))
            if drift > 1e-10 or scores["fit"] > previous+1e-11:
                raise ArithmeticError("profile loss increase or cache drift")
            previous, error = scores["fit"], max(error, drift)
            library.reset()
            yield dict(step=step, **scores)
    yield dict(swaps=library.swaps, columns=len(library.cost), exchanges_scored=library.scored,
               retained_bytes=library.nbytes(), hidden_bp=0, output_bp=0,
               stalled=library.stopped, max_drift=error,
               state=hashlib.sha256(b.tobytes()+w.tobytes()).hexdigest())
