"""Compile whole-phrase lookup edits and DCT readouts without input data."""
from hashlib import sha256
import math
import re

import numpy as np

from .lexicon import EDITS, SEED
from ..renewal_evidence_20261228.runtime import config_for, scan
from ..renewal_evidence_20261228.spectral import columns
from ..renewal_evidence_20261228.program import AMPLITUDE, FAST, SLOW, CONTRAST


def tokens(text):
    return re.findall('[a-z0-9]+', text.casefold())


def compile_field():
    # Sparse writes persist across prefixes, including all collisions.
    data = [(0, i, ('seed', terms, '', '')) for i, terms in enumerate(SEED)]
    data.extend((i, c, r) for i, (c, r) in enumerate(EDITS, 1))
    event = {}
    for step, col, (_, strong, weak, competing) in data:
        for terms, a in [(strong, 1.), (weak, .5), (competing, -3.)]:
            for text in filter(None, terms.split('|')):
                term = ' '.join(tokens(text))
                key = (term, col, step)
                if key in event:
                    raise ValueError(key)
                event[key] = a
    vocab = sorted({k[0] for k in event})
    index = {v:i for i, v in enumerate(vocab)}
    d = np.zeros((len(EDITS)+1, len(vocab), 4), '<f4')
    for (term, c, step), a in event.items():
        d[step, index[term], c] = a
    return vocab, d


def project(size):
    d = config_for(size).width
    c = columns(d)
    return ((.36*c[:, 32:36] + .64*c[:, 36:40]).T * (8/math.sqrt(d))).astype('<f4')


def match(text, index, length):
    w = tokens(text)
    for i in range(len(w)):
        for k in range(1, min(length, len(w)-i)+1):
            hit = index.get(' '.join(w[i:i+k]))
            if hit is not None:
                yield hit, i*3//len(w)


def traces(texts, vocab, writes):
    # Each observation is computed from the current table. A phrase contributes
    # once per bin. Cross-bin repetitions remain separate temporal observations.
    index = {v:i for i, v in enumerate(vocab)}
    length = max(len(v.split()) for v in vocab)
    out = np.zeros((len(writes), len(texts), 4, 4), np.float32)
    for j, text in enumerate(texts):
        for row, b in sorted(set(match(text, index, length))):
            out[:, j, b] += writes[:, row]
    return out.cumsum(0)


def signals(raw):
    clip = np.clip(raw, -1, 1).astype(np.float32)
    base = (clip, (clip!=0).astype(np.float32), np.zeros_like(clip), np.ones_like(clip))
    x = np.concatenate(base, axis=-1)
    return np.concatenate([x, np.sqrt(1-x*x)], axis=-1)


def decide(scores, floor=.143, gap=.032):
    if not np.isfinite(scores).all() or scores.shape[-1] != 4:
        raise ValueError("invalid scores")
    v = np.sort(scores, axis=-1)
    allow = (v[..., -1] >= floor) & (v[..., -1]-v[..., -2] >= gap)
    return np.where(allow, 1+np.argmax(scores, axis=-1), 0).astype(np.int8)


def compact(x):
    traces = []
    for dt in (FAST, SLOW):
        y = AMPLITUDE * x[..., :4]
        clock = np.log((dt-.05)/(1-dt)) + 4*(x[..., 4:8]-1)
        pos, neg = (scan(a, clock)[0] for a in (y, -y))
        traces.append((pos[:, -1]-neg[:, -1])*.5/CONTRAST)
    return .36*traces[0]+.64*traces[1]


def digest(a):
    return sha256(np.ascontiguousarray(a, dtype='<f4').tobytes()).hexdigest()
