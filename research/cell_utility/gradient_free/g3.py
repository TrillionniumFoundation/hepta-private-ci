"""Refresh a dictionary of discrete hidden targets once per complete sweep."""
import hashlib

import numpy as np

import hybrid as h
from . import g1, g2

VARIANTS = ("A", "B", "C")


def codebook(y, z, variant, scores=None):
    """Use activations to assign classes to each unit, never the outgoing weights."""
    means = (y.T @ z) / np.maximum(y.sum(axis=0)[:, None], 1.)
    codes = []
    if variant in ("A", "C"):
        # Five absolute activation bins, split by the sign of that class's centroid.
        codes.append(.28 * np.rint(2*z) + .38 * (y @ np.sign(means)))
    if variant in ("B", "C"):
        high, low = means.argmax(axis=0), means.argmin(axis=0)
        error = y - scores
        pair = error[:, high] - error[:, low]
        codes.append(.8*np.column_stack([g1.tails(a, max(len(a)//8, 1)) for a in pair.T]))
    if not codes:
        raise ValueError("unknown variant")
    return codes


def dictionary(x, y, b, gram, rng, sweep, variant):
    hidden = h.hidden(x, b)
    scores = hidden @ h.readout(hidden, y) if variant != "A" else None
    codes = codebook(y, hidden[:, :-1], variant, scores)
    regress = np.linalg.solve(gram, x.T @ np.arctanh(np.column_stack(codes)))
    random = rng.normal(size=b.shape)
    random *= (.5 / np.sqrt(sweep+1)) / np.linalg.norm(random, axis=0)
    blocks = [b, b+random, b-random]
    if variant in ("A", "C"):
        direct = regress[:, :h.WIDTH]
        delta = g2.normalize(x, direct-b)
        blocks.extend((direct, b+.4*delta, b-.4*delta))
    if variant in ("B", "C"):
        delta = g2.normalize(x, regress[:, -h.WIDTH:])
        blocks.extend((b+.25*delta, b-.25*delta, b+.6*delta, b-.6*delta))
    bank = np.column_stack(blocks)
    if bank.shape[1] > 512:
        raise ValueError("dictionary capacity")
    return bank


def train(data, seed, variant, checkpoints=h.CHECKPOINTS):
    x, y, dev, truth = data
    rng, b, _ = g1.init(x, y, seed)
    gram = x.T @ x + h.RIDGE*np.eye(x.shape[1])
    previous = np.inf
    library = None
    sizes, swaps = [], []
    comparisons, retained = 0, 0
    for step in range(max(checkpoints)+1):
        if step:
            sweep, index = divmod(step-1, h.WIDTH)
            if not index:
                if library is not None:
                    b, _ = library.model()
                    library = None
                library = g2.Catalog(x, y, dictionary(x, y, b, gram, rng, sweep, variant))
                sizes.append(library.bank.shape[1])
                swaps.append(0)
                retained = max(retained, library.nbytes())
            library.swap(index)
            swaps[-1] = library.swaps
            comparisons += sizes[-1]-h.WIDTH
        if step in checkpoints:
            b, active = library.model() if library else (b, h.hidden(x, b))
            w = h.readout(active, y)
            scores = h.inspect(active, y, b, w, dev, truth)
            if scores["fit"] > previous+1e-11:
                raise ArithmeticError("profiled loss increased")
            previous = scores["fit"]
            yield dict(step=step, **scores)
    yield dict(swaps=swaps, columns=sizes, new_comparisons=comparisons,
               retained_bytes=retained, hidden_bp=0, output_bp=0,
               state=hashlib.sha256(b.tobytes()+w.tobytes()).hexdigest())
