"""Reference rational endpoint-budget solver and a separate witness verifier.

These routines verify supplied interaction bounds. They do not authenticate an
owner, derive statistical bounds, or implement production circuit adoption.
"""

from collections import deque
from fractions import Fraction


def rational(value):
    if type(value) not in (int, Fraction):
        raise TypeError("exact int or Fraction required")
    return Fraction(value)


def normalized(capacities, demands):
    caps = tuple(rational(x) for x in capacities)
    if any(x < 0 for x in caps):
        raise ValueError("negative vertex capacity")
    edges = {}
    for pair, value in demands.items():
        if (type(pair) is not tuple or len(pair) != 2
                or any(type(i) is not int for i in pair)):
            raise ValueError("canonical integer endpoint pair required")
        i, j = pair
        if not 0 <= i < j < len(caps):
            raise ValueError("edge endpoints must satisfy 0 <= i < j < n")
        value = rational(value)
        if value < 0:
            raise ValueError("negative interaction demand")
        edges[pair] = value
    return caps, edges


def verify_allocation(capacities, demands, allocation):
    """Check each edge exactly once and sum its shares at its two endpoints."""
    caps, edges = normalized(capacities, demands)
    if set(allocation) != set(edges):
        return False
    used = [Fraction(0) for _ in caps]
    for (i, j), demand in edges.items():
        shares = allocation[(i, j)]
        if type(shares) not in (tuple, list) or len(shares) != 2:
            return False
        try:
            first, second = (rational(x) for x in shares)
        except TypeError:
            return False
        if first < 0 or second < 0 or first + second != demand:
            return False
        used[i] += first
        used[j] += second
    return all(value <= cap for value, cap in zip(used, caps))


def allocate(capacities, demands):
    """Edmonds–Karp reference solver; no linear-time solving claim is made."""
    caps, edges = normalized(capacities, demands)
    edge_order = sorted(edges)
    total = sum(edges.values(), Fraction(0))
    source = 0
    vertex_start = 1 + len(edge_order)
    sink = vertex_start + len(caps)
    residual = [{} for _ in range(sink + 1)]

    def add_arc(u, v, amount):
        assert v not in residual[u] and u not in residual[v]
        residual[u][v] = amount
        residual[v][u] = Fraction(0)

    for k, (i, j) in enumerate(edge_order, start=1):
        add_arc(source, k, edges[(i, j)])
        add_arc(k, vertex_start + i, total)
        add_arc(k, vertex_start + j, total)
    for i, cap in enumerate(caps):
        add_arc(vertex_start + i, sink, cap)

    flow = Fraction(0)
    while flow < total:
        parent = {source: None}
        queue = deque([source])
        while queue and sink not in parent:
            u = queue.popleft()
            for v, amount in residual[u].items():
                if amount > 0 and v not in parent:
                    parent[v] = u
                    queue.append(v)
        if sink not in parent:
            return None
        amount = total - flow
        v = sink
        while v != source:
            u = parent[v]
            amount = min(amount, residual[u][v])
            v = u
        v = sink
        while v != source:
            u = parent[v]
            residual[u][v] -= amount
            residual[v][u] += amount
            v = u
        flow += amount

    allocation = {}
    for k, (i, j) in enumerate(edge_order, start=1):
        allocation[(i, j)] = (
            residual[vertex_start + i][k],
            residual[vertex_start + j][k],
        )
    if not verify_allocation(caps, edges, allocation):
        raise AssertionError("flow output fails the separate certificate check")
    return allocation
