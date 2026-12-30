"""Exact recovery of a labeled, simple undirected graph from integer row moments.

The decoder only sees degrees, an original-row moment callback, and (optionally)
a trusted prior graph plus *upper bounds* on its drift. Labels are 1 through n.
No third-party packages. See graph_delta.md for assumptions and proofs.
"""
from fractions import Fraction


class Refusal(ValueError):
    """The row order cap, supplied bounds or observations do not permit recovery."""


def _rows(n, edges):
    out = [set() for _ in range(n + 1)]
    for u, v in edges:
        if not (type(u) is type(v) is int and 1 <= u <= n and 1 <= v <= n
                and u != v and v not in out[u]):
            raise ValueError("invalid or repeated undirected edge")
        out[u].add(v)
        out[v].add(u)
    return out


def _pow_sum(labels, k):
    return sum(x ** k for x in labels)


def _integer_solve(matrix):
    """Unique integer solution to tiny nonsingular augmented system, else None."""
    a = [list(map(Fraction, row)) for row in matrix]
    for i in range(len(a)):
        j = next((j for j in range(i, len(a)) if a[j][i]), None)
        if j is None:
            return None
        a[j], a[i] = a[i], a[j]
        pivot = a[i][i]
        a[i] = [x / pivot for x in a[i]]
        for j in range(len(a)):
            if j != i and a[j][i]:
                a[j] = [x - a[j][i] * y for x, y in zip(a[j], a[i])]
    if any(row[-1].denominator != 1 for row in a):
        return None
    return [int(row[-1]) for row in a]


def _roots(coeffs, allowed):
    # coeffs of P(z)=prod(1-x*z) are descending coefficients of X^d P(1/X).
    if len(coeffs) == 1:
        return set()
    roots = set()
    for x in allowed:
        value = 0
        for c in coeffs:
            value = x * value + c
        if not value:
            roots.add(x)
    return roots


def _propose(delta, j, moments, old, available):
    """Recover additions and deletions from their signed powers. None rejects j."""
    a, b = max(delta, 0) + j, max(-delta, 0) + j
    h = [1]
    for k in range(1, a + b + 1):
        q, r = divmod(-sum(moments[t - 1] * h[k - t] for t in range(1, k + 1)), k)
        if r:
            return None
        h.append(q)
    matrix = [[h[k - t] if t <= k else 0 for t in range(1, b + 1)] + [-h[k]]
              for k in range(a + 1, a + b + 1)]
    denominator = _integer_solve(matrix)
    if denominator is None:
        return None
    q = [1] + denominator
    p = [sum(q[t] * h[k - t] for t in range(min(k, b) + 1)) for k in range(a + 1)]
    add = _roots(p, available - old)
    drop = _roots(q, old)
    if len(add) != a or len(drop) != b:
        return None
    for k, expected in enumerate(moments, 1):
        if _pow_sum(add, k) - _pow_sum(drop, k) != expected:
            return None
    return (old - drop) | add


def recover(degrees, moment, *, old=None, max_changes=None, local_limit=None,
            strict_min=True, order_cap=5):
    """Return a frozenset of canonical pairs or raise Refusal.

    degrees[i-1] is the NEW degree. moment(i,k) returns the NEW graph's raw kth
    power sum at label i. max_changes bounds |old XOR new| in EDGES. local_limit
    bounds the number of changed incident edges at EACH vertex. A false promise
    can be undetectable. With no old graph, run minimum-degree Newton peeling.
    strict_min=False also permits certified small signed rows on dense cores.
    """
    n = len(degrees)
    if not 1 <= n <= 256 or not (type(order_cap) is int and 0 <= order_cap <= 5):
        raise ValueError("n or order cap outside domain")
    if any(type(d) is not int or not 0 <= d < n for d in degrees) or sum(degrees) % 2:
        raise Refusal("invalid degree sequence")
    if old is None and (max_changes is not None or local_limit is not None):
        raise ValueError("drift bounds require a prior graph")
    for limit in (max_changes, local_limit):
        if limit is not None and (type(limit) is not int or limit < 0):
            raise ValueError("nonnegative integer drift bounds required")
    old_rows = _rows(n, () if old is None else old)
    budget = n * (n - 1) // 2 if max_changes is None else max_changes
    local = n - 1 if local_limit is None else local_limit
    # With initially balanced signed degrees, every endpoint of each changed
    # incident edge must have a second one. Thus 2*m >= 3*t_i, and m,t_i even.
    if old is not None and all(degrees[i - 1] == len(old_rows[i]) for i in range(1, n + 1)):
        local = min(local, 2 * ((budget - budget % 2) // 3))
    used = [0] * (n + 1)
    found = [set() for _ in range(n + 1)]
    asked = {}
    alive = set(range(1, n + 1))

    while alive:
        size = len(alive) - 1
        d = {i: degrees[i - 1] - len(found[i]) for i in alive}
        if min(d.values()) < 0 or max(d.values()) > size:
            raise Refusal("inconsistent residual degrees")
        delta = {i: d[i] - len(old_rows[i]) for i in alive}
        lower = sum(abs(x) for x in delta.values()) // 2
        # Number added minus number dropped has the same parity as total edits.
        budget -= (budget - sum(delta.values()) // 2) % 2
        imbalanced = sum(x != 0 for x in delta.values())
        if lower > budget or any(abs(delta[i]) + used[i] > local for i in alive):
            raise Refusal("insufficient drift bound")
        free = [i for i in alive if d[i] in (0, size)]
        if free:
            u = min(free)
            new = alive - {u} if d[u] else set()
        else:
            minimum = min(d.values())
            if (strict_min or old is None) and minimum > order_cap:
                raise Refusal("minimum residual degree exceeds cap")
            if old is not None and lower == 0 and budget < 4:
                # A nonempty balanced simple red/blue difference has >=4 edges.
                for i in alive:
                    found[i].update(old_rows[i])
                break

            def bounds(i):
                z = abs(delta[i])
                b0 = len(old_rows[i])
                # Outside i, at least t_i-R changed neighbors need >=2 edits,
                # where R counts the other vertices of nonzero signed degree.
                others = imbalanced - (z > 0)
                limit = min(b0 - max(-delta[i], 0), size - b0 - max(delta[i], 0),
                            (min(budget, local - used[i]) - z) // 2,
                            budget - lower, (budget - lower - z + others) // 3)
                if limit < 0:
                    raise Refusal("inconsistent signed endpoint bounds")
                return limit

            # Prefer known drift, then smaller worst-case row expense.
            # When all degrees agree, test a high degree row to cover more edges.
            pool = [i for i in alive if (not strict_min and old is not None)
                    or d[i] == minimum]
            limits = {i: bounds(i) for i in pool}
            costs = {i: min(d[i], abs(delta[i]) + 2 * limits[i]) for i in pool}
            eligible = [i for i in pool if costs[i] <= order_cap]
            if not eligible:
                raise Refusal("no certified residual row within cap")
            u = min(eligible, key=lambda i: (costs[i] > 0, delta[i] == 0,
                                             costs[i], -d[i], i))
            prev = old_rows[u]
            available = alive - {u}
            raw = []

            def read(count):
                while len(raw) < count:
                    k = len(raw) + 1
                    if k > order_cap:
                        raise Refusal("order cap")
                    value = moment(u, k)
                    if type(value) is not int or value < 0:
                        raise Refusal("invalid raw moment")
                    asked[u, k] = value
                    raw.append(value - _pow_sum(found[u], k))

            new = None
            if old is not None:
                for j in range(limits[u] + 1):
                    k = abs(delta[u]) + limits[u] + j
                    if k >= d[u]:
                        break  # ordinary Newton costs no more, reuse the prefix
                    read(k)
                    signed = [v - _pow_sum(prev, t) for t, v in enumerate(raw, 1)]
                    new = _propose(delta[u], j, signed, prev, available)
                    if new is not None:
                        break
            if new is None and d[u] <= order_cap:
                read(d[u])
                new = _propose(d[u], 0, raw, set(), available)
            if new is None:
                raise Refusal("no consistent integer row")

        changes = new ^ old_rows[u]
        budget -= len(changes)
        used[u] += len(changes)
        for v in changes:
            used[v] += 1
        if budget < 0 or used[u] > local or any(used[v] > local for v in changes):
            raise Refusal("drift bound exceeded")
        for v in new:
            found[u].add(v)
            found[v].add(u)
        for v in old_rows[u]:
            old_rows[v].remove(u)
        alive.remove(u)

    if any(len(found[i]) != degrees[i - 1] or any(i not in found[v] for v in found[i])
           for i in range(1, n + 1)):
        raise Refusal("failed final degree or symmetry check")
    if any(_pow_sum(found[i], k) != value for (i, k), value in asked.items()):
        raise Refusal("failed final raw moment check")
    return frozenset((i, v) for i in range(1, n + 1) for v in found[i] if i < v)
