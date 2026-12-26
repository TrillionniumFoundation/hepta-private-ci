"""Separate causal queries, future suffix labels and retrospective diagnostics."""
from dataclasses import dataclass

import numpy as np

from talk_data import need, unique

TIMES = (1, 2, 4)
D = 257
N = 9


@dataclass
class Rows:
    file: np.ndarray
    size: np.ndarray
    z: np.ndarray
    count: np.ndarray

    @property
    def y(self):
        return (self.count > 0).astype(np.float64)

    def keep(self, mask):
        return Rows(self.file[mask], self.size[mask], self.z[mask], self.count[mask])


def features(d):
    x = d["x"].astype(np.float64)
    label = d["y"][:, 0].astype(np.int64)
    ok = np.ones(len(x), dtype=bool)
    ok[d["offset"][:-1]] = False
    where = np.flatnonzero(ok)
    x[where,label[where-1]] = 1
    return x, label


def block(i, d, valid, k):
    need(k in TIMES)
    x, label = features(d)
    sizes = np.diff(d["offset"])
    select = valid & (sizes >= k)
    begin = d["offset"][:-1][select]
    end = d["offset"][1:][select]
    # No response to the current user event or later is in this sum.
    z = sum(x[begin+j] for j in range(k))/k
    one = np.eye(N+1, dtype=np.int64)[label, 1:]
    cumulative = np.concatenate((np.zeros((1,N),dtype=np.int64),one.cumsum(axis=0)))
    targets = cumulative[end]-cumulative[begin+k-1]
    need((targets >= 0).all() and np.allclose(z[:,-1],1))
    return Rows(np.full(len(z),i),sizes[select],z,targets)


def misplaced(d):
    """Deliberate training-only mistake. Use the wrong query at each call."""
    x, label = features(d)
    ids = np.repeat(np.arange(len(d["keys"])),np.diff(d["offset"]))
    nonempty = np.flatnonzero(label)
    _, first = np.unique(ids[nonempty]*(N+1)+label[nonempty],return_index=True)
    def moments(pos):
        return x[pos].T @ np.eye(N+1)[label[pos],1:]
    return moments(nonempty), moments(nonempty[first])


def stack(records):
    return Rows(*(np.concatenate([getattr(p,k) for p in records]) for k in
                  ("file","size","z","count")))


def assemble(root):
    train, test = {k:[] for k in TIMES}, {k:[] for k in TIMES}
    wrong = np.zeros((2,D,N))
    for i, data, take in unique(root):
        for k in TIMES:
            (train if i<16 else test)[k].append(block(i,data,take,k))
        if i<16:
            wrong += np.asarray(misplaced(data))
    a,b = [{k:stack(rows) for k,rows in group.items()} for group in (train,test)]
    need(len(a[1].z) == 19008 and len(b[1].z) == 4700)
    need(a[1].count.sum() == 68329 and b[1].count.sum() == 16950)
    need(np.array_equal(wrong[0,-1],a[1].count.sum(axis=0)))
    need(np.array_equal(wrong[1,-1],a[1].y.sum(axis=0)))
    return a,b,wrong


def code(y):
    return (y.astype(np.int64) @ (1<<np.arange(N))).astype(np.int64)


def limits(data):
    targets = code(data.y)
    buckets = {}
    for row, label in zip(data.z, targets, strict=True):
        key = row.astype("<f8").tobytes()
        tab = buckets.setdefault(key, {})
        tab[label] = tab.get(label,0)+1
    return dict(n=len(targets), calls=int(data.count.sum()), distinct_targets=int(data.y.sum()),
                empty=int(np.sum(targets==0)), repeated=int(np.sum((data.count>1).any(axis=1))),
                requests=len(buckets), mixed=sum(len(v)>1 for v in buckets.values()),
                contradicted=sum(sum(v.values()) for v in buckets.values() if len(v)>1),
                oracle=sum(max(v.values()) for v in buckets.values()))
