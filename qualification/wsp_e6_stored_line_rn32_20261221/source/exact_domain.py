"""Exact original box and explicitly conservative RN32-safe inner domain."""
import math
import struct
from fractions import Fraction as F
import f32_box_projection as lattice


def down64(value):
    value = F(value)
    result = float(value)
    if not math.isfinite(result):
        raise ValueError("finite directed F64 bound")
    if F.from_float(result) > value:
        result = math.nextafter(result, -math.inf)
    assert F.from_float(result) <= value
    return result


def up64(value):
    value = F(value)
    result = float(value)
    if not math.isfinite(result):
        raise ValueError("finite directed F64 bound")
    if F.from_float(result) < value:
        result = math.nextafter(result, math.inf)
    assert F.from_float(result) >= value
    return result


def sqrt64_bounds(value):
    value = F(value)
    if value < 0:
        raise ValueError("nonnegative exact square-root argument")
    lower = math.sqrt(float(value))
    for _ in range(4):
        if F.from_float(lower)**2 <= value:
            break
        lower = math.nextafter(lower, -math.inf)
    else:
        raise ValueError("bounded directed square-root correction")
    upper = lower
    for _ in range(4):
        if F.from_float(upper)**2 >= value:
            break
        upper = math.nextafter(upper, math.inf)
    else:
        raise ValueError("bounded directed square-root correction")
    assert F.from_float(lower)**2 <= value <= F.from_float(upper)**2
    return lower, upper


def half_max_spacing(lower_word, upper_word):
    """Include zero, subnormals, signed endpoints and binade boundaries."""
    magnitude = max(lower_word & 0x7fffffff, upper_word & 0x7fffffff)
    exponent = magnitude >> 23
    power = -150 if exponent == 0 else exponent - 151
    return F(1 << power) if power >= 0 else F(1, 1 << -power)


def make_domain(compiled):
    parent, eta = compiled["parent_exact"], compiled["halfside"]
    bounds, rho = [], []
    for coordinate in range(147):
        lo, hi = parent[coordinate]-eta, parent[coordinate]+eta
        lw, uw = lattice.ceil_word(lo), lattice.floor_word(hi)
        l, u = lattice.exact_value(lw), lattice.exact_value(uw)
        if not lo <= l <= u <= hi:
            raise ValueError("original interval has no finite F32 points")
        error = half_max_spacing(lw, uw)
        bounds.append(dict(coordinate=coordinate, lower_word=lw, upper_word=uw,
                           original_lower=str(lo), original_upper=str(hi),
                           inner_lower=str(l), inner_upper=str(u), rho=str(error)))
        rho.append(error)
    fixed = [F.from_float(float(x)) for x in compiled["theta0"][147:]]
    fixed_radius = sum(((x-y)**2 for x, y in zip(fixed, parent[147:])), F(0))
    available = F(16)-fixed_radius
    if available < 0:
        raise ValueError("original fixed B alone exceeds full196 R4")
    radius_lower, _ = sqrt64_bounds(available)
    rho_norm2 = sum((x*x for x in rho), F(0))
    _, rho_norm_upper = sqrt64_bounds(rho_norm2)
    radius = down64(F.from_float(radius_lower)-F.from_float(rho_norm_upper))
    if radius < 0:
        raise ValueError("declared conservative continuous R4 domain empty")
    assert (F.from_float(radius)+F.from_float(rho_norm_upper))**2 <= available
    return dict(bounds=bounds, rho=rho, inner_Q_radius=radius,
                fixed_B_parent_distance_squared=str(fixed_radius),
                original_available_Q_radius_squared=str(available),
                rho_norm_squared=str(rho_norm2), rho_norm_upper=str(F.from_float(rho_norm_upper)),
                radius_center="original_full196_parent_Q147", support_at_most=147,
                conservative_rounding_safe_inner_domain=True)


def lower_once(values, domain, progress=None):
    """One RN32 and one inward-endpoint clip per exact F64 coordinate."""
    if len(values) != 147 or not all(math.isfinite(float(x)) for x in values):
        raise ValueError("one complete finite terminal Q147 vector")
    words, rows = [], []
    for j, (query, bound) in enumerate(zip(values, domain["bounds"])):
        if progress is not None:progress("started",j,None)
        exact = F.from_float(float(query))
        rn = lattice.rn32_word(exact)
        lo, hi = F(bound["inner_lower"]), F(bound["inner_upper"])
        value = lattice.exact_value(rn)
        word = bound["lower_word"] if value < lo else bound["upper_word"] if value > hi else rn
        value = lattice.exact_value(word)
        assert F(bound["original_lower"]) <= value <= F(bound["original_upper"])
        words.append(word)
        rows.append(dict(coordinate=j, query_f64_hex=struct.pack("<d", float(query)).hex(),
                         rn32_word="%08x" % rn, stored_word="%08x" % word,
                         clipped=word != rn, stored_exact=str(value), original_outer_box_pass=True))
        if progress is not None:progress("completed",j,rows[-1])
    return struct.pack("<147I", *words), rows
