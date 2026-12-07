"""Positive fixed-drive Taylor propagation inside a second-order clock method."""
import math
from functools import partial

import numpy as np

from cayley import rate_admission, step as tanh_or_cayley_step
from midpoint import drive_for, forward as run_steps


def admission(model, full_order=4, half_order=2):
    if full_order not in (2, 3, 4):
        raise ValueError("declared full propagation order required")
    if half_order not in (1, 2):
        raise ValueError("declared half predictor order required")
    bound = rate_admission(model)["exit_rate_bound"]
    if bound is None:
        return {"exit_rate_bound": None, "half_substeps": 0, "full_substeps": 0,
                "rhs_applications_per_step": 0, "minimum_stay_bound": None,
                "full_order": full_order, "half_order": half_order}
    margin = 1 + 64*np.finfo(float).eps
    half = max(1, math.ceil(.5*model.dt*bound*margin))
    full = max(1, math.ceil(model.dt*bound*margin))
    return {"exit_rate_bound": bound, "half_substeps": half, "full_substeps": full,
            "rhs_applications_per_step": half_order*half + full_order*full,
            "minimum_stay_bound": min(1-.5*model.dt*bound/half, 1-model.dt*bound/full),
            "full_order": full_order, "half_order": half_order}


def apply_transition(active, stay, upward, downward, product):
    out = stay*active
    np.multiply(upward[..., :-1], active[..., :-1], out=product)
    out[..., 1:] += product
    np.multiply(downward[..., 1:], active[..., 1:], out=product)
    out[..., :-1] += product
    return out, downward[..., 0]*active[..., 0]


def polynomial_active(active, up, down, duration, count, order, transition=None):
    """Positive degree 1 through 4 Taylor polynomials with P=I+delta*A."""
    if order not in (1, 2, 3, 4) or count < 1:
        raise ValueError("declared positive order and substep count required")
    delta = duration/count
    # One fixed P is reused by every power/substep. Preserve the original
    # multiplication order, including 1-delta*(up+down), for exact replay.
    stay = 1-delta*(up+down)
    if not np.isfinite(stay).all() or stay.min() < 0:
        raise ArithmeticError("actual rate violates positivity admission; no clipping performed")
    upward, downward = delta*up, delta*down
    event = np.zeros(active.shape[:-1])
    apply = apply_transition if transition is None else transition
    product = np.empty_like(active[..., :-1]) if transition is None else None
    for _ in range(count):
        p1, e1 = apply(active, stay, upward, downward, product)
        if order == 1:
            active = p1
            event += e1
            continue
        p2, flux = apply(p1, stay, upward, downward, product)
        e2 = e1 + flux
        if order == 2:
            np.add(active, p2, out=p2)
            p2 /= 2
            active = p2
            event += e2/2
        elif order == 3:
            p3, flux3 = apply(p2, stay, upward, downward, product)
            e3 = e2 + flux3
            np.multiply(active, 2, out=p2)
            np.multiply(p1, 3, out=p1)
            p2 += p1
            p2 += p3
            p2 /= 6
            active = p2
            event += (3*e1 + e3)/6
        else:
            p3, flux3 = apply(p2, stay, upward, downward, product)
            p4, flux4 = apply(p3, stay, upward, downward, product)
            e4 = e2 + flux3 + flux4
            # The four stages are distinct owned arrays. P3 is dead after P4;
            # reuse it for the same left-associated sum, without reassociation.
            np.multiply(active, 9, out=p3)
            np.multiply(p1, 8, out=p1)
            p3 += p1
            np.multiply(p2, 6, out=p2)
            p3 += p2
            p3 += p4
            p3 /= 24
            active = p3
            event += (8*e1 + 6*e2 + e4)/24
    return active, event


def step(model, state, params, x, full_order=4, rate_function=None, transition=None,
         active_propagator=None, half_order=2):
    if state.dtype != np.float64 or model.dtype != np.dtype(np.float64):
        raise TypeError("FP64 state and model required")
    if model.arm == "tanh":
        return tanh_or_cayley_step(model, state, params, x)
    limits = getattr(model, "_taylor_admission", None)
    if limits is None or limits["full_order"] != full_order or limits["half_order"] != half_order:
        limits = admission(model, full_order, half_order)
    active, age = state[..., :26], state[..., 26:]
    release = age[..., 0, None]*model.geo["reset"]
    rates = model.rates if rate_function is None else rate_function
    propagate_active = (partial(polynomial_active, transition=transition)
                        if active_propagator is None else active_propagator)
    u0 = drive_for(model, params, x, (state @ model.features).reshape(len(state), -1))
    up, down = rates(u0)
    if float((up+down).max()) > limits["exit_rate_bound"]:
        raise ArithmeticError("initial rate escaped global drive bound")
    half, half_event = propagate_active(active+.25*release, up, down, .5*model.dt,
                                        limits["half_substeps"], half_order)
    half += .25*release
    refractory = age.sum(-1)-.5*age[..., 0]+half_event
    features = half @ model.features[:26] + refractory[..., None]*model.features[26]
    middle = drive_for(model, params, x, features.reshape(len(state), -1))
    up, down = rates(middle)
    if float((up+down).max()) > limits["exit_rate_bound"]:
        raise ArithmeticError("middle rate escaped global drive bound")
    value, event = propagate_active(active+.5*release, up, down, model.dt,
                                   limits["full_substeps"], full_order)
    value += .5*release
    return np.concatenate((value, age[..., 1:], event[..., None]), axis=-1), {
        "tail_bound": 0., "stencil_terms": limits["rhs_applications_per_step"]}


def forward(model, params, x, full_order=4, rate_function=None, transition=None,
            active_propagator=None, half_order=2):
    limits = admission(model, full_order, half_order)
    model._taylor_admission = limits
    run = run_steps(model, params, x, stepper=partial(step, full_order=full_order,
                                                   rate_function=rate_function, transition=transition,
                                                   active_propagator=active_propagator, half_order=half_order))
    run["max_single_semigroup_tail_bound"] = None
    run["explicit_rhs_applications"] = run.pop("stencil_terms")
    run["tridiagonal_solves"] = 0
    run["tanh_state_proposals"] = 2*x.shape[1] if model.arm == "tanh" else 0
    run["positivity_admission"] = limits
    return run
