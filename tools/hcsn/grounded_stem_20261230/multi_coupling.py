"""Exact finite-action checks for subset flips. Channels are bits 0 through n-1.

All rate certificates use rational arithmetic. Vertex enumeration and viability
are intended for small n. The sorted coupling and opposite cancellation rules
do not enumerate subsets. See multi_coupling.md for precise hypotheses.
"""
from fractions import Fraction as F
from functools import lru_cache
from itertools import combinations


def sign(x):
    return int(x > 0) - int(x < 0)


def bit(mask, i):
    return (mask >> i) & 1


def jump(a, m, i):
    return (1 - 2*bit(a, i)) * bit(m, i)


def _rates(q):
    q = tuple(map(F, q))
    if not q or min(q) < 0:
        raise ValueError("nonnegative rates required")
    return q


def marginals(n, action):
    return tuple(sum((r*bit(m, i) for m, r in action), F()) for i in range(n))


def overlap(action, i, j):
    return sum((r for m, r in action if bit(m, i) and bit(m, j)), F())


def _basic(q, cols):
    """Exact strictly positive solution for independent columns, else None."""
    p = len(cols)
    a = [[F(bit(m, i)) for m in cols] + [q[i]] for i in range(len(q))]
    for j in range(p):
        k = next((k for k in range(j, len(a)) if a[k][j]), None)
        if k is None:
            return None
        a[j], a[k] = a[k], a[j]
        a[j] = [x/a[j][j] for x in a[j]]
        for k in range(len(a)):
            if k != j and a[k][j]:
                a[k] = [x-a[k][j]*y for x, y in zip(a[k], a[j])]
    if any(row[-1] for row in a[p:]) or any(row[-1] <= 0 for row in a[:p]):
        return None
    return tuple((m, a[j][-1]) for j, m in enumerate(cols))


@lru_cache(maxsize=128)
def _vertices(q):
    active = sum(1 << i for i, qi in enumerate(q) if qi)
    if not active:
        return ((),)
    masks = [m for m in range(1, 1 << len(q)) if m & active == m]
    out = []
    for size in range(1, active.bit_count() + 1):
        for cols in combinations(masks, size):
            union = 0
            for m in cols:
                union |= m
            if union == active:
                action = _basic(q, cols)
                if action is not None:
                    out.append(action)
    return tuple(out)


def vertices(q):
    """All extreme points of the nonnegative subset rates with marginals q."""
    return _vertices(_rates(q))


def independent(q):
    return tuple((1 << i, v) for i, v in enumerate(_rates(q)) if v)


def aligned(a, q, orientation):
    """Simultaneously maximize oriented pair covariances via nested jumps."""
    q = _rates(q)
    if len(orientation) != len(q) or set(orientation) - {-1, 1}:
        raise ValueError("a sign per channel required")
    out = []
    for direction in (-1, 1):
        group = [i for i, z in enumerate(orientation)
                 if z * (1 - 2*bit(a, i)) == direction and q[i]]
        previous = F()
        for rate in sorted({q[i] for i in group}):
            mask = sum(1 << i for i in group if q[i] >= rate)
            out.append((mask, rate - previous))
            previous = rate
    return tuple(out)


def cancel(a, q, orientation):
    """Cancel opposite oriented flips in pairs. Leave one-way singleton jumps."""
    residual = list(_rates(q))
    if len(orientation) != len(q) or set(orientation) - {-1, 1}:
        raise ValueError("a sign per channel required")
    up, down = [], []
    for i, z in enumerate(orientation):
        if residual[i]:
            (up if z*(1-2*bit(a, i)) > 0 else down).append(i)
    out = []
    while up and down:
        i, j = up[-1], down[-1]
        flow = min(residual[i], residual[j])
        out.append(((1 << i) | (1 << j), flow))
        residual[i] -= flow
        residual[j] -= flow
        if not residual[i]:
            up.pop()
        if not residual[j]:
            down.pop()
    return tuple(out) + independent(residual)


def pair_ok(a, m, q, goals):
    """(i,j,+1) wants maximal covariance, -1 minimal. Check a jump subset."""
    for i, j, direction in goals:
        if i == j or direction not in (-1, 1):
            raise ValueError("invalid pair requirement")
        take_max = (bit(a, i) == bit(a, j)) == (direction == 1)
        if not take_max:
            if bit(m, i) and bit(m, j):
                return False
        elif ((q[i] <= q[j] and bit(m, i) and not bit(m, j)) or
              (q[j] <= q[i] and bit(m, j) and not bit(m, i))):
            return False
    return True


def pair_action(a, q, goals):
    q = _rates(q)
    goals = tuple(goals)
    return next((action for action in vertices(q)
                 if all(pair_ok(a, m, q, goals) for m, _ in action)), None)


def laminar(q, saturated):
    """All pairs specified. Listed pairs overlap maximally, others not at all.

    Orient equal-rate inclusions by label to give a consistent forest.
    Returns an exact action or None; zero-rate vertices need no support.
    """
    q = _rates(q)
    ancestors = [set() for _ in q]
    for i, j in saturated:
        if not (0 <= i < len(q) and 0 <= j < len(q) and i != j):
            raise ValueError("invalid pair")
        if not q[i] or not q[j]:
            continue
        if (q[i], -i) > (q[j], -j):
            i, j = j, i
        ancestors[i].add(j)
    slack = list(q)
    for i, chain in enumerate(ancestors):
        if chain:
            parent = min(chain, key=lambda j: (q[j], -j))
            if chain != ancestors[parent] | {parent}:
                return None
            slack[parent] -= q[i]
    if min(slack) < 0:
        return None
    return tuple((sum(1 << j for j in ancestors[i] | {i}), r)
                 for i, r in enumerate(slack) if r)


def balanced_signs(n, goals):
    """Return signs realizing all signed edges, or None on a negative cycle."""
    edges = [[] for _ in range(n)]
    for i, j, direction in goals:
        if i == j or direction not in (-1, 1):
            raise ValueError("invalid signed edge")
        edges[i].append((j, direction))
        edges[j].append((i, direction))
    tau = [0]*n
    for root in range(n):
        if tau[root]:
            continue
        tau[root] = 1
        stack = [root]
        while stack:
            i = stack.pop()
            for j, direction in edges[i]:
                if not tau[j]:
                    tau[j] = tau[i]*direction
                    stack.append(j)
                elif tau[j] != tau[i]*direction:
                    return None
    return tuple(tau)


def role_ok(a, m, role):
    """Necessary and sufficient allowable support per equal-magnitude role.

    All physical flips have the same state-independent positive rate.
    """
    if not role or set(role) - {-1, 0, 1} or not any(role):
        raise ValueError("nonempty oriented role required")
    d = [x*(1-2*bit(a, i)) for i, x in enumerate(role)]
    move = sum(di*bit(m, i) for i, di in enumerate(d))
    return move in (0, sign(sum(d)))


def viable(n, roles):
    """Exact state elimination for sharing strictly convex homogeneous minima.

    Returns a closed stationary policy on all viable states plus successive
    layers of eliminated states. Symmetric physical hazards are 1/2.
    """
    roles = tuple(tuple(w) for w in roles)
    if any(len(w) != n for w in roles):
        raise ValueError("role length differs from n")
    available = vertices((F(1,2),)*n)
    options = {}
    for a in range(1 << n):
        valid = {m for m in range(1, 1 << n) if all(role_ok(a, m, w) for w in roles)}
        options[a] = [action for action in available if all(m in valid for m, _ in action)]
    keep = set(options)
    layers = []
    while True:
        policy = {}
        for a in sorted(keep):
            for action in options[a]:
                if all(a ^ m in keep for m, _ in action):
                    policy[a] = action
                    break
        lost = keep - set(policy)
        if not lost:
            return policy, tuple(layers)
        layers.append(tuple(sorted(lost)))
        keep.difference_update(lost)
