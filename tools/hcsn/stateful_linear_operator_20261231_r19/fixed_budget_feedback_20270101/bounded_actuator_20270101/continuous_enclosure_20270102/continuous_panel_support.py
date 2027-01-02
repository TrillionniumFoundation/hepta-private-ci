"""Support for an explicitly specified bounded stage-held continuous policy."""
from fractions import Fraction
from exact_cell_bounds import (
    rational, polynomial, certify_cell, _add, _scale, _multiply,
    _derivative, _bernstein, _range,
)


def interval_policy_cell(value, risk, energy, *, policy_lower, policy_upper,
                         duration, width, beta, diffusion, temperature, bound,
                         max_depth=0):
    """Enclose all measurable controls within a certified cell action range."""
    low, high, limit = map(rational, (policy_lower, policy_upper, bound))
    if not -limit <= low <= high <= limit:
        raise ValueError("policy interval outside actuator domain")
    args = dict(duration=duration, width=width, beta=beta, diffusion=diffusion,
                temperature=temperature, bound=bound, max_depth=max_depth)
    first = certify_cell(value, risk, energy, policy=[[low]], **args)
    second = first if low == high else certify_cell(value, risk, energy, policy=[[high]], **args)
    result = {name: [min(first["hull"][name][0], second["hull"][name][0]),
                     max(first["hull"][name][1], second["hull"][name][1])]
              for name in first["hull"]}
    result["policy_advantage"][0] = Fraction(0)
    dt, dx, beta, diffusion, lam = map(
        rational, (duration, width, beta, diffusion, temperature))
    r = lam/(4*diffusion)
    e = polynomial(energy)
    ex = _derivative(e, 1, dx)
    exlo, exhi = _range(_bernstein(ex))
    if low != high and exlo <= -2*r*low and exhi >= -2*r*high:
        ae = _add(_derivative(e, 0, dt), _scale(ex, beta),
                  _scale(_derivative(ex, 1, dx), -diffusion))
        vertex = _add(ae, _scale(_multiply(ex, ex), 1/(4*r)))
        result["energy_residual"][1] = max(
            result["energy_residual"][1], _range(_bernstein(vertex))[1])
    return dict(bounds=result,
                endpoint_cell_visits=first["visited_nodes"]+(
                    0 if first is second else second["visited_nodes"]),
                policy_interval=[low, high],
                scope="whole cell including clipping surfaces; not a complete panel proof")


def evaluate(rows, time_unit, space_unit):
    time_unit, space_unit = rational(time_unit), rational(space_unit)
    return sum((a*time_unit**i*space_unit**j
                for (i, j), a in polynomial(rows).items()), Fraction(0))


def trace_interval(rows, axis, endpoint):
    if axis not in (0, 1) or endpoint not in (0, 1):
        raise ValueError("coordinate edge required")
    field = polynomial(rows)
    reduced = {}
    for powers, coefficient in field.items():
        if endpoint or powers[axis] == 0:
            key = (powers[0], 0) if axis == 1 else (0, powers[1])
            reduced[key] = reduced.get(key, Fraction(0))+coefficient
    return _range(_bernstein(reduced))
