"""Finite three-cut classes on the declared synthetic input cube."""
from functools import lru_cache
from itertools import combinations, product
import struct
from typing import NamedTuple

import numpy as np

from ...tree import members
from ..model import direct
from .....codec import HEADER

REP, TABLE, MIX = 0, 1, 2
KINDS = ("representative", "table", "mixed")


class Head(NamedTuple):
    cuts: tuple
    coefficients: tuple

    def predict(self, x):
        flags = (1 if (x & m).bit_count() >= j else -1 for m, j in self.cuts)
        return int(sum(a*b for a, b in zip(flags, self.coefficients[:3]))
                   + self.coefficients[3] > 0)

    def encode(self):
        first = [8192*((m >> i) & 1) for i in range(6) for m, _ in self.cuts]
        first.extend(4096*(1-2*j) for _, j in self.cuts)
        last = [16*x for x in self.coefficients]
        last[-1] -= 1
        return HEADER.pack(b"HMCELL3\0", 1, 6, 3, 1, 4096, 25)+struct.pack("<25h", *first, *last)


def table(mask, outputs):
    changes = [outputs[j]-outputs[j-1] for j in (1, 2, 3)]
    return Head(tuple((mask, j) for j in (1, 2, 3)),
                tuple(changes+[outputs[0]+outputs[3]-1]))


def unate(bits):
    for j in (1, 2, 4):
        steps = {((bits >> (x+j)) & 1)-((bits >> x) & 1) for x in range(8) if not x & j}
        if 1 in steps and -1 in steps:
            return False
    return True


def affine():
    """Every threshold function is unate. For three bits the converse is witnessed here."""
    found = {}
    for w in product(range(-2, 3), repeat=3):
        for bias in range(-4, 5):
            truth = 0
            for x in range(8):
                z = bias+sum(a*(1 if x & (1 << j) else -1) for j, a in enumerate(w))
                truth |= int(z > 0) << x
            coeff = w+(bias,)
            rank = sum(map(abs, coeff)), coeff
            if truth not in found or rank < found[truth]:
                found[truth] = rank
    if set(found) != {bits for bits in range(256) if unate(bits)}:
        raise ValueError("missing affine readout")
    return {key: found[key][1] for key in sorted(found)}


class Catalogue:
    """Bit x of a column represents a head; index is (sorted cuts, affine function)."""
    def __init__(self, n):
        self.cuts = [(m, j) for m in range(1 << n) if m.bit_count() == 3 for j in (1, 2, 3)]
        self.triples = list(combinations(range(len(self.cuts)), 3))
        array = np.asarray(self.triples, dtype=np.uint8)
        functions = affine()
        self.outputs = list(functions.values())
        self.count = len(self.triples)*len(functions)
        self.all = (1 << self.count)-1
        lookup = np.asarray([[(b >> i) & 1 for b in functions] for i in range(8)], dtype=np.uint8)
        self.columns = []
        for x in range(1 << n):
            y = np.fromiter(((x & m).bit_count() >= j for m, j in self.cuts), dtype=np.uint8)
            u, v, w = y[array.T]
            values = lookup[u+2*v+4*w]
            packed = np.packbits(values, bitorder="little").tobytes()
            self.columns.append(int.from_bytes(packed, "little"))

    def head(self, index):
        row, col = divmod(index, len(self.outputs))
        return Head(tuple(self.cuts[i] for i in self.triples[row]), self.outputs[col])

    def improve(self, support, expected, prices, ceiling):
        """Minimize weighted mistakes subject to mandatory support. Prefer match first."""
        remaining = self.all
        for x in members(support):
            c = self.columns[x]
            remaining &= c if (expected >> x) & 1 else ~c
            if not remaining:
                return ceiling, None
        ranked = sorted(((x, w) for x, w in prices if w), key=lambda k: (-k[1], k[0]))
        best, index = ceiling, None

        def visit(i, mask, errors):
            nonlocal best, index
            if errors >= best or not mask:
                return
            if i == len(ranked):
                best = errors
                index = (mask & -mask).bit_length()-1
                return
            x, price = ranked[i]
            c = self.columns[x]
            yes = mask & (c if (expected >> x) & 1 else ~c)
            visit(i+1, yes, errors)
            if errors+price < best:
                visit(i+1, mask ^ yes, errors+price)

        visit(0, remaining, 0)
        return best, (self.head(index) if index is not None else None)


class Registry:
    def __init__(self, solver):
        self.n = solver.n
        self.targets = tuple(solver.targets)
        self.test = sum(1 << x for x in self.targets)
        self.heads = [table(m, t) for m in range(1 << self.n) if m.bit_count() == 3
                      for t in product(range(2), repeat=4)]
        lookup = {head: i for i, head in enumerate(self.heads)}
        self.row = [lookup[table(*direct(c))] for c in solver.hypotheses]
        self.truth = [sum(head.predict(x) << x for x in range(1 << self.n))
                      for head in self.heads]
        self.columns = [(x, sum(((self.truth[c] >> x) & 1) << i for i, c in enumerate(self.row)))
                        for x in self.targets]
        # A coordinate is at most 120*41 < 65536. Packed sums have no carries.
        self.distance = [sum(((self.test & (self.truth[i] ^ other)).bit_count()) << (16*j)
                             for j, other in enumerate(self.truth)) for i in self.row]
        self.catalogue = None
        self.risk = lru_cache(maxsize=8192)(self._risk)

    def _risk(self, state):
        value = sum(self.distance[i] for i in members(state))
        return struct.unpack(f"<{len(self.heads)}H", value.to_bytes(2*len(self.heads), "little"))

    def votes(self, state):
        size = state.bit_count()
        values = [(x, 2*(mask & state).bit_count()-size) for x, mask in self.columns]
        decision = sum(1 << x for x, d in values if d > 0)
        loss = sum((size-abs(d))//2 for x, d in values)
        return decision, loss, [(x, abs(d)) for x, d in values]

    def lower(self, state, model):
        if model == MIX:
            return self.votes(state)[1]
        values = self.risk(state)
        return min(values[self.row[i]] for i in members(state)) if model == REP else min(values)

    def choose(self, state, support, model, strict=False):
        """Use no deployment outcome. Strict mode only checks hard-tie realizability."""
        candidates = [self.row[i] for i in members(state)]
        shared = self.truth[candidates[0]] & support
        bits, loss, penalties = self.votes(state)
        expected = shared | bits
        required = support | (self.test if strict else 0)
        risk = self.risk(state)
        best = None
        for kind, rows in ((REP, candidates), (TABLE, range(len(self.heads)))):
            if model < kind:
                break
            for j in rows:
                if required & (self.truth[j] ^ expected):
                    continue
                if best is None or risk[j] < best[0]:
                    best = risk[j], self.heads[j], kind
                    if risk[j] == loss:
                        return best
        if model == MIX:
            if self.catalogue is None:
                raise ValueError("build mixed catalogue")
            cap = 1 if strict else best[0]-loss
            extra, head = self.catalogue.improve(required, expected, [] if strict else penalties, cap)
            if head is not None:
                best = loss+extra, head, MIX
        return best
