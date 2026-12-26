"""Inverse search over stored words, under componentwise monotone activation."""
from storage import (np, KEYS, TYPES, forward, serial, activate, replace,
                     encode, decode, store)

S = 1 << 20
A, B = 41944, 125829


def lower_bound(left, right, predicate):
    """First true element or right+1, for independent nondecreasing predicates."""
    a, b = left.copy(), right + 1
    while np.any(a < b):
        m = (a + b) // 2
        yes = predicate(np.minimum(m, right))
        b = np.where(yes, m, b)
        a = np.where(yes, a, np.minimum(m+1, b))
    return a


def corrupt(r, d, kind):
    return store(np.asarray(r, dtype=np.float64) + d / S, kind)


def valid_words(lo, hi, q, ds, kind):
    """Return up to two witnesses (original code, injection integer) per interval.

    d is a *forward* injection. For narrow intervals, search admissible d per
    stored word. For wide intervals, search word bounds per admissible d.
    """
    a, b = (A, B) if ds == 1 else (-B, -A)
    if lo > hi:
        return []
    if hi - lo < 4096:
        r = np.arange(lo, hi+1, dtype=np.int64)
        vals = decode(r, kind)
        d = lower_bound(np.full_like(r, a), np.full_like(r, b),
                        lambda t: corrupt(vals, t, kind) >= q)
        ok = np.flatnonzero((d <= b) & (corrupt(vals, d, kind) == q))
        return [(int(r[i]), int(d[i])) for i in ok[:2]]
    # Even an interval crossing zero can contain billions of storage words.
    # Bound the number of probes by the size of the known dose grid instead.
    d = np.arange(a, b+1, dtype=np.int64)
    d = d[(corrupt(decode(lo, kind), d, kind) <= q) &
          (corrupt(decode(hi, kind), d, kind) >= q)]
    if not len(d):
        return []
    r = lower_bound(np.full_like(d, lo), np.full_like(d, hi),
                    lambda t: corrupt(decode(t, kind), d, kind) >= q)
    ok = np.flatnonzero((r <= hi) & (corrupt(decode(r, kind), d, kind) == q))
    if not len(ok):
        return []
    i = ok[0]
    result = [(int(r[i]), int(d[i]))]
    diff = ok[r[ok] != r[i]]
    if len(diff):
        j = diff[0]
        return result + [(int(r[j]), int(d[j]))]
    if r[i] < hi:
        same = np.flatnonzero(corrupt(decode(r[i]+1, kind), d[ok], kind) == q)
        if len(same):
            result.append((int(r[i]+1), int(d[ok[same[0]]])))
    return result


def mask_support(p, x, h, e, first):
    """All nonzero residual signs must agree for the same direction of repair."""
    sx = np.sign(x if first else h)
    inp = np.column_stack((sx, np.ones(len(sx), dtype=sx.dtype)))
    out = np.sign(p["w2"]) if first else np.eye(e.shape[1], dtype=e.dtype)
    score = (np.sign(e) @ out).T @ inp
    units, cols = np.nonzero(abs(score) == np.count_nonzero(e))
    # Forward injection has opposite sign to the needed repair.
    return units, cols, -np.sign(score[units, cols]).astype(np.int64)


class Search:
    def __init__(self, p, x, kind, obs, y, h, first):
        self.p, self.x, self.kind = p, x, kind
        self.obs, self.y, self.h, self.first = obs, y, h, first
        self.inputs = x if first else h
        self.key, self.bias = KEYS[:2] if first else KEYS[2:]
        self.w = np.column_stack((p[self.key], p[self.bias]))
        self.i = np.column_stack((self.inputs, np.ones(len(h), dtype=h.dtype)))
        self.out = p["w2"] if first else np.eye(y.shape[1], dtype=h.dtype)
        self.base = h[:, None, :] * p["w2"]

    def changed(self, rows, units, cols, trial):
        # Trial has one word per candidate. Recompute exact products and all
        # ordered additions for the changed unit, then the affected output(s).
        ar = np.arange(len(units))
        prod = self.i[rows][None, :, :] * self.w[units, None, :]
        prod[ar, :, cols] = self.i[rows][:, cols].T * trial[:, None]
        pre = serial(prod[..., :-1], prod[..., -1])
        if self.first:
            upd = activate(pre, self.kind)
            a = np.broadcast_to(self.base[rows],
                                (len(units), len(rows), *self.base.shape[1:])).copy()
            a[ar, :, :, units] = upd[:, :, None] * self.out[:, units].T[:, None, :]
            raw = serial(a, self.p["b2"])
        else:
            # Other channels must already match by the sign-support filter.
            raw = pre[..., None]
        return store(raw, self.obs)

    def constrain(self, rows, units, cols, l, r):
        x = self.i[rows][:, cols].T
        if self.first:
            signs = np.sign(x[:, :, None] * np.sign(self.out[:, units].T[:, None, :]))
            goal = self.y[rows][None, :, :]
        else:
            signs = np.sign(x[:, :, None])
            goal = self.y[rows][:, units].T[:, :, None]

        def ge(codes, upper):
            actual = self.changed(rows, units, cols, decode(codes, self.kind))
            # A structurally constant component always matches by mask_support.
            if upper:
                return (((actual - goal)*signs) > 0).any((1, 2))
            return (((actual - goal)*signs) >= 0).all((1, 2))

        low = lower_bound(l, r, lambda t: ge(t, False))
        high = lower_bound(l, r, lambda t: ge(t, True)) - 1
        return low, high

    def possibilities(self, err):
        p, kind = self.p, self.kind
        units, cols, ds = mask_support(p, self.x, self.h, err, self.first)
        if not len(units):
            return
        v = self.w[units, cols]
        start = np.full_like(units, int(encode(-1.25, kind)))
        end = -start
        # q=store(r+d/S). Relax the dose grid to its real interval to prune.
        ld = np.where(ds == 1, A, -B)
        ud = np.where(ds == 1, B, -A)
        l = lower_bound(start, end, lambda r: corrupt(decode(r, kind), ud, kind) >= v)
        r = lower_bound(start, end, lambda r: corrupt(decode(r, kind), ld, kind) > v) - 1
        order = np.argsort(-np.max(abs(err), axis=1), kind="stable")
        for rows in [order[:1], order[1:3], order[3:]]:
            if not len(rows):
                continue
            l, r = self.constrain(rows, units, cols, l, r)
            keep = l <= r
            if not np.any(keep):
                return
            units, cols, ds, v, l, r = [a[keep] for a in (units, cols, ds, v, l, r)]
        for u, j, sign, q, lo, hi in zip(units, cols, ds, v, l, r):
            name, ix = ((self.bias, (int(u),)) if j == self.inputs.shape[1]
                        else (self.key, (int(u), int(j))))
            for word, dose in valid_words(lo, hi, q, sign, kind):
                val = float(decode(word, kind))
                assert corrupt(val, dose, kind) == p[name][ix]
                yield (name, ix, val), dose


def solve(p, x, target, kind, obs):
    """At most two replayed words; one only if exhaustive within the profile."""
    if kind not in TYPES or obs not in TYPES:
        raise ValueError("unknown storage")
    if any(v.dtype != np.float32 or not np.isfinite(v).all()
           or np.max(abs(v)) > 1 or not np.array_equal(v, store(v, kind))
           for v in p.values()):
        raise ValueError("bad current weight")
    if x.ndim != 2 or len(x) == 0 or not np.isfinite(x).all() or np.max(abs(x)) > 1:
        raise ValueError("bad input")
    x = store(x, kind)
    raw, h, _ = forward(p, x, kind)
    if target.shape != raw.shape or not np.isfinite(target).all() or not np.array_equal(
            target, store(target, obs)):
        raise ValueError("bad reference")
    err = target - store(raw, obs)
    if not np.any(err):
        return "silent", []
    witnesses = []
    for first in (False, True):
        search = Search(p, x, kind, obs, target, h, first)
        for proposal, dose in search.possibilities(err):
            replay = forward(replace(p, proposal, kind), x, kind)[0]
            if not np.array_equal(store(replay, obs), target):
                return "inconsistent", []
            witnesses.append((proposal, dose))
            if len(witnesses) > 1:
                return "ambiguous", witnesses
    return ("unique" if witnesses else "empty"), witnesses
