"""Separate disjoint hit events exactly, preserving the original task denominators."""
from bisect import bisect_right
from dataclasses import dataclass
from fractions import Fraction as F
from math import lcm
from pathlib import Path
import sys

import numpy as np

if __package__:
    from ..intervals import cells, predict, sweep
else:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from intervals import cells, predict, sweep


def require(ok):
    if not ok:
        raise ValueError("inconsistent split")


@dataclass(frozen=True)
class Segment:
    lo: F
    hi: F
    macro: tuple
    tasks: tuple

    @property
    def mid(self):
        return (self.lo+self.hi)/2


def routing(a, step, kind):
    if kind == "old":
        return a.argmax(axis=1) == 0
    if kind == "early":
        return step < 3
    raise ValueError("unknown split")


def infer(a, b, left, t):
    result = np.empty(len(left), np.int64)
    for keep, value in zip((left,~left), t, strict=True):
        if keep.any():
            result[keep] = predict(a[keep],b[keep],value)
    return result


class Weights:
    def __init__(self, teacher, group):
        # Sort source/task keys once. All rows of each task retain their mass.
        keys, ids, n = np.unique(np.column_stack((teacher,group)),axis=0,
                                 return_inverse=True,return_counts=True)
        self.ids = ids.reshape(-1)
        self.n = tuple(map(int,n))
        self.k = tuple(map(int,np.bincount(keys[:,0])))
        require(all(k>1 for k in self.k))
        self.blocks = tuple(slice(sum(self.k[:j]),sum(self.k[:j+1])) for j in range(len(self.k)))
        self.scale = lcm(*self.n)*lcm(*self.k,*(m-1 for m in self.k))
        self.mul = tuple(self.scale//n for n in self.n)

    def gains(self, delta):
        acc = np.zeros(len(self.n), np.int64)
        np.add.at(acc,self.ids,delta)
        tasks = tuple(int(x)*unit for x,unit in zip(acc,self.mul,strict=True))
        return tasks, tuple(sum(tasks[s])//k for s,k in zip(self.blocks,self.k,strict=True))

    def deleted(self, one, two):
        gains = []
        for s,k in zip(self.blocks,self.k,strict=True):
            best = max(x+y for x,y in zip(one.tasks[s],two.tasks[s],strict=True))
            gains.append((sum(one.tasks[s])+sum(two.tasks[s])-best)//(k-1))
        return tuple(gains)


def partition(a, b, left, batch, weights):
    require(left.shape==(len(a),) and left.dtype==np.bool_)
    previous = (a.argmax(axis=1)==batch.y).astype(np.int64)
    halves, proofs = [], []
    for mask in (left,~left):
        # Outside the selected route, fix the old logits at both ends.
        target = np.where(mask[:,None],b,a)
        table, digest = sweep(a,target,batch.y,batch.teacher,batch.group)
        entries = []
        for (lo,hi),gain in table.items():
            t = F(lo.numerator+hi.numerator, lo.denominator+hi.denominator)
            delta = (predict(a,target,t)==batch.y).astype(np.int64)-previous
            require(not delta[~mask].any())
            tasks, macro = weights.gains(delta)
            require(tuple(F(x,weights.scale) for x in macro)==gain)
            entries.append(Segment(lo,hi,macro,tasks))
        halves.append(entries)
        proofs.append(digest)
    return halves, proofs


def locate(lines, t):
    i = bisect_right(lines,t,key=lambda s:s.lo)-1
    if i>0 and lines[i].lo==t and lines[i].lo<lines[i].hi:
        i -= 1
    line = lines[i]
    require(line.lo==line.hi==t or line.lo<t<line.hi)
    return line


def combine(x,y):
    return tuple(a+b for a,b in zip(x.macro,y.macro,strict=True))


def diagonal(halves, weights):
    points = {line.lo for side in halves for line in side}
    table = {}
    for lo,hi,t in cells(points):
        v = combine(*(locate(lines,t) for lines in halves))
        table[lo,hi] = tuple(F(x,weights.scale) for x in v)
    return table


def choose(halves, weights):
    normal = robust = None
    n = m = 0
    for a in halves[0]:
        for b in halves[1]:
            v = combine(a,b)
            if min(v)<0 or v[2]==0:
                continue
            n += 1
            x,y = a.mid,b.mid
            score = (min(v),v[2],v[0]+v[1],-x-y,-x,-y)
            if normal is None or score>normal:
                normal = score
            d = weights.deleted(a,b)
            if min(d)<0 or d[2]==0:
                continue
            m += 1
            if robust is None or (min(d),*score)>robust:
                robust = (min(d),*score)

    def answer(score):
        return (F(),F()) if score is None else (-score[-2],-score[-1])

    return {"ordinary": (answer(normal),n), "stable": (answer(robust),m)}


def area(halves):
    # Add rectangle widths by row before multiplying. Singleton sides have zero area.
    counts = [0]*3
    volume = F()
    for left in halves[0]:
        width = F()
        for right in halves[1]:
            a,b,c,d = combine(left,right)
            if min(a+b,d)<0 or c<=0:
                continue
            counts[int(left.lo<left.hi)+int(right.lo<right.hi)] += 1
            width += right.hi-right.lo
        volume += (left.hi-left.lo)*width
    require(0<=volume<=1 and bool(counts[2])==(volume>0))
    return {"count_by_dimension": counts, "any": any(counts), "area": str(volume)}
