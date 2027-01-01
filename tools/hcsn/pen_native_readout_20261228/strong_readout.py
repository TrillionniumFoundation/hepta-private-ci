"""Offline, single-increment minimax comparison for a fixed linear readout."""
import numpy as np


def require(ok, message):
    if not ok:
        raise ValueError(message)


def softmax_ce(scores, labels):
    shifted = scores - scores.max(axis=1, keepdims=True)
    exp = np.exp(shifted)
    denom = exp.sum(axis=1, keepdims=True)
    return exp / denom, np.log(denom[:, 0]) - shifted[np.arange(len(labels)), labels]


class LinearTrial:
    """The caller provides immutable, correctly ordered training rows and controls."""

    def __init__(self, features, scores, labels, groups, count, controls):
        self.z = np.asarray(scores, dtype=np.float64)
        self.y, self.g = np.asarray(labels), np.asarray(groups)
        require(self.z.ndim == 2 and self.z.shape[1] >= 2 and np.isfinite(self.z).all(),
                "score matrix")
        self.n, self.c = self.z.shape
        require(self.y.dtype.kind in "iu" and self.g.dtype.kind in "iu"
                and self.y.shape == self.g.shape == (self.n,) and self.n > 0, "support")
        require(self.y.min() >= 0 and self.y.max() < self.c, "labels")
        require(type(count) is int and 1 <= count <= self.n
                and np.array_equal(np.unique(self.g), np.arange(count)), "missing group")
        h = np.asarray(features, dtype=np.float64)
        require(h.ndim == 2 and len(h) == self.n and h.shape[1] > 0
                and np.isfinite(h).all(), "features")
        self.x = np.column_stack((h, np.ones(self.n)))
        self.p = self.x.shape[1]
        self.m = count
        self.members = [np.flatnonzero(self.g == i) for i in range(count)]
        self.one = np.eye(self.c)[self.y]
        self.r = softmax_ce(self.z, self.y)[0] - self.one
        self.energy = self.sums(np.square(self.r).sum(axis=1))
        require(self.energy.min() > 0, "zero residual energy")
        self.total = self.energy.sum()
        self.correct = self.z.argmax(axis=1) == self.y
        self.margin = self.correct[:, None] & (self.one == 0)
        targets = []
        for arm in (self.z, *controls):
            v = np.asarray(arm, dtype=np.float64)
            require(v.shape == self.z.shape and np.isfinite(v).all(), "control")
            targets.append(self.sums(softmax_ce(v, self.y)[1]))
        self.target = np.minimum.reduce(targets)
        self.xx = (self.x[:, :, None] * self.x[:, None, :]).reshape(self.n, -1)

    def sums(self, v):
        return np.bincount(self.g, weights=v, minlength=self.m)

    def values(self, d):
        shift = self.x @ d
        trial = self.z + shift
        prob, loss = softmax_ce(trial, self.y)
        q = self.sums((self.r * shift + 0.25 * shift * shift).sum(axis=1))
        global_penalty = (q.sum() + 0.5 * np.square(d).sum()) / self.total
        error = (self.sums(loss) - self.target) / self.energy
        wrong = trial - trial[np.arange(self.n), self.y, None]
        terms = np.r_[q / self.energy, global_penalty, error, wrong[self.margin]]
        require(np.isfinite(terms).all(), "invalid objective")
        return terms, shift, prob

    def blocks(self, weights):
        m = self.m
        b = weights[:m] / self.energy
        t = weights[m] / self.total
        e = weights[m + 1:2 * m + 1] / self.energy
        q = np.zeros_like(self.z)
        q[self.margin] = weights[2 * m + 1:]
        return b, t, e, q

    def smooth(self, d, tau, derivatives=False):
        f, shift, prob = self.values(d)
        top = float(f.max())
        raw = np.exp((f - top) / tau)
        norm = raw.sum()
        w = raw / norm
        reg = 1e-6
        value = top + tau * np.log(norm) + 0.5 * reg * np.square(d).sum()
        if not derivatives:
            return value
        b, t, e, q = self.blocks(w)
        row_b = b[self.g] + t
        row_e = e[self.g]
        a = self.r + 0.5 * shift
        c = prob - self.one
        grad_terms = row_b[:, None] * a + row_e[:, None] * c
        grad_terms += q - self.one * q.sum(axis=1, keepdims=True)
        grad = self.x.T @ grad_terms + t * d
        # Row-wise Hessians, plus margin-gradient outer products.
        eye = np.eye(self.c)
        block = 0.5 * row_b[:, None, None] * eye
        block += row_e[:, None, None] * (prob[:, :, None] * eye
                                          - prob[:, :, None] * prob[:, None, :])
        gram = q[:, :, None] * eye
        gram += q.sum(axis=1)[:, None, None] * self.one[:, :, None] * eye
        gram -= q[:, :, None] * self.one[:, None, :]
        gram -= self.one[:, :, None] * q[:, None, :]
        block += gram / tau
        h = block.reshape(self.n, -1).T @ self.xx
        h = h.reshape(self.c, self.c, self.p, self.p).transpose(2, 0, 3, 1)
        h = h.reshape(d.size, d.size)
        h.flat[::d.size + 1] += t + reg
        # Curvature of the smooth maximum, excluding the margins above.
        jac = [(self.x[i].T @ a[i]) / self.energy[j] for j, i in enumerate(self.members)]
        jac.append((self.x.T @ a + d) / self.total)
        jac.extend((self.x[i].T @ c[i]) / self.energy[j] for j, i in enumerate(self.members))
        jac = np.array(jac).reshape(len(jac), -1)
        h += (jac.T @ (w[:len(jac), None] * jac) - np.outer(grad, grad)) / tau
        return value, grad + reg * d, 0.5 * (h + h.T), w

    def propose(self):
        """Only the last continuous iterate is returned. No native scoring here."""
        d = np.zeros((self.p, self.c))
        trace = []
        with np.errstate(over="raise", divide="raise", invalid="raise", under="ignore"):
            for level in range(1, 8):
                tau = 10.0 ** -level
                moves, probes = 0, 0
                for _ in range(15):
                    val, grad, h, _ = self.smooth(d, tau, True)
                    step = np.linalg.solve(h, -grad.ravel()).reshape(d.shape)
                    gain = float(-(grad * step).sum())
                    require(gain >= -1e-12 and np.isfinite(step).all(), "invalid direction")
                    if gain <= 1e-12 or np.max(np.abs(step)) <= 1e-12:
                        break
                    for p in range(24):
                        rate = 2.0 ** -p
                        probes += 1
                        trial = d + rate * step
                        if self.smooth(trial, tau) <= val - 1e-4 * rate * gain:
                            moves += 1
                            d = trial
                            break
                    else:
                        break
                trace.append(dict(level=level, moves=moves, probes=probes,
                                  worst=float(self.values(d)[0].max())))
        _, grad, _, w = self.smooth(d, tau, True)
        final, _, _ = self.values(d)
        return d, w, dict(steps=trace, gradient_norm=float(np.linalg.norm(grad)),
                          max_quadratic=float(final[:self.m + 1].max()),
                          max_loss_gap=float(final[self.m + 1:2 * self.m + 1].max()),
                          max_correct_margin=float(final[2 * self.m + 1:].max())
                          if self.correct.any() else None)
