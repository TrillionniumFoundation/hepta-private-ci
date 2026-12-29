"""Exact physical fixed points for registered self-plus-next HCSN rings.

The global admission profile permits other routing graphs; this experiment's
solver explicitly refuses them instead of silently using the ring formula.
"""
from fractions import Fraction as F

from .scalable_circuit import Q, checked_contract, checked_version


def _cycle(slope, offset):
    count = len(slope)
    product, total = F(1), F(0)
    for a, b in zip(slope, offset):
        total += product*b
        product *= a
    if not 0 <= product < 1:
        raise ArithmeticError("cycle_product_not_contractive")
    result = [total/(1-product)]+[F(0)]*(count-1)
    for i in range(count-1, 0, -1):
        result[i] = slope[i]*result[(i+1) % count]+offset[i]
    if any(result[i] != slope[i]*result[(i+1) % count]+offset[i] for i in range(count)):
        raise ArithmeticError("cycle_exact_residual")
    return tuple(result)


def ring_fixed_point(contract, version):
    contract = checked_contract(contract)
    version = checked_version(contract, version)
    count = contract.cells
    for i, row in enumerate(version.peers):
        if any(row[j] for j in range(count) if j not in (i, (i+1) % count)):
            raise ValueError("fixed_point_solver_requires_registered_ring")
    ready_slope, ready_offset = [], []
    for i in range(count):
        _, _, _, da, ra = contract.local(i)
        own, peer = version.peers[i][i], version.peers[i][(i+1) % count]
        denominator = Q*Q-da*own
        if denominator <= 0:
            raise ArithmeticError("ready_elimination_denominator")
        ready_slope.append(F(da*peer, denominator))
        ready_offset.append(F(ra*Q, denominator))
    ready = _cycle(ready_slope, ready_offset)
    boundary_slope, boundary_offset = [], []
    for i in range(count):
        db, g, rb, _, _ = contract.local(i)
        own, peer = version.peers[i][i], version.peers[i][(i+1) % count]
        denominator = Q*Q-db*own
        if denominator <= 0:
            raise ArithmeticError("boundary_elimination_denominator")
        mixed_ready_numerator = own*ready[i]+peer*ready[(i+1) % count]
        boundary_slope.append(F(db*peer, denominator))
        boundary_offset.append((g*mixed_ready_numerator+rb*Q)/denominator)
    boundary = _cycle(boundary_slope, boundary_offset)
    point = tuple(x for pair in zip(boundary, ready) for x in pair)
    if not all(0 <= x <= 1 for x in point):
        raise ArithmeticError("fixed_point_domain")
    for i in range(count):
        b, a = (sum((F(version.peers[i][j], Q)*point[2*j+r]
                     for j in range(count)), F(0)) for r in range(2))
        db, g, rb, da, ra = (F(word, Q) for word in contract.local(i))
        if point[2*i:2*i+2] != (db*b+g*a+rb, da*a+ra):
            raise ArithmeticError("original_global_operator_residual")
    return point
