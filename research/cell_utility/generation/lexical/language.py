"""Exact block probabilities from existing byte models. No row-level exports."""
from collections import Counter
from functools import lru_cache
from types import SimpleNamespace

import numpy as np

from ..data import require, BOS, END
from ..discount import probability as kn
from ..suffix import keys
from .records import blocks, BOUNDARIES, LIMIT

CAPACITY = 384
BACK = 6


class Text:
    def __init__(self, rows):
        self.events = np.array([i for i,r in enumerate(rows) if r.text is not None], np.int64)
        raw = [rows[i].text for i in self.events]
        self.tasks = np.array([rows[i].task for i in self.events], np.int64)
        self.size = np.array([len(b) + 1 for b in raw], np.int64)
        answer = np.empty(self.size.sum(), np.int64)
        self.parts, self.n = [], []
        start = 0
        for reply in raw:
            end = start + len(reply)
            answer[start:end] = np.frombuffer(reply, dtype=np.uint8)
            answer[end] = END
            start = end + 1
            self.n.append(len(self.parts))
            self.parts.extend(blocks(reply))
        self.raw = keys(SimpleNamespace(answer=answer, size=self.size))
        self.n = np.diff(np.r_[self.n,len(self.parts)])
        self.length = np.fromiter(map(len, self.parts), np.int64)
        self.start = self.length.cumsum()-self.length
        self.message = np.repeat(np.arange(len(raw)), self.n)
        self.offset = np.arange(len(self.parts)) - np.repeat(self.n.cumsum()-self.n, self.n)
        require(start == self.length.sum() and np.all(np.add.reduceat(
            self.length, np.flatnonzero(self.offset==0)) == self.size), "word boundaries")
        self.frequency = Counter(self.parts)
        self.vocab = sorted(self.frequency, key=lambda w: (-self.frequency[w], w))[:CAPACITY]

    def tokens(self, vocab):
        index = {w:j for j,w in enumerate(vocab)}
        unk = len(vocab)
        token = np.fromiter((index.get(w,unk) for w in self.parts), np.int64)
        context = np.empty((len(token),BACK), np.int64)
        for j in range(1,BACK+1):
            context[:,-j] = np.where(self.offset >= j, np.roll(token,j), unk + 1)
        return token, context


def fit(keys):
    return kn.build(kn.levels(np.unique(keys, return_counts=True)))


def crossfit(text):
    folds = text.tasks % 4
    group = np.repeat(folds, text.size)
    out = np.empty(len(group), np.float64)
    for k in range(4):
        held = group == k
        require(held.any() and not held.all(), "empty KN fold")
        table = fit(text.raw[~held])
        q,inv = np.unique(text.raw[held], return_inverse=True)
        out[held] = kn.evaluate(table,q,.9)[1][inv.ravel()]
    require(np.isfinite(out).all() and np.all((out>0)&(out<=1)), "KN training distribution")
    return np.add.reduceat(np.log(out),text.start)


def rates(table, text, all_scores):
    q,inv = np.unique(text.raw, return_inverse=True)
    for d in ((.75,.9) if all_scores else (.9,)):
        for j,p in enumerate(kn.evaluate(table,q,d)):
            if not all_scores and j == 0:
                continue
            require(np.isfinite(p).all() and np.all((p>0)&(p<=1)), "KN test distribution")
            yield "kn"+str(round(100*d))+("_half" if j else ""), np.add.reduceat(
                np.log(p)[inv.ravel()], text.start)


def mix(logkn, q, gate):
    """The escape path can also emit known blocks."""
    direct = np.log(q, out=np.full_like(q,-np.inf,dtype=float), where=q>0)
    return np.logaddexp(direct, np.log(gate)+logkn)


def kernel(table):
    @lru_cache(maxsize=4096)
    def probabilities(history):
        prefix = 0
        for symbol in ((BOS,)*5+history)[-5:]:
            prefix = (prefix<<9) | symbol
        return kn.evaluate(table, (prefix<<9)+np.arange(END+1), .9)[1]
    return probabilities


def opening(vocab, mass, kernel, limit=LIMIT):
    """Greedy first block from model probabilities only, with no reference input."""
    stack = list(zip(vocab, mass[:-1], strict=True))
    weight, path = mass[-1], ()
    while True:
        p = kernel(path)
        branches = p * weight
        n = len(path)
        for w,v in stack:
            branches[w[n]] += v
        symbol = int(np.argmax(branches))
        path += (symbol,)
        if symbol in BOUNDARIES or len(path)==limit:
            return path
        weight *= p[symbol]
        stack = [(w,v) for w,v in stack if w[n]==symbol]


def counts(train, test, logkn):
    """Rebuild each order separately to bound memory, with exact rare histories."""
    answer = logkn.copy()
    def pairs(text, j):
        for i,word in enumerate(text.parts):
            n = min(j,int(text.offset[i]))
            context = (None,)*(j-n) + tuple(text.parts[i-n:i])
            yield context, word
    for j in range(BACK+1):
        freq, mass = Counter(), Counter()
        for context,word in pairs(train,j):
            freq[context,word] += 1
            mass[context] += 1
        for i,(context,word) in enumerate(pairs(test,j)):
            denom = mass[context]
            if denom:
                hit = freq[context,word]
                answer[i] = np.logaddexp(np.log(hit) if hit else -np.inf,
                                          np.log(8.)+answer[i])-np.log(denom+8)
    return answer
