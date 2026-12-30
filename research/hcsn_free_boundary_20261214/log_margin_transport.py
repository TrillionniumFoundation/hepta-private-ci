"""Direct log-margin transport and an exact finite CPU binary32 audit.

Source increments and their provenance are separate from arithmetic rounding.
General defect estimates are conditional; the specified quadratic toy has
exact rational node, continuous interpolation, and event-time certificates.
"""
from fractions import Fraction
import numpy as np


def rational(value):
    return Fraction.from_float(float(value))


def transport32(state, log_asset_increment, log_boundary_increment):
    """Evaluate x + (delta_log_V - delta_log_B), counting actual roundoff.

    The budget starts at the already communicated binary32 operands. Add
    source/quantization errors separately. Fixed V means delta_log_V=0.
    """
    x, da, db = map(np.float32, (state, log_asset_increment, log_boundary_increment))
    if not all(np.isfinite(v) for v in (x, da, db)):
        raise ValueError("finite transport inputs required")
    net = np.subtract(da, db, dtype=np.float32)
    updated = np.add(x, net, dtype=np.float32)
    if not np.isfinite(updated):
        raise ValueError("transport overflow")
    rounding = abs(rational(net)-(rational(da)-rational(db)))
    rounding += abs(rational(updated)-(rational(x)+rational(net)))
    return updated, rounding


def propagate_radius(radius, amplification, local_defect):
    """Conditional e_next <= amplification*e + defect; estimates not certified here."""
    if min(radius, amplification, local_defect) < 0:
        raise ValueError("nonnegative error-bound inputs required")
    return amplification*radius+local_defect


def certified_sign(value, radius):
    x = rational(value)
    if radius < 0:
        raise ValueError("negative radius")
    return 1 if x-radius > 0 else -1 if x+radius < 0 else 0


def certified_toy(use_boundary_velocity=False, steps=256):
    """Fixed V, b(t)=q*t^2, exact x(t)=x0-q*t^2 on [0,1]."""
    if steps < 2:
        raise ValueError("at least two steps")
    x0, q, dt = Fraction(1, 10000), Fraction(1, 1000), Fraction(1, steps)
    state = np.float32(float(x0))
    radius = abs(rational(state)-x0)
    states, radii, signs = [state], [radius], [certified_sign(state, radius)]
    max_error = max_rounding = max_message = Fraction(0)
    for n in range(steps):
        t0, t1 = n*dt, (n+1)*dt
        exact_delta = q*(t1*t1-t0*t0)
        proposed = 2*q*t0*dt if use_boundary_velocity else exact_delta
        message = np.float32(float(proposed))
        source_error = abs(rational(message)-exact_delta)
        state, rounding = transport32(state, 0., message)
        radius = propagate_radius(radius, Fraction(1), source_error+rounding)
        truth = x0-q*t1*t1
        observed_error = abs(rational(state)-truth)
        if observed_error > radius:
            raise AssertionError("exact rational node enclosure failed")
        states.append(state)
        radii.append(radius)
        signs.append(certified_sign(state, radius))
        max_error = max(max_error, observed_error)
        max_rounding = max(max_rounding, rounding)
        max_message = max(max_message, source_error)
    # Linear interpolation defect of a quadratic with |x''|=2*q.
    cell_radii = [max(a, b)+q*dt*dt/4 for a, b in zip(radii, radii[1:])]
    last_positive = max(i for i, s in enumerate(signs) if s == 1)
    first_negative = min(i for i, s in enumerate(signs) if s == -1)
    left, right = last_positive*dt, first_negative*dt
    assert x0-q*left*left > 0 > x0-q*right*right
    crossing = next(i for i in range(steps) if states[i] > 0 >= states[i+1])
    y0, y1 = rational(states[crossing]), rational(states[crossing+1])
    estimate = crossing*dt+dt*y0/(y0-y1)
    # The root and estimate lie in [1/4,1/2], where |x'| >= q/2.
    event_radius = cell_radii[crossing]/(q/2)
    event_left, event_right = estimate-event_radius, estimate+event_radius
    assert Fraction(1, 4) < event_left < event_right < Fraction(1, 2)
    assert x0-q*event_left*event_left >= 0 >= x0-q*event_right*event_right
    return {
        "method": "velocity_Euler" if use_boundary_velocity else "exact_boundary_increment",
        "steps": steps, "initial_x_exact": str(x0), "boundary_coefficient_exact": str(q),
        "max_node_error": float(max_error), "final_node_radius": float(radius),
        "final_node_radius_exact": str(radius),
        "max_linear_path_radius": float(max(cell_radii)),
        "max_linear_path_radius_exact": str(max(cell_radii)),
        "max_local_rounding_budget": float(max_rounding),
        "max_local_message_and_discretization_defect": float(max_message),
        "certified_sign_counts": {str(s): signs.count(s) for s in (-1, 0, 1)},
        "monotone_event_bracket": [float(left), float(right)],
        "event_time_estimate": float(estimate), "event_time_radius": float(event_radius),
        "event_time_interval_exact": [str(event_left), str(event_right)],
        "exact_rational_node_and_event_checks": True,
        "scope": "specified quadratic flow and observed CPU binary32 operations; not HCSN flow",
    }
