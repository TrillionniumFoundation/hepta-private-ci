"""Full-vocabulary sparse normalization, analytic risk and margin constraints."""
import numpy as np
from scipy.special import logsumexp


def finite(a, shape, name, integer=False):
    a = np.asarray(a)
    if a.shape != shape or not np.isfinite(a).all():
        raise ValueError(name + " shape or finiteness")
    if integer and not np.issubdtype(a.dtype, np.integer):
        raise ValueError(name + " integer dtype")
    return a


def active_ids(columns, vocabulary):
    c = np.asarray(columns)
    if (c.ndim != 1 or not np.issubdtype(c.dtype, np.integer) or
            len(c) == 0 or len(c) >= vocabulary or np.any(c < 0) or
            np.any(c >= vocabulary) or np.any(np.diff(c) <= 0)):
        raise ValueError("sorted unique active IDs and nonempty outside vocabulary")
    return c.astype(np.int64, copy=True)


def upper_cvar(changes, quarter_count):
    values = np.asarray(changes, dtype=np.float64)
    if (values.ndim != 1 or not np.isfinite(values).all() or
            not isinstance(quarter_count, int) or not 1 <= quarter_count <= len(values)):
        raise ValueError("finite CVaR values and positive integer tail count")
    return float(np.sort(values)[-quarter_count:].mean())


class ReducedRisk:
    def __init__(self, features, columns, vocabulary, active_logits, outside_lse,
                 full_lse, labels, label_logits, article_index, atol=5e-10):
        self.features = np.asarray(features, dtype=np.float64)
        if self.features.ndim != 2 or not np.isfinite(self.features).all():
            raise ValueError("finite feature matrix")
        self.columns = active_ids(columns, vocabulary)
        self.n, self.ne = self.features.shape
        self.ns = len(self.columns)
        if not (8 <= self.n <= 256 and 1 <= self.ne <= 8 and self.ns <= 16):
            raise ValueError("bounded fit rows, edits and active columns")
        active = finite(active_logits, (self.n, self.ns), "active logits").astype(float)
        outside = finite(outside_lse, (self.n,), "outside logsumexp").astype(float)
        full = finite(full_lse, (self.n,), "full logsumexp").astype(float)
        labels = finite(labels, (self.n,), "labels", True)
        observed = finite(label_logits, (self.n,), "label logits").astype(float)
        articles = finite(article_index, (self.n,), "article IDs", True)
        if np.any(labels < 0) or np.any(labels >= vocabulary):
            raise ValueError("label vocabulary IDs")
        unique, counts = np.unique(articles, return_counts=True)
        if not np.array_equal(unique, np.arange(len(unique))) or not np.all(counts == 2):
            raise ValueError("consecutive articles with exactly two rows")
        self.articles, self.na = articles, len(unique)
        if self.na % 4:
            raise ValueError("article count must be a positive multiple of four")
        self.tail_count = self.na // 4
        base = logsumexp(np.column_stack([outside, active]), axis=1)
        self.normalizer_error = float(np.max(np.abs(base - full)))
        if not np.isfinite(atol) or atol <= 0 or self.normalizer_error > atol:
            raise ValueError("full-vocabulary normalizer mismatch")
        self.logp, self.logbeta = active - base[:, None], outside - base
        self.base_residual = logsumexp(
            np.column_stack([self.logbeta, self.logp]), axis=1)
        self.parent_active_prob = np.exp(self.logp - self.base_residual[:, None])
        self.label_active = np.zeros((self.n, self.ns))
        lookup = {int(token): j for j, token in enumerate(self.columns)}
        for i, y in enumerate(labels):
            if int(y) in lookup:
                j = lookup[int(y)]
                if abs(active[i, j] - observed[i]) > atol:
                    raise ValueError("active label logit mismatch")
                self.label_active[i, j] = 1.0
        self.parent_nll = full - observed

    def evaluate(self, u):
        u = finite(u, (self.ne, self.ns), "U").astype(float)
        delta = self.features @ u
        candidate = logsumexp(
            np.column_stack([self.logbeta, self.logp + delta]), axis=1)
        q = np.exp(self.logp + delta - candidate[:, None])
        log_ratio = candidate - self.base_residual
        label_change = np.sum(self.label_active * delta, axis=1)
        row = log_ratio - label_change
        row_jac = np.einsum(
            "ie,iv->iev", self.features, q - self.label_active).reshape(self.n, -1)
        articles = np.zeros(self.na)
        jac = np.zeros((self.na, self.ne * self.ns))
        np.add.at(articles, self.articles, row * 0.5)
        np.add.at(jac, self.articles, row_jac * 0.5)
        if not all(np.isfinite(a).all() for a in (row, articles, jac)):
            raise ValueError("nonfinite risk evaluation")
        return {
            "row_nll_change": row, "article_nll_change": articles,
            "article_jacobian": jac, "row_jacobian": row_jac,
            "row_kl": log_ratio - np.sum(self.parent_active_prob * delta, axis=1),
            "row_directional_moment": np.sum(
                (self.parent_active_prob - self.label_active) * delta, axis=1),
            "active_candidate_prob": q,
        }


class MarginSystem:
    """Exact linear compression of all active and inactive rival inequalities."""
    def __init__(self, lower, columns, vocabulary, parent_active, targets,
                 parent_target, outside_rival_max, outside_rival_id):
        lower = np.asarray(lower, dtype=float)
        if lower.ndim != 2 or lower.shape[0] != lower.shape[1] or not np.isfinite(lower).all():
            raise ValueError("finite square whitening factor")
        self.ne, self.columns = len(lower), active_ids(columns, vocabulary)
        ns = len(self.columns)
        active = finite(parent_active, (self.ne, ns), "edit active").astype(float)
        targets = finite(targets, (self.ne,), "edit targets", True)
        target = finite(parent_target, (self.ne,), "edit target logits").astype(float)
        rival = finite(outside_rival_max, (self.ne,), "outside rival max").astype(float)
        ids = finite(outside_rival_id, (self.ne,), "outside rival ID", True)
        if (np.any(targets < 0) or np.any(targets >= vocabulary) or
                np.any(ids < 0) or np.any(ids >= vocabulary) or
                np.any(np.isin(ids, self.columns)) or np.any(ids == targets)):
            raise ValueError("target or outside rival IDs")
        lookup = {int(v): j for j, v in enumerate(self.columns)}
        rows, offsets, identities = [], [], []
        for i, y in enumerate(targets):
            t = lookup.get(int(y))
            if t is not None and abs(active[i, t] - target[i]) > 5e-10:
                raise ValueError("active target logit mismatch")
            for j, token in enumerate(self.columns):
                if int(token) == int(y):
                    continue
                row = np.zeros((self.ne, ns))
                if t is not None:
                    row[:, t] += lower[i]
                row[:, j] -= lower[i]
                rows.append(row.ravel())
                offsets.append(target[i] - active[i, j])
                identities.append([i, int(token)])
            row = np.zeros((self.ne, ns))
            if t is not None:
                row[:, t] = lower[i]
            rows.append(row.ravel())
            offsets.append(target[i] - rival[i])
            identities.append([i, int(ids[i])])
        self.matrix, self.offset = np.stack(rows), np.asarray(offsets)
        self.identities = identities

    def values(self, u):
        flat = np.asarray(u, dtype=float).ravel()
        if flat.shape != (self.matrix.shape[1],) or not np.isfinite(flat).all():
            raise ValueError("finite margin U")
        return self.offset + self.matrix @ flat

    def immutable_conflicts(self, requested_margin):
        return np.flatnonzero(
            np.all(self.matrix == 0, axis=1) & (self.offset < requested_margin)).tolist()
