"""Local proposals over disjoint source shards. No target examples for proposals."""
from collections import Counter, defaultdict
from dataclasses import dataclass
from fractions import Fraction as Q
from hashlib import sha256
from math import lcm

import numpy as np

from teachers import NAMES, mean, metric, moments, prefix, require, summarize, weights


def allocate(study, source):
    blocks = defaultdict(list)
    for example in study.collect(source, 0, True):
        require(example.teacher == source, "source mismatch")
        blocks[study.cluster[example.source]].append(example)
    buckets = [[] for _ in range(8)]
    for group in sorted(blocks, key=lambda g: (-len(blocks[g]), g)):
        bucket = min(range(8), key=lambda k: (len(buckets[k]), k))
        buckets[bucket].extend(blocks[group])
    parts = [summarize(rows, study.actions) for rows in buckets]
    require(len(set.union(*(set(v.samples) for v in parts))) == sum(map(len, blocks.values())),
            "partition identity")
    return parts


def combine(items):
    start, *rest = items
    for item in rest:
        start = start.plus(item)
    return start


def split(parts, s, track):
    require(s in (1, 2, 4, 8) and len(parts) == 8 and track in ("fixed", "more"), "sharding")
    return tuple(combine(parts[i::s]) if track == "fixed" else parts[i] for i in range(s))


class Panel:
    """Integer task counts implement the same nested rational group averages as metric."""
    def __init__(self, study, source, part):
        require(part in (1, 2), "held part")
        self.rows = study.collect(source, part)
        self.study = study
        x, y = moments.matrix(self.rows, study.actions)
        self.x = x.astype(float)
        self.y = y.argmax(1)
        index = {k: j for j, k in enumerate(study.blocks[part])}
        freq = Counter(v.source for v in self.rows)
        sizes = Counter(study.cluster[k] for k in index)
        den = [freq[k]*sizes[study.cluster[k]]*len(sizes) for k in index]
        self.den = lcm(*den)
        self.w = [self.den//v for v in den]
        self.tasks = np.array([index[v.source] for v in self.rows])

    def predict(self, head):
        require(head.dtype == np.int64 and head.shape == (65, self.study.actions)
                and abs(head).max() <= 24*8*prefix.Q, "student")
        # Every integer multiply and sum is exact, 65*24*8*2^24 < 2^53.
        return (self.x@head.astype(float)).argmax(1)

    def score(self, head, detailed=False):
        predicted = self.predict(head)
        correct = self.y == predicted
        hits = np.bincount(self.tasks[correct], minlength=len(self.w)).tolist()
        rate = Q(sum(a*b for a, b in zip(self.w, hits, strict=True)), self.den)
        if not detailed:
            return rate
        require(np.array_equal((self.x.astype(np.int64)@head).argmax(1), predicted), "integer result")
        require(rate == mean(metric(self.study, self.rows, predicted)), "group weighting")
        return dict(full=rate, tools=mean(metric(self.study, self.rows, predicted, tools=True)),
                    hits=int(correct.sum()), positions=len(self.y))


def neighbors(items, seed, tick):
    require(len(set(items)) == len(items) and items, "partition")
    ring = sorted(items, key=lambda leaf: (prefix.root(["contacts-v1", seed, tick, leaf]), leaf))
    return sorted({tuple(sorted((a, ring[(i+d) % len(ring)])))
                   for i, a in enumerate(ring) for d in range(1, min(len(ring), 3))})


def union(a, b):
    require(not set(a).intersection(b), "overlap")
    return tuple(sorted(a+b))


def select(proposals):
    """A common tie order ensures at least one mutual proposal when a legal pair exists."""
    invitations = {}
    for a, b, gain in sorted(proposals, key=lambda v: (-v[2], v[0], v[1])):
        require(a < b and gain > 0, "bad proposal")
        invitations.setdefault(a, b)
        invitations.setdefault(b, a)
    return sorted((a, b) for a, b in invitations.items() if a < b and invitations[b] == a)


def reassign(parts, seed, replica):
    order = sorted((v for component in parts for v in component),
                   key=lambda v: (prefix.root(["control-v1", seed, replica, v]), v))
    i, result = 0, []
    for part in parts:
        result.append(tuple(sorted(order[i:i+len(part)])))
        i += len(part)
    return tuple(sorted(result))


def digest(heads):
    stream = sha256()
    for v in heads:
        stream.update(v.astype("<i8").tobytes())
    return stream.hexdigest()


@dataclass
class Trial:
    origin: tuple
    leaves: tuple
    calibration: dict

    def __post_init__(self):
        require(len(self.leaves) == len(self.origin) and 1 <= len(self.origin) <= 24
                and set(self.origin) == set(self.calibration), "sources")
        self.singletons = tuple((i,) for i in range(len(self.origin)))
        self.sources = tuple(tuple(t for t, name in enumerate(self.origin) if name == origin)
                             for origin in sorted(self.calibration))
        self.complete = (tuple(range(len(self.origin))),)
        combine(self.leaves)
        self.models, self.rates = {}, {}

    def head(self, group):
        if group not in self.models:
            self.models[group] = weights(combine([self.leaves[j] for j in group]))
        return self.models[group]

    def rate(self, group, name):
        key = group, name
        if key not in self.rates:
            self.rates[key] = self.calibration[name].score(self.head(group))
        return self.rates[key]

    def benefit(self, a, b):
        joint = union(a, b)
        gain = Q()
        for old in (a, b):
            for name, count in Counter(self.origin[i] for i in old).items():
                change = self.rate(joint, name)-self.rate(old, name)
                if change < 0:
                    return None
                gain += change*count
        return gain if gain > 0 else None

    def potential(self, parts):
        return sum(self.rate(group, self.origin[i]) for group in parts for i in group)

    def student(self, parts):
        require(sorted(i for p in parts for i in p) == list(self.complete[0]), "partition coverage")
        return sum(len(p)*self.head(p) for p in parts)

    def grow(self, seed):
        parts = self.singletons
        start = value = self.potential(parts)
        history, rounds = [], []
        for tick in range(2*(len(parts)-1).bit_length()):
            pairs = neighbors(parts, seed, tick)
            proposals = [(a, b, v) for a, b in pairs if (v := self.benefit(a, b)) is not None]
            winners = select(proposals)
            require(bool(winners) == bool(proposals), "mutual choice")
            changed = {p for pair in winners for p in pair}
            require(len(changed) == 2*len(winners), "overlapping mergers")
            additions = [union(a, b) for a, b in winners]
            history.extend((tick, a, b) for a, b in winners)
            parts = tuple(sorted((set(parts)-changed) | set(additions)))
            delta = sum(self.benefit(a, b) for a, b in winners)
            value += delta
            require(self.potential(parts) == value, "gain ledger")
            rounds.append((len(pairs), len(proposals), len(winners)))
        alarms = [self.rate(p, self.origin[i]) < self.rate((i,), self.origin[i]) for p in parts for i in p]
        require(not any(alarms), "local regression")
        ref = [self.student(reassign(parts, seed, j)) for j in range(12)]
        models = dict(local=[self.student(self.singletons)], source=[self.student(self.sources)],
                      pool=[self.student(self.complete)], selected=[self.student(parts)], random=ref)
        mixed = [p for p in parts if len(set(self.origin[i] for i in p)) > 1]
        lock = dict(rounds=rounds, history=history, parts=parts, cross=len(mixed),
                    cross_leaves=sum(map(len, mixed)), candidates=sum(v[0] for v in rounds),
                    start=start/len(self.leaves), gain=(value-start)/len(self.leaves),
                    end=value/len(self.leaves), heads=digest(h for bank in models.values() for h in bank))
        return models, lock
