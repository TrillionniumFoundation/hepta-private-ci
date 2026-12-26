"""Cache a finite nonlinear dictionary, then perform exact single-column swaps."""
import hashlib

import numpy as np

import hybrid as h
from . import g1


def normalize(x, b):
    rms = np.sqrt(np.mean((x @ b)**2, axis=0))
    return b / np.maximum(rms, 1e-8)


def dictionary(x, y, seed):
    rng, initial, _ = g1.init(x, y, seed)
    h0 = h.hidden(x, initial)
    residual = y - h0 @ h.readout(h0, y)
    n, k = y.shape
    pairs = np.triu_indices(k, 1)
    contrast = np.eye(k)[pairs[0]].T - np.eye(k)[pairs[1]].T
    ranks = np.column_stack([g1.tails(r, max(1, n//10)) for r in
                             np.column_stack((residual, residual @ contrast)).T])
    partitions = rng.choice([-1., 1.], (k, h.WIDTH))
    target = np.column_stack((y-y.mean(axis=0), y @ contrast, ranks, y @ partitions))
    b = np.linalg.solve(x.T @ x + h.RIDGE*np.eye(x.shape[1]), x.T @ np.arctanh(.8*target))
    basis = normalize(x, b)
    # The last 48 class partitions have a signed counterpart around each initial column.
    codes = basis[:, -h.WIDTH:]
    random = rng.normal(size=initial.shape)/np.sqrt(len(initial))
    all_columns = np.column_stack((initial, random, .7*basis, 2.*basis,
                                   initial+.65*codes, initial-.65*codes))
    if all_columns.shape[1] > 512:
        raise ValueError("dictionary capacity")
    return all_columns


class Catalog:
    def __init__(self, x, y, bank):
        self.bank = bank
        self.features = h.hidden(x, bank)
        self.gram = self.features.T @ self.features + h.RIDGE*np.eye(self.features.shape[1])
        self.rhs = self.features.T @ y
        self.penalty = h.RIDGE*np.sum(bank*bank, axis=0)
        self.active = np.r_[np.arange(h.WIDTH), bank.shape[1]]
        self.swaps = 0

    def swap(self, index):
        old = self.active[index]
        keep = np.delete(self.active, index)
        cross = self.gram[keep, :-1]
        coeff = np.linalg.solve(self.gram[np.ix_(keep, keep)], cross)
        denom = self.gram.diagonal()[:-1] - np.einsum("ij,ij->j", cross, coeff)
        numer = self.rhs[:-1] - coeff.T @ self.rhs[keep]
        # Occupied columns are in the retained block itself, so their own
        # Schur complement is zero. They are ineligible, not alternative units.
        denom[keep[:-1]] = np.inf
        eligible = np.ones(len(denom), dtype=bool)
        eligible[keep[:-1]] = False
        if not np.isfinite(denom[eligible]).all() or np.min(denom) <= 0.:
            raise ArithmeticError("Schur complement")
        scores = np.einsum("ij,ij->i", numer, numer)/denom - self.penalty
        scores[keep[:-1]] = -np.inf
        best = int(np.argmax(scores))
        if scores[best] > scores[old]+1e-10:
            self.active[index] = best
            self.swaps += 1

    def model(self):
        return self.bank[:, self.active[:-1]], self.features[:, self.active]

    def nbytes(self):
        return sum(x.nbytes for x in (self.bank, self.features, self.gram, self.rhs,
                                      self.penalty, self.active))


def train(data, seed, checkpoints=h.CHECKPOINTS, inspector=h.inspect):
    x, y, dev, truth = data
    library = Catalog(x, y, dictionary(x, y, seed))
    previous = np.inf
    for step in range(max(checkpoints)+1):
        if step:
            library.swap((step-1) % h.WIDTH)
        if step in checkpoints:
            b, active = library.model()
            w = h.readout(active, y)
            scores = inspector(active, y, b, w, dev, truth)
            if scores["fit"] > previous+1e-11:
                raise ArithmeticError("profiled loss increased")
            previous = scores["fit"]
            yield dict(step=step, **scores)
    count = library.bank.shape[1]
    yield dict(swaps=library.swaps, columns=count, new_comparisons=(count-h.WIDTH)*max(checkpoints),
               retained_bytes=library.nbytes(), hidden_bp=0, output_bp=0,
               state=hashlib.sha256(b.tobytes()+w.tobytes()).hexdigest())
