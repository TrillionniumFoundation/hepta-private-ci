"""Independent direct path enumeration using Decimal exponentials and logarithms."""

from decimal import Decimal, localcontext
from itertools import product


def decimal_paths(graph, policy, node, budget, probability=Decimal(1),
                  accumulated=Decimal(0), discount=Decimal(1), spent=0):
    """Enumerate original outcomes; this does not call a CE/Bellman implementation."""
    if node is None:
        return [(probability, accumulated, spent)]
    action = next(a for a in graph[node] if a.name == policy[node])
    result = []
    for atom in action.atoms:
        if atom.cost > budget:
            raise ValueError("policy exceeds a realized path budget")
        result.extend(decimal_paths(
            graph, policy, atom.successor, budget - atom.cost,
            probability * Decimal(str(atom.probability)),
            accumulated + discount * Decimal(str(atom.reward)),
            discount * Decimal(str(atom.discount)), spent + atom.cost))
    return result


def direct(graph, policy, budget, eta):
    with localcontext() as ctx:
        ctx.prec = 70
        rows = decimal_paths(graph, policy, "root", budget)
        assert sum(row[0] for row in rows) == 1
        risk = Decimal(str(eta))
        if risk == 0:
            value = sum(p * r for p, r, _ in rows)
        else:
            value = -sum(p * (-risk * r).exp() for p, r, _ in rows).ln() / risk
        return value, rows


def policies(graph):
    nodes = tuple(graph)
    for choices in product(*(tuple(a.name for a in graph[n]) for n in nodes)):
        yield dict(zip(nodes, choices, strict=True))


def best_direct(graph, budget, eta):
    admissible = []
    for policy in policies(graph):
        try:
            value, rows = direct(graph, policy, budget, eta)
        except ValueError:
            continue
        admissible.append((value, policy, rows))
    if not admissible:
        raise ValueError("no feasible direct policy")
    return max(admissible, key=lambda item: item[0]), admissible
