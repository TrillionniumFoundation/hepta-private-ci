"""Independent exact lifts into the three frozen finite references.

The full-state lift chooses one feasible coupling. It does not assume that the
original hidden slots were independent; the declared kernel and loss need only
the supplied marginal moments. No HIA/generator/native implementation is read.
"""

from fractions import Fraction as F
from itertools import product
import struct

from research.cell_system_audit_20261223.finite_future_v1.finite_future import (
    Belief, Edge, Hidden, Memory, Model, plan as finite_plan,
)
from research.cell_system_audit_20261223.moment_future_v1.moment_future import (
    MomentBelief, TagMoments, from_belief, plan as moment_plan,
)
from research.cell_system_audit_20261223.unnormalized_moment_v1.unnormalized_moment import (
    plan as unnormalized_plan,
)
from research.cell_system_audit_20261223.moment_h0_native_v1.reference import (
    transition as old_h0_transition,
)

from reference import B, K, index


def marginal(scale, valid, mean, second):
    """At most four integer atoms realize one valid conditional marginal."""
    m, s = F(mean, valid), F(second, valid)
    lower_integer = m.numerator // m.denominator
    remainder = m - lower_integer
    low = {lower_integer: 1 - remainder}
    if remainder:
        low[lower_integer + 1] = remainder
    lower_second = (2 * lower_integer + 1) * m - lower_integer * (lower_integer + 1)
    if lower_second == scale * scale:
        return tuple((value, weight) for value, weight in sorted(low.items()) if weight)
    alpha = (s - lower_second) / (scale * scale - lower_second)
    high = {-scale: F(scale - m, 2 * scale), scale: F(scale + m, 2 * scale)}
    mixed = {}
    for atoms, coefficient in ((low, 1 - alpha), (high, alpha)):
        for value, probability in atoms.items():
            mixed[value] = mixed.get(value, F(0)) + coefficient * probability
    result = tuple((value, probability) for value, probability in sorted(mixed.items()) if probability)
    if (len(result) > 4 or any(probability <= 0 for _, probability in result)
            or sum(probability for _, probability in result) != 1
            or sum(value * probability for value, probability in result) != m
            or sum(value * value * probability for value, probability in result) != s):
        raise AssertionError("independent integer-hull lift")
    return result


def declared_model(frame):
    edges = []
    for source, target, event, z in product(range(2), range(2), range(3), range(2)):
        coefficient = frame.weights[index(source, target, event, z)]
        if coefficient:
            observation, payload = frame.visible[z]
            edges.append(Edge(source, target, event, payload, observation, F(coefficient, frame.q)))
    return Model(tuple(edges), frame.scale)


def lift(frame):
    """Normalize a positive root and independently construct a finite posterior."""
    rows, atoms = [], {}
    total = frame.mass
    if not total:
        raise ValueError("the normalized lift needs positive mass")
    for tag, row in enumerate(frame.rows):
        w, vf, mf, sf, _, ml, sl = row
        if not w:
            continue
        rows.append(TagMoments(tag, tuple(F(value, total) for value in row)))
        if w != vf:
            atoms[Hidden(tag, Memory())] = F(w - vf, total)
        if vf:
            first = marginal(frame.scale, vf, mf, sf)
            latest = marginal(frame.scale, vf, ml, sl)
            for (x, px), (y, py) in product(first, latest):
                hidden = Hidden(tag, Memory(x, y, True))
                atoms[hidden] = F(vf, total) * px * py
    belief = Belief(tuple(sorted(atoms.items())))
    moments = MomentBelief(frame.scale, tuple(rows))
    if len(belief.mass) > 34 or from_belief(belief, frame.scale) != moments:
        raise AssertionError("full-state lift must reproduce all seven moments by tag")
    return belief, moments


def plans(frame, record=None):
    model = declared_model(frame)
    memory = Memory(frame.actual[0], frame.actual[1], bool(frame.actual[2]))
    arguments = dict(future_steps=frame.horizon, discount=F(frame.g, frame.r),
                     cost=F(frame.p, frame.v), max_nodes=100000, max_work=1000000)

    def run(name, function, belief, **extra):
        if record is not None:
            record("attempt", name, None)
        result = function(model, belief, memory, frame.payload, **arguments, **extra)
        if record is not None:
            record("return", name, dict(result.counters))
        return result

    if not frame.mass:
        dummy = MomentBelief(frame.scale, (TagMoments(0, (F(1),) + (F(0),) * 6),))
        weighted = run("unnormalized", unnormalized_plan, dummy, root_mass=F(0))
        return (("unnormalized", weighted.action, tuple(16 * value for value in weighted.costs),
                 dict(weighted.counters)),)
    full, moments = lift(frame)
    finite = run("finite", finite_plan, full)
    conditional = run("conditional", moment_plan, moments)
    weighted = run("unnormalized", unnormalized_plan, moments, root_mass=F(frame.mass, 16))
    if dict(finite.counters)["peak_support"] > 106:
        raise AssertionError("fixed-model full posterior support bound")
    return tuple((name, plan.action, tuple(multiplier * value for value in plan.costs), dict(plan.counters))
                 for name, plan, multiplier in (("finite", finite, frame.mass),
                                               ("conditional", conditional, frame.mass),
                                               ("unnormalized", weighted, 16)))


def h0_bytes(frame):
    """Whole first-eight-word equality with the old h=0 raw-moment ABI."""
    if frame.horizon:
        raise ValueError("h=0 comparison only")
    raw = [sum(row[j] for row in frame.rows) for j in range(7)]
    raw[2] += B
    raw[5] += B
    source = struct.pack("<15Q", 1, frame.scale, *raw, frame.p, frame.v,
                         K + frame.actual[0], K + frame.actual[1], frame.actual[2], K + frame.payload)
    code, output = old_h0_transition(source, b"\xa5" * 64, b"")
    if code != 64:
        raise AssertionError("old h=0 rejects a declared overlapping input")
    return output
