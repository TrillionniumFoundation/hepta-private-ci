"""64 binary features plus trailing bias for the fixed-profile research comparison."""

from dataclasses import dataclass
from hashlib import sha256
import json

import numpy as np

from prefix import ACTIONS, BASE, HERE, TEACHERS, load, require

Q = 1 << 24
WIDTH = 64
D = WIDTH + 1
MAX_ROWS = 65_536
RIDGE = 4


def features(old):
    # Bernoulli variance up to one common denominator. Ties use the original index.
    count = old.x[:, 45:BASE].sum(axis=0, dtype=np.int64)
    rank = np.argsort(-count * (len(old.y)-count), kind="stable")[:20]
    return [*range(1,45), *(int(i)+45 for i in rank)]


def transform(panel, selected):
    require(len(selected) == len(set(selected)) == WIDTH and min(selected) > 0
            and max(selected) < BASE, "projection")
    return np.column_stack([panel.x[:,selected], np.ones(len(panel.y), dtype=np.uint8)])


def identity(domain, selected):
    # An experimental manifest, not a Rust contract digest or an authorization token.
    spec = {"domain": domain, "selected": selected, "actions": ACTIONS[domain],
            "profile": "binary-q24-final-bias-v1", "generation": 1, "ridge": RIDGE,
            "sources": {f:sha256((HERE/f).read_bytes()).hexdigest()
                        for f in ("prefix.py","sources.json","compact.py")}}
    return sha256(json.dumps(spec,sort_keys=True).encode()).hexdigest()


@dataclass
class Batch:
    x: np.ndarray
    y: np.ndarray
    teacher: np.ndarray
    group: np.ndarray
    trial: np.ndarray
    step: np.ndarray
    actions: int

    def subset(self, keep):
        fields = (self.x, self.y, self.teacher, self.group, self.trial, self.step)
        return Batch(*(v[keep] for v in fields), self.actions)

    def blocks(self):
        ends = np.flatnonzero((np.diff(self.group) != 0) |
                              (np.diff(self.teacher) != 0) | (np.diff(self.trial) != 0))+1
        for start, end in zip([0,*ends], [*ends,len(self.x)], strict=True):
            yield slice(start, end)

    def sample_keys(self):
        return ((((self.teacher * 10000) + self.group)*4 + self.trial)*65536 + self.step)


def batch(panel, selected):
    # Stable local sample key. The manifest fixes both the source byte set and group mapping.
    order = np.lexsort((np.arange(len(panel.y)),panel.trial,panel.group,panel.source))
    p = panel.subset(order)
    result = Batch(transform(p, selected), p.y, p.source, p.group, p.trial,
                   np.zeros(len(p.y),dtype=np.int64), p.actions)
    for sl in result.blocks():
        require(sl.stop - sl.start <= 65536, "trial too long")
        result.step[sl] = np.arange(sl.stop-sl.start)
    require(len(set(result.sample_keys())) == len(p.y), "duplicate sample")
    return result


def development(root, domain):
    p = load(root,domain)
    fit = p.subset((p.source < 3) & p.success & (p.phase == "train"))
    selected = features(fit.subset(fit.source < 2))
    dev = p.subset((p.source < 3) & (p.phase == "dev"))
    require(not set(fit.group) & set(dev.group), "overlap")
    return selected, batch(fit,selected), batch(dev,selected)


def moments(x, y, actions):
    require(x.ndim == 2 and x.shape == (len(y),D) and 0 < len(x) <= MAX_ROWS, "shape")
    require(x.dtype == np.uint8 and np.all(x <= 1) and np.all(x[:,-1] == 1), "encoding")
    require(1 <= actions <= 16 and np.issubdtype(y.dtype,np.integer) and
            np.all((y >= 0) & (y < actions)), "target")
    a = np.ascontiguousarray(x,dtype=np.float64)
    compact = np.concatenate((a.T @ a, np.eye(actions)[y].T @ a))
    return compact.astype("<i8")


def q48_bytes(counts, actions):
    require(counts.shape == (D+actions,D) and np.issubdtype(counts.dtype,np.integer),
            "moment shape")
    require(np.all((counts>=0)&(counts <= MAX_ROWS)), "count range")
    return b"".join((int(n) << 48).to_bytes(16,"little",signed=True) for n in counts.flat)


def system(counts):
    return counts[:D] + RIDGE*np.eye(D), counts[D:].T.astype(np.float64)


def solve(counts):
    g,b = system(counts)
    return np.linalg.solve(g,b)


def q24(w):
    require(np.isfinite(w).all() and np.max(np.abs(w)) <= 8, "weight bound")
    return np.rint(w*Q).astype("<i8")


def logits(x, w):
    scores = x.astype(float) @ q24(w).astype(float)
    require(np.max(np.abs(scores)) <= 8*Q, "action range")
    return scores.astype("<i8")


def rls_block(inv, w, x, y):
    """Unit-weight ridge update for one arriving trial, keeping the same prior."""
    z = x.astype(float)
    right = z @ inv
    gain = np.linalg.solve(np.eye(len(z)) + right @ z.T, right).T
    new_w = w + gain @ (np.eye(w.shape[1])[y] - z @ w)
    new_inv = inv - gain @ right
    return (new_inv+new_inv.T)/2, new_w


def score(data, prediction):
    hits = (prediction == data.y).astype(float)
    result = {}
    for s in sorted(set(data.teacher)):
        mask = data.teacher == s
        g = data.group[mask]
        n = np.bincount(g)
        right = np.bincount(g,weights=hits[mask])
        result[TEACHERS[s]] = float(np.mean(right[n>0]/n[n>0]))
    result["old"] = (result["claude"]+result["gpt"])/2
    result["new"] = result["mini"]
    return result
