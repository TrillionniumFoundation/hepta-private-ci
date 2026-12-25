"""Exact necessary conditions for the declared real affine greedy score model."""
from fractions import Fraction as F


def block(action):
    return action if action in (1,2,3) else 0


def excluded(rhs, norm_squared, radius_squared, strict):
    assert norm_squared >= 0 and radius_squared >= 0
    if norm_squared == 0:
        return rhs > 0 or (strict and rhs == 0)
    if rhs < 0:
        return False
    return rhs*rhs > radius_squared*norm_squared or (
        strict and rhs >= 0 and rhs*rhs == radius_squared*norm_squared)


def alias_add(edges, winner, other, rhs, strict, witness):
    """x_w-x_o >= rhs; strict inequalities use an infinitesimal negative edge."""
    pair = (block(winner),block(other))
    weight = (-rhs,-int(strict))
    previous = edges.get(pair)
    if previous is None or weight < previous[0]:
        edges[pair] = (weight,witness)


def alias_cycle(edges):
    """Four-node exact lexicographic Bellman-Ford; strict zero cycles reject."""
    distance = [(F(0),0)]*4
    predecessor = [None]*4
    changed = None
    for _ in range(4):
        changed = None
        for (u,v),(weight,witness) in edges.items():
            candidate = (distance[u][0]+weight[0],distance[u][1]+weight[1])
            if candidate < distance[v]:
                distance[v] = candidate
                predecessor[v] = (u,witness)
                changed = v
        if changed is None:
            return None
    cursor = changed
    for _ in range(4):
        assert predecessor[cursor] is not None
        cursor = predecessor[cursor][0]
    start = cursor
    cycle = []
    cycle_weight = (F(0),0)
    while True:
        parent,witness = predecessor[cursor]
        weight = edges[(parent,cursor)][0]
        cycle_weight = (cycle_weight[0]+weight[0],cycle_weight[1]+weight[1])
        cycle.append(dict(source=parent,target=cursor,witness=witness))
        cursor = parent
        if cursor == start:
            break
        assert len(cycle) <= 4
    assert cycle_weight < (F(0),0)
    return cycle


def gap_category(low, high, small):
    assert low <= high
    if low == high == 0:
        return 'proved_zero_gap'
    if high == 0:
        return 'proved_zero_using_teacher_optimality'
    if low > 0:
        if high <= small:
            return 'proved_positive_at_most_threshold'
        if low > small:
            return 'proved_positive_above_threshold'
        return 'proved_positive_threshold_boundary'
    return 'interval_does_not_resolve_zero'


def qualification():
    assert not excluded(F(1),F(1),F(1),False)
    assert excluded(F(1),F(1),F(1),True)
    assert excluded(F(2),F(1),F(1),False)
    assert not excluded(F(-2),F(1),F(1),True)
    assert excluded(F(0),F(0),F(1),True)
    assert not excluded(F(0),F(0),F(1),False)
    assert excluded(F(1),F(0),F(1),False)
    assert not excluded(F(-1),F(0),F(1),True)
    edges = {}
    alias_add(edges,1,2,F(0),False,'a')
    alias_add(edges,2,1,F(0),False,'b')
    assert alias_cycle(edges) is None
    alias_add(edges,2,1,F(0),True,'b_strict')
    assert alias_cycle(edges) is not None
    edges = {}
    alias_add(edges,1,0,F(1),False,'lower')
    alias_add(edges,0,1,F(-1),False,'upper')
    assert alias_cycle(edges) is None
    alias_add(edges,0,1,F(-1),True,'strict_upper')
    assert alias_cycle(edges) is not None
    edges = {}
    alias_add(edges,1,2,F(1),False,'12')
    alias_add(edges,2,3,F(1),False,'23')
    alias_add(edges,3,1,F(-1),False,'31')
    assert alias_cycle(edges) is not None
    assert gap_category(F(0),F(0),F(1,1024)) == 'proved_zero_gap'
    assert gap_category(F(-1,1024),F(1,1024),F(1,1024)) == 'interval_does_not_resolve_zero'
    return dict(halfspace_boundary_cases=8,alias_systems=5,gap_categories=2,
                new_worlds=0,new_models=0,new_gradients=0)
