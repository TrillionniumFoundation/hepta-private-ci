"""Sparse sufficient statistics for disjoint classes and a full row-level baseline."""
from dataclasses import dataclass
from math import lgamma, log
from time import perf_counter_ns

import numpy as np
from scipy import sparse
from scipy.sparse.linalg import lsqr
from sklearn.feature_extraction.text import CountVectorizer, HashingVectorizer
from sklearn.preprocessing import normalize

import hybrid as h
from . import class_stream as stream, representation as r

METHODS = ("cosine", "means", "diagonal")
LARGE = 16384


def vectorizer(width):
    config = dict(analyzer="char_wb", ngram_range=(3, 5), dtype=np.float64)
    if width:
        return HashingVectorizer(**config, n_features=width, alternate_sign=True, norm="l2")
    return CountVectorizer(**config)


def features(vectors, texts, fit=False):
    x = (vectors.fit_transform(texts) if fit else vectors.transform(texts))
    if isinstance(vectors, CountVectorizer):
        x = normalize(x)
    return compact(x*np.sqrt(96.))


def compact(matrix):
    result = sparse.csr_matrix(matrix)
    result.sum_duplicates()
    result.eliminate_zeros()
    result.sort_indices()
    return result


def augmented(x):
    return sparse.hstack((x, np.ones((x.shape[0], 1))), format="csr")


def csr_bytes(x):
    return x.data.nbytes+x.indices.nbytes+x.indptr.nbytes


def storage(x):
    """Worst-case exact support coding count, conditional on row cardinalities."""
    width = x.shape[1]
    sizes = np.diff(x.indptr)
    entropy = sum(lgamma(width+1)-lgamma(int(m)+1)-lgamma(width-int(m)+1) for m in sizes)/log(2)
    return dict(rows=x.shape[0], columns=width, nnz=int(x.nnz), csr=csr_bytes(x),
                dense=int(x.shape[0]*width*8), support_bits=float(max(0., entropy)),
                values=x.data.nbytes, bitmap=int(((width+7)//8)*x.shape[0]+x.data.nbytes))


@dataclass
class Stats:
    ids: np.ndarray
    counts: np.ndarray
    sums: sparse.csr_matrix
    squares: sparse.csr_matrix | None

    @classmethod
    def build(cls, x, labels, squared=False):
        ids, rows, counts = np.unique(labels, return_inverse=True, return_counts=True)
        if not len(ids) or len(labels) != x.shape[0] or not np.isfinite(x.data).all():
            raise ValueError("invalid class group")
        selector = sparse.csr_matrix((np.ones(len(labels)), (rows, np.arange(len(rows)))),
                                     shape=(len(ids), len(rows)))
        return cls(ids, counts, compact(selector @ x),
                   compact(selector @ x.multiply(x)) if squared else None)

    def size(self):
        return (self.ids.nbytes+self.counts.nbytes+csr_bytes(self.sums)
                + (csr_bytes(self.squares) if self.squares is not None else 0))


class Ledger:
    def __init__(self, method):
        if method not in METHODS:
            raise ValueError("unknown head")
        self.method = method
        self.records = {}
        self.seen = set()
        self.removed = set()

    def add(self, batch, x, labels):
        stats = Stats.build(x, labels, self.method == "diagonal")
        if batch in self.records or batch in self.removed or self.seen.intersection(stats.ids):
            raise ValueError("group replay")
        if self.records and x.shape[1] != next(iter(self.records.values())).sums.shape[1]:
            raise ValueError("width changed")
        self.records[batch] = stats
        self.seen.update(stats.ids.tolist())

    def remove(self, batch):
        if batch not in self.records or len(self.records) == 1:
            raise ValueError("missing group or empty result")
        del self.records[batch]
        self.removed.add(batch)

    def merged(self):
        records = list(self.records.values())
        ids = np.concatenate([rec.ids for rec in records])
        order = np.argsort(ids)
        return Stats(ids[order], np.concatenate([rec.counts for rec in records])[order],
                     sparse.vstack([rec.sums for rec in records], format="csr")[order],
                     (sparse.vstack([rec.squares for rec in records], format="csr")[order]
                      if self.method == "diagonal" else None))

    def bytes(self):
        return sum(s.size() for s in self.records.values())


class Head:
    def __init__(self, stats, method):
        if method not in METHODS:
            raise ValueError("unknown method")
        self.ids = stats.ids.copy()
        self.mix = None
        if method == "cosine":
            self.basis = compact(normalize(stats.sums))
            return
        counts = stats.counts
        means = compact(stats.sums.multiply((1./counts)[:, None]))
        diagonal = np.full(means.shape[1]+1, h.RIDGE)
        if method == "diagonal":
            if stats.squares is None:
                raise ValueError("missing second moments")
            total = np.asarray(stats.squares.sum(axis=0)).ravel()
            between = np.asarray(means.multiply(stats.sums).sum(axis=0)).ravel()
            within = total-between
            if within.min() < -1e-8:
                raise ArithmeticError("negative within-class scatter")
            diagonal[:-1] += np.maximum(within, 0.)
        means = augmented(means)
        self.basis = compact(means.multiply(1./diagonal))
        dual = (means @ self.basis.T).toarray()+np.diag(1./counts)
        self.mix = np.linalg.solve(dual, np.eye(len(dual)))

    def predict(self, x):
        if self.mix is None:
            return (normalize(x) @ self.basis.T).toarray()
        return (augmented(x) @ self.basis.T).toarray() @ self.mix

    def storage(self):
        return self.ids.nbytes+csr_bytes(self.basis)+(0 if self.mix is None else self.mix.nbytes)

    def distance(self, other):
        if not np.array_equal(self.ids, other.ids) or (self.mix is None) != (other.mix is None):
            raise ValueError("incompatible head")
        delta = self.basis-other.basis
        return max(float(np.abs(delta.data).max(initial=0.)),
                   0. if self.mix is None else float(np.max(np.abs(self.mix-other.mix))))


def objective(x, labels, head):
    targets = (labels[:, None] == head.ids[None, :]).astype(float)
    residual = head.predict(x)-targets
    if head.mix is None:
        raise ValueError("cosine is not a ridge method")
    gram = (head.basis @ head.basis.T).toarray()
    norm = np.sum(head.mix*(gram @ head.mix))
    return float((np.sum(residual**2)+h.RIDGE*norm)/(2*len(labels)))


def linear_solve(x, labels, test, check_dense=False):
    """Iterative full-data ridge, without an explicit input Gram matrix."""
    start = perf_counter_ns()
    matrix = augmented(x)
    ids = np.unique(labels)
    weights = np.empty((matrix.shape[1], len(ids)), order="F")
    exits, steps = [], []
    for index, cls in enumerate(ids):
        result = lsqr(matrix, (labels == cls).astype(float), damp=np.sqrt(h.RIDGE),
                      atol=1e-6, btol=1e-6, iter_lim=256, conlim=0.)
        weights[:, index] = result[0]
        exits.append(int(result[1]))
        steps.append(int(result[2]))
    elapsed = stream.elapsed(start)
    y = (labels[:, None] == ids[None, :]).astype(float)
    residual = matrix @ weights-y
    gradient = matrix.T @ residual+h.RIDGE*weights
    relative = float(np.linalg.norm(gradient)/np.linalg.norm(matrix.T @ y))
    fit = float((np.sum(residual**2)+h.RIDGE*np.sum(weights**2))/(2*len(labels)))
    z, truth = test
    scores = augmented(z) @ weights
    acc = r.per_class(scores, truth, ids)
    out = dict(accuracy=r.summary(acc, ids), classes=acc.tolist(), model_ms=elapsed,
               normal_relative=relative, objective=fit, weights_bytes=weights.nbytes,
               exits=exits, steps=steps)
    if check_dense:
        exact = h.readout(matrix.toarray(), y)
        pred = augmented(z) @ exact
        out["dense_check"] = dict(max_score_error=float(np.max(np.abs(pred-scores))),
                                  mismatch=int(np.sum(pred.argmax(axis=1) != scores.argmax(axis=1))))
    return out
