"""Exact likelihood of observed suffixes without supervising unseen words in GRID."""
from functools import lru_cache
from itertools import product
from collections import defaultdict
from math import prod

import numpy as np
from scipy.special import softmax
import torch
from audience_data import dates
from ewt_data import LETTERS
from resource_opt import require
from spoken_text import WORDS

WORDS_BY_SLOT = tuple(k.split() if k else [c for c in LETTERS if c not in (" ", "w")] for k in WORDS)
DIMS = (4, 4, 25, 10)
EDGES = np.cumsum((0,)+DIMS)
SPANS = list(zip(EDGES, EDGES[1:]))


def spell(text):
    return tuple(LETTERS.index(v) for v in text)


class Grammar:
    def __init__(self):
        vocab = WORDS_BY_SLOT
        require(tuple(map(len, vocab[1:5])) == DIMS, "slots")
        self.prefixes = {}
        self.keys, self.blocks, self.index, self.lookup = [], [], [], []
        for k, first in enumerate(vocab[0]):
            sets = defaultdict(list)
            for row in product(*(range(v) for v in DIMS)):
                words = (first, *(vocab[j][u] for j, u in enumerate(row, 1)))
                message = " ".join(words)
                require(len(message) >= 16 and len(" ".join(words[:2])) >= 7, "horizon")
                target = spell(message[8:16])
                for t in dates():
                    prefix = spell(message[:t])
                    colors = self.prefixes.setdefault(prefix, (k, set()))
                    require(k == colors[0], "first token")
                    colors[1].add(row[0])
                sets[target].append(row)
            keys = sorted(sets)
            self.keys.append(np.array(keys, dtype=np.int16))
            blocks = np.zeros((len(keys), sum(DIMS)), bool)
            seq = np.full(DIMS, -1, dtype=int)
            for j, target in enumerate(keys):
                cells = sets[target]
                sizes = []
                for (a, b), labels in zip(SPANS, zip(*cells)):
                    levels = sorted(set(labels))
                    blocks[j, a+np.array(levels)] = True
                    sizes.append(len(levels))
                require(prod(sizes) == len(cells), "suffix inverse is a rectangle")
                for item in cells:
                    seq[item] = j
            require((seq >= 0).all(), "coverage")
            self.index.append({target: j for j, target in enumerate(keys)})
            self.blocks.append(blocks)
            self.lookup.append(seq)
        require([len(v) for v in self.keys] == [2800, 2800, 778, 2800], "support")
        for prefix, (k, ids) in self.prefixes.items():
            for c in ids:
                text = " ".join((vocab[0][k], vocab[1][c]))+" "
                require(len(prefix) <= len(text) and spell(text[:len(prefix)]) == prefix, "visible colors")

    def visible(self, codes):
        """One call receives exactly the indicated number of characters."""
        require(codes.shape[1] in dates(), "visible prefix")
        n = len(codes)
        first = np.zeros(n, int)
        allowed = np.zeros((n, 4), bool)
        for i, row in enumerate(codes.tolist()):
            first[i], ids = self.prefixes[tuple(row)]
            allowed[i, list(ids)] = True
        return first, allowed

    def targets(self, first, codes):
        """Teacher observes only the eight actual targets, never the command key."""
        block = np.zeros((len(first), sum(DIMS)), bool)
        for i, (k, word) in enumerate(zip(first, codes.tolist(), strict=True)):
            block[i] = self.blocks[k][self.index[k][tuple(word)]]
        return block

    def panel(self, x, y):
        values = [self.visible(x[:, :end, :27].argmax(2)) for end in dates()]
        first = values[0][0]
        require(all(np.array_equal(first, v[0]) for v in values), "first")
        allowed = np.stack([v[1] for v in values], 1)
        target = self.targets(first, y[:, :216].reshape(-1, 8, 27).argmax(2))
        require((allowed & target[:, None, :4]).any(2).all(), "visible/target agreement")
        return first, allowed, target


@lru_cache(maxsize=1)
def grammar():
    return Grammar()


def nll(z, allowed, target):
    """Negative log likelihood at every stage, using only the observed target rectangle."""
    parts = []
    for a, b in SPANS:
        logits = z[..., a:b]
        if a == 0:
            logits = logits.masked_fill(~allowed, -torch.inf)
        keep = target[:, None, a:b]
        parts.append(logits.logsumexp(-1)-logits.masked_fill(~keep, -torch.inf).logsumexp(-1))
    return sum(parts)


def factors(z, allowed):
    adjusted = np.asarray(z, float).copy()
    adjusted[..., :4] = np.where(allowed, adjusted[..., :4], -np.inf)
    return np.concatenate([softmax(adjusted[..., a:b], axis=-1) for a, b in SPANS], axis=-1)


def laws(k, p):
    """P(Y | visible input), one first-word block at a time."""
    block = grammar().blocks[k]
    result = np.ones((len(p), len(block)))
    for a, b in SPANS:
        result *= p[:, a:b] @ block[:, a:b].T
    require(result.min() >= 0. and np.max(abs(result.sum(1)-1.)) < 1.e-10, "joint")
    return result


def marginal(k, mass):
    tokens = grammar().keys[k]
    out = np.empty((len(mass), 8, 27))
    for j, labels in enumerate(tokens.T):
        for ch in range(27):
            out[:, j, ch] = mass[:, labels == ch].sum(1)
    return out


def decide(k, mass, marg):
    """Never choose a string outside the conditional grammar for the three legal actions."""
    tokens = grammar().keys[k]
    utility = np.zeros_like(mass)
    for j in range(8):
        utility += marg[:, j, tokens[:, j]]/8.
    def action(values):
        return tokens[np.where(mass > 0., values, -np.inf).argmax(1)]
    return dict(marginal=marg.argmax(2), exact=action(mass), legal=action(utility),
                mixed=action(utility+mass))
