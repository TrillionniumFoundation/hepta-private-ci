"""Independent signed integer formula and the two frozen Fraction references."""

from fractions import Fraction as F
import struct

K, B, REJECT = 2048, 1 << 23, 0xFFFFFFFF


def decode(source, output, workspace):
    if (len(source), len(output), len(workspace)) != (120, 64, 0):
        raise ValueError("three-buffer lengths")
    schema, scale, mass, vf, mf, sf, vl, ml, sl, p, v, first, latest, valid, payload = struct.unpack("<15Q", source)
    mf, ml = mf - B, ml - B
    first, latest, payload = first - K, latest - K, payload - K
    if (schema != 1 or not 1 <= scale <= 2048 or mass > 4096
            or not 1 <= v <= 1 << 22 or p > v or vf != vl
            or valid not in (0, 1) or max(abs(first), abs(latest), abs(payload)) > scale
            or (valid == 0 and (first != 0 or latest != 0))):
        raise ValueError("bounded scalar fields")
    for vi, mean, second in ((vf, mf, sf), (vl, ml, sl)):
        if vi > mass or abs(mean) > scale * vi:
            raise ValueError("valid mass and mean")
        if vi == 0:
            if mean != 0 or second != 0:
                raise ValueError("zero invalid moments")
        else:
            k = mean // vi
            lower = (2 * k + 1) * mean - k * (k + 1) * vi
            if not lower <= second <= scale * scale * vi:
                raise ValueError("integer grid moment hull")
    return scale, mass, vf, mf, sf, vl, ml, sl, p, v, first, latest, valid, payload


def values(data):
    scale, mass, vf, mf, sf, vl, ml, sl, p, v, first, latest, valid, payload = data
    numerators = []
    for xf, xl, y, calls in ((first, latest, valid, 2),
                             (first if valid else payload, payload, 1, 4 if valid else 5),
                             (0, 0, 0, 4)):
        numeric = xf * xf * mass - 2 * xf * mf + sf + xl * xl * mass - 2 * xl * ml + sl
        validity = y * mass + vf - 2 * y * vf + y * mass + vl - 2 * y * vl
        numerators.append(v * (numeric + scale * scale * validity)
                          + 2 * scale * scale * p * calls * mass)
    denominator = 10 * scale * scale * v
    action = min(range(3), key=numerators.__getitem__)
    return (1, action, *numerators, denominator, mass, int(mass > 0))


def transition(source, output, workspace):
    try:
        result = values(decode(source, output, workspace))
        return 64, struct.pack("<8Q", *result)
    except (ValueError, struct.error):
        return REJECT, output


def fraction_oracles(source):
    from research.cell_system_audit_20261223.finite_future_v1.finite_future import Edge, HOLD, Memory, Model
    from research.cell_system_audit_20261223.moment_future_v1.moment_future import MomentBelief, TagMoments, plan
    from research.cell_system_audit_20261223.unnormalized_moment_v1.unnormalized_moment import plan as unnormalized

    scale, mass, vf, mf, sf, vl, ml, sl, p, v, first, latest, valid, payload = decode(source, bytes(64), b"")
    raw = (mass, vf, mf, sf, vl, ml, sl)
    moments = tuple(F(value, mass) for value in raw) if mass else (F(1),) + (F(0),) * 6
    belief = MomentBelief(scale, (TagMoments(0, moments),))
    model = Model((Edge(0, 0, HOLD, 0, 0, F(1)),), scale)
    memory = Memory(first, latest, bool(valid))
    ordinary = plan(model, belief, memory, payload, cost=F(p, v)) if mass else None
    weighted = unnormalized(model, belief, memory, payload, cost=F(p, v), root_mass=F(mass, 4096))
    return (None if ordinary is None else (ordinary.action, tuple(mass * x for x in ordinary.costs)),
            (weighted.action, tuple(4096 * x for x in weighted.costs)))
