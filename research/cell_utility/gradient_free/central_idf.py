"""Source-local count normalization, followed by IDF on the merged class vectors."""
import copy
import json

import numpy as np
from scipy import sparse
from sklearn.preprocessing import normalize

from . import owner_wire as w, sparse_core as sc


def space_from_packet(packet, owner, epoch):
    meta, pieces = w.unpack(packet)
    if (meta["kind"] != "df" or meta["owner"] != owner or meta["epoch"] != epoch
            or meta["space"] != "lexicon" or len(pieces) != 1 or type(meta["rows"]) is not int):
        raise ValueError("frequency identity")
    return w.Space.shared(meta["rows"], json.loads(bytes(pieces[0])))


def plain_rows(texts, space):
    index = {term: i for i, term in enumerate(space.terms)}
    return sc.compact(normalize(sc.vectorizer(0).set_params(vocabulary=index).transform(texts)))


def messages(owner, epoch, texts, labels):
    frequency = w.df_packet(owner, epoch, texts)
    space = space_from_packet(frequency, owner, epoch)
    x = plain_rows(texts, space)
    return frequency, w.contribution("sums", owner, epoch, space.identity, x, labels)


class Ledger:
    """Retain one frequency table and one class aggregate per revocable source."""

    def __init__(self, owners):
        self.owners = set(owners)
        self.records = {}
        self.epoch = 0
        self.retired = False

    def copy_for_test(self):
        result = copy.copy(self)
        result.records = self.records.copy()
        return result

    def accept(self, owner, frequency, summary):
        if self.retired or owner in self.records or owner not in self.owners:
            raise ValueError("unexpected or duplicate source")
        local = space_from_packet(frequency, owner, self.epoch)
        meta, _ = w.unpack(summary)
        if meta["epoch"] != self.epoch or meta["owner"] != owner:
            raise ValueError("source or version mismatch")
        counts, _ = w.decode(summary, "sums", local)
        if int(counts.sum()) != local.rows:
            raise ValueError("incompatible row count")
        self.records[owner] = (frequency, summary)
        return local.identity, w.ack(frequency), w.ack(summary)

    def advance(self, request):
        meta, pieces = w.unpack(request)
        if (self.retired or set(self.records) != self.owners or meta["scope"] not in ("row", "owner")
                or self.epoch != 0 or meta["kind"] != "withdraw" or meta["epoch"] != self.epoch
                or meta["owner"] != 0 or pieces or meta["prior"] != w.c.digest(self.records[0][1])
                or meta["space"] != w.unpack(self.records[0][1])[0]["space"]):
            raise ValueError("bad withdrawal")
        del self.records[0]
        self.retired = True
        result = Ledger(self.owners if meta["scope"] == "row" else self.owners-{0})
        result.records = self.records.copy()
        result.epoch = self.epoch+1
        return result, w.ack(request)

    def publish(self):
        if self.retired or set(self.records) != self.owners:
            raise ValueError("unavailable model")
        space = w.merge_df({i: pair[0] for i, pair in self.records.items()}, self.owners, self.epoch)
        lookup = {term: i for i, term in enumerate(space.terms)}
        merged = sparse.csr_matrix((w.NCLASS, space.width()))
        n = np.zeros(w.NCLASS, dtype=np.int64)
        for owner in sorted(self.owners):
            frequency, message = self.records[owner]
            local = space_from_packet(frequency, owner, self.epoch if owner == 0 else 0)
            count, matrix = w.decode(message, "sums", local)
            indices = np.asarray([lookup[term] for term in local.terms], dtype=np.int32)
            aligned = sparse.csr_matrix((matrix.data, indices[matrix.indices], matrix.indptr),
                                        shape=merged.shape)
            merged = merged+aligned
            n += count
        return space, n, sc.compact(normalize(merged.multiply(space.idf())))

    def size(self):
        return sum(len(a)+len(b) for a, b in self.records.values())


def norm(x):
    return np.sqrt(np.asarray(x.multiply(x).sum(axis=1)).ravel())


def direct_moments(texts, labels, space):
    x = plain_rows(texts, space)
    weighted = sc.compact(x.multiply(space.idf()))
    scale = norm(weighted)
    if scale.min() <= 0:
        raise ValueError("unexpected empty training row")
    unit = normalize(weighted)
    basis = sc.Stats.build(unit, labels)
    stats = sc.Stats.build(weighted, labels)
    if not np.array_equal(stats.ids, np.arange(w.NCLASS)):
        raise ValueError("missing class")
    old = normalize(basis.sums)
    new = normalize(stats.sums)
    mean_a = np.bincount(labels, weights=scale)/stats.counts
    variance = np.bincount(labels, weights=(scale-mean_a[labels])**2)/stats.counts
    radius = norm(basis.sums)/stats.counts
    weighted_radius = norm(stats.sums)/stats.counts
    if min(radius.min(), weighted_radius.min()) <= 0:
        raise ArithmeticError("empty class mean")
    bound = np.minimum(2., np.sqrt(variance*np.maximum(0., 1.-radius**2)
                                    /(mean_a*radius*weighted_radius)))
    actual = norm(old-new)
    if np.max(actual-bound) > 1e-9:
        raise ArithmeticError("prototype perturbation bound")
    return stats.counts, old, new, bound, actual


def certificate(old, new, radius):
    if np.max(np.abs(new-old)-radius) > 1e-9:
        raise ArithmeticError("query bound")
    index = np.arange(len(old))
    winners = old.argmax(axis=1)
    lower = old[index, winners]-radius[winners]
    upper = old+radius
    upper[index, winners] = -np.inf
    stable = lower-upper.max(axis=1) > 1e-10
    changes = winners != new.argmax(axis=1)
    if np.any(stable & changes):
        raise ArithmeticError("false certificate")
    return dict(covered=int(stable.sum()), total=len(old), wrong=int(np.sum(stable & changes)),
                changed=int(changes.sum()), max_score_error=float(np.abs(new-old).max()),
                radius_max=float(np.max(radius)), radius_median=float(np.median(radius)))
