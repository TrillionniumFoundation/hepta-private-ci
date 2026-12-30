"""Minimum-degree graph peeling with no drift promise. Python standard library.

An old graph is only a proposal. A sign separator or unique finite subset must
certify a row before acceptance. See graph_cert.md for proofs and cost scope.
"""
from functools import lru_cache
from itertools import combinations


class Refusal(ValueError):
    """Impossible observation, or residual minimum degree above five."""


def _sum(xs, k):
    return sum(x ** k for x in xs)


def _matches(xs, powers):
    return all(_sum(xs, k) == p for k, p in enumerate(powers, 1))


def separator(labels, old):
    """Ascending integer coefficients. Negative on old, positive elsewhere.

    labels must be strictly increasing. Each adjacent change gets a midpoint
    root. No midpoint is itself a feasible label.
    """
    coeff = [-1 if labels[0] in old else 1]
    for x, y in zip(labels, labels[1:]):
        if (x in old) != (y in old):
            out = [0] * (len(coeff) + 1)
            for j, c in enumerate(coeff):
                out[j] += (x + y) * c
                out[j + 1] -= 2 * c
            coeff = out
    return coeff


def _newton(labels, powers):
    """Monic polynomial from Newton identities, roots restricted to labels."""
    coeff = [1]
    for k in range(1, len(powers) + 1):
        q, r = divmod(-sum(coeff[k-t] * powers[t-1] for t in range(1, k+1)), k)
        if r:
            raise Refusal("nonintegral Newton coefficient")
        coeff.append(q)
    out = []
    for x in labels:
        v = 0
        for c in coeff:
            v = v * x + c
        if v == 0:
            out.append(x)
    if len(out) != len(powers) or not _matches(out, powers):
        raise Refusal("no distinct integer roots consistent with observations")
    return tuple(out)


def _unique_sum(labels, d, total):
    """Unique d-subset of given sum, None for ambiguity. Store two bitsets."""
    if total < sum(labels[:d]) or total > sum(labels[-d:]):
        raise Refusal("impossible first moment")
    if total == sum(labels[:d]):
        return labels[:d]
    if total == sum(labels[-d:]):
        return labels[-d:]
    reachable = [1] + [0] * d
    multiple = [0] * (d + 1)
    history = []
    mask = (1 << (total + 1)) - 1
    for i, v in enumerate(labels):
        history.append(tuple(reachable))
        for r in range(min(d, i + 1), 0, -1):
            inc = (reachable[r - 1] << v) & mask
            multiple[r] |= (multiple[r - 1] << v) & mask | (reachable[r] & inc)
            reachable[r] |= inc
        if multiple[d] >> total:
            return None
    if not reachable[d] >> total:
        raise Refusal("no subset matches first moment")
    out = []
    for i in range(len(labels) - 1, -1, -1):
        if (history[i][d] >> total) & 1:
            continue
        v = labels[i]
        out.append(v)
        total -= v
        d -= 1
        if d == 0:
            break
    return tuple(reversed(out))


@lru_cache(maxsize=1)
def _gaps():
    """All positive consecutive gaps fitting three distinct labels in 1..256."""
    index = {}
    for x in range(1, 255):
        for y in range(1, 256 - x):
            index.setdefault(x*x + x*y + y*y, []).append((x, y))
    return index


def _unique_tail(labels, d, powers):
    """All d-subsets matching 2..d-1 moments via the last triple's gap identity."""
    first, second = powers[:2]
    # A fresh row occupying one interval (or both extremes) has <=2 sign
    # changes. The first two moments already certify it, even without a prior.
    if len(powers) == 2:
        lo, hi = 0, len(labels) - d
        while lo <= hi:
            mid = (lo + hi) // 2
            row = labels[mid:mid + d]
            s = sum(row)
            if s == first and _sum(row, 2) == second:
                return row
            if s < first:
                lo = mid + 1
            else:
                hi = mid - 1
        for r in range(1, d):
            row = labels[:r] + labels[-(d - r):]
            if sum(row) == first and _sum(row, 2) == second:
                return row
    allowed = set(labels)
    index = _gaps()
    witness = None
    for head in combinations(labels[:-3], d - 3):
        last = head[-1] if head else 0
        s = first - sum(head)
        if s < 3*last + 6 or s > 3*labels[-1] - 3:
            continue
        t = second - sum(v*v for v in head)
        twice = 3*t - s*s
        if twice <= 0 or twice & 1:
            continue
        for x, y in index.get(twice // 2, ()):
            a, r = divmod(s - 2*x - y, 3)
            if r or a <= last or a not in allowed:
                continue
            b, c = a + x, a + x + y
            if b not in allowed or c not in allowed:
                continue
            candidate = head + (a, b, c)
            if any(_sum(candidate, k) != p for k, p in enumerate(powers[2:], 3)):
                continue
            if witness is not None:
                return None
            witness = candidate
    if witness is None:
        raise Refusal("no subset matches prefix")
    return witness


def _row(labels, d, read, proposal, method):
    """Same row order throughout. read(k) yields kth residual moment."""
    poly = None
    if proposal is not None and len(proposal) == d and method in ("separator", "hybrid"):
        poly = separator(labels, proposal)
    prefix = []
    for k in range(1, d + 1):
        p = read(k)
        prefix.append(p)
        if k == d:
            return _newton(labels, prefix), "newton"
        if poly is not None and len(poly) == k + 1:
            # Sum(P) equality, checked from the measured power prefix.
            measured = d * poly[0] + sum(c * q for c, q in zip(poly[1:], prefix))
            proposed = sum(c * _sum(proposal, r) for r, c in enumerate(poly))
            if measured == proposed:
                return tuple(sorted(proposal)), "separator"
        if method in ("exact", "hybrid"):
            candidate = (_unique_sum(labels, d, p) if k == 1
                         else _unique_tail(labels, d, prefix))
            if candidate is not None:
                return candidate, "unique"
    raise Refusal("empty residual row passed to query engine")


def recover(degrees, moment, *, old=None, method="hybrid", stats=None):
    """Recover canonical undirected edges from current degrees and raw moments.

    Pass method='static' for ordinary Newton, 'separator' for prior-only signed
    separation + Newton, 'exact' for finite subset certification without a prior,
    or 'hybrid' for the latter with a separator shortcut. No trusted drift.
    Optional stats is an output dictionary with aggregate termination counts.
    """
    if method not in ("static", "separator", "exact", "hybrid"):
        raise ValueError("unknown method")
    n = len(degrees)
    if not 1 <= n <= 256:
        raise ValueError("n outside 1..256")
    if any(type(d) is not int or not 0 <= d < n for d in degrees) or sum(degrees) % 2:
        raise Refusal("invalid degrees")
    prior = None
    if old is not None and method in ("separator", "hybrid"):
        prior = [set() for _ in range(n+1)]
        for a, b in old:
            if not (type(a) is type(b) is int and 1 <= a <= n and 1 <= b <= n
                    and a != b and b not in prior[a]):
                raise ValueError("invalid prior edge")
            prior[a].add(b)
            prior[b].add(a)
    counts = dict(forced=0, separator=0, unique=0, newton=0)
    alive = set(range(1, n + 1))
    neighbors = [set() for _ in range(n + 1)]
    calls = {}
    while alive:
        top = len(alive) - 1
        ds = {i: degrees[i - 1] - len(neighbors[i]) for i in alive}
        if min(ds.values()) < 0 or max(ds.values()) > top:
            raise Refusal("inconsistent residual degrees")
        forced = [i for i in alive if ds[i] in (0, top)]
        if forced:
            i = min(forced)
            new = alive - {i} if ds[i] else set()
            route = "forced"
        else:
            i = min(alive, key=lambda v: (ds[v], v))
            d = ds[i]
            if d > 5:
                raise Refusal("minimum residual degree exceeds five")
            labels = tuple(sorted(alive - {i}))
            proposal = None if prior is None else prior[i] & alive

            def read(k):
                value = moment(i, k)
                if type(value) is not int or not 0 <= value <= degrees[i-1] * n**k:
                    raise Refusal("invalid raw moment")
                calls[i, k] = value
                residual = value - _sum(neighbors[i], k)
                if not 0 < residual <= d * n**k:
                    raise Refusal("invalid residual moment")
                return residual

            new, route = _row(labels, d, read, proposal, method)
        counts[route] += 1
        for j in new:
            neighbors[i].add(j)
            neighbors[j].add(i)
        alive.remove(i)
    if not all(len(neighbors[i]) == degrees[i-1] for i in range(1, n+1)):
        raise Refusal("final degree check failed")
    if any(_sum(neighbors[i], k) != v for (i, k), v in calls.items()):
        raise Refusal("raw moment replay failed")
    if stats is not None:
        stats.update(counts)
    return frozenset((i, j) for i in range(1, n+1) for j in neighbors[i] if i < j)
