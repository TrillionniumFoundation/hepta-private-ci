"""Interval-input successor; original enclosure.model point API is unchanged."""
from .arithmetic import Interval, SCALE, maximum
from .model import evaluate_saved as _original_point_evaluate_saved
from .transcendental import exp_interval, log1p_unit, log_cosh_nonpositive, tanh_nonpositive

def dot(left, right):
    if len(left) != len(right) or not left:
        raise ValueError("nonempty equal-length dot product required")
    total = Interval(0, 0, left[0].work)
    for a, b in zip(left, right):
        total = total+a*b
    return total

def vector(values, work, size=4):
    if type(values) is not list or len(values) != size:
        raise ValueError("fixed vector shape")
    return [Interval.binary64(v, work) for v in values]

def root_at_center(center, rhs, a, b, c, log_two):
    if rhs.hi > 0 or c.lo <= 0:
        raise ValueError("implicit root domain")
    value = Interval.binary64(center, rhs.work)
    if value.hi > 0:
        raise ValueError("saved nonpositive root center required")
    residual = a*value+b*log_cosh_nonpositive(value, log_two)-rhs
    magnitude = residual.abs_upper()
    radius = Interval(magnitude, magnitude, rhs.work)/c
    enclosed = Interval(value.lo-radius.hi, value.hi+radius.hi, rhs.work).intersect(high=0)
    slope = (a+b*tanh_nonpositive(enclosed)).intersect(low=c.lo, high=a.hi)
    if slope.lo <= 0:
        raise ValueError("implicit slope lower bound")
    return enclosed, slope, {"center": value.wire(), "residual": residual.wire(),
                             "radius": radius.wire(), "root": enclosed.wire(),
                             "slope": slope.wire()}

def quality_curves(state, alpha, length, exp_length):
    rows = []
    for s, rate, horizon, exponent in zip(state, alpha, length, exp_length):
        if s.lo < 0 or s.hi > horizon.lo or rate.lo <= 0:
            raise ValueError("quality argument domain")
        denominator = 1-exponent
        if denominator.lo <= 0:
            raise ValueError("quality denominator lower bound")
        e = exp_interval(-rate*s)
        value = ((1-e)/denominator).intersect(low=0, high=SCALE)
        slope = rate*e/denominator
        partial = s*slope/rate-horizon*exponent*value/denominator
        rows.append((value, slope, partial))
    return rows

def quality_target(curves, targets):
    quality = Interval(0, 0, curves[0][0].work)
    state_partials, alpha_partials = [], []
    for (value, slope, alpha_partial), target in zip(curves, targets):
        if target.lo < 0 or target.hi > SCALE:
            raise ValueError("target outside [0,1]")
        difference = value-target
        quality = quality-difference.square()
        state_partials.append(-2*difference*slope)
        alpha_partials.append(-2*difference*alpha_partial)
    return quality, state_partials, alpha_partials

def saved_error_bound(enclosures, observed, work):
    if len(enclosures) != len(observed):
        raise ValueError("saved gradient shape")
    upper = []
    for true_value, saved in zip(enclosures, observed):
        word = (true_value-Interval.binary64(saved, work)).abs_upper()
        upper.append(Interval(word, word, work))
    return dot(upper, upper).sqrt(), upper

def _evaluate_interval_body(candidate, work, initial_override, alpha_override):
    work.hit("saved_forward_entry")
    p, f = candidate["profile"], candidate["final"]
    if p["law_fee_clock_target_control_dependent"] is not False:
        raise ValueError("fixed-law profile required")
    if p["event_order"] != ["D1", "D2", "D3", "D4", "L1", "L2", "L3", "L4"]:
        raise ValueError("event order")
    if len(f["policy"]) != 5 or f["policy"][0] != f["early"] or f["policy"][1:] != f["late_amounts"]:
        raise ValueError("saved policy fields disagree")
    length = vector(p["length"], work)
    alpha = _input_vector(p["alpha"], alpha_override, work)
    initial = _input_vector(p["initial"], initial_override, work)
    price = vector(p["price"], work)
    control = [vector(row, work) for row in f["policy"]]
    zero, one = Interval(0, 0, work), Interval(SCALE, SCALE, work)
    for horizon, state, rate, cost in zip(length, initial, alpha, price):
        if horizon.lo < SCALE or state.lo < 0 or state.hi > horizon.lo-SCALE or rate.lo <= 0 or cost.lo < 0:
            raise ValueError("profile state/curve/cost domain")
    if any(v.lo < 0 for row in control for v in row):
        raise ValueError("negative saved control")
    early_sum = sum(control[0], zero)
    if early_sum.hi > SCALE or any((early_sum+sum(row, zero)).hi > SCALE for row in control[1:]):
        raise ValueError("exact recourse budget")
    delta, rho = Interval.binary64(p["dt"], work), Interval.binary64(p["discount"], work)
    lam, beta = Interval.binary64(p["utility_curvature"], work), Interval.binary64(p["risk_weight"], work)
    if delta.lo <= 0 or lam.lo < 0 or rho.lo <= lam.hi or beta.lo < 0:
        raise ValueError("NDU driver domain")
    a, b = 1+delta*rho, delta*lam
    c = a-b
    weights = p["event_weights"]
    if len(weights) != 8 or any(type(v) is not int or v <= 0 for v in weights):
        raise ValueError("eight positive integer event weights")
    probabilities = [Interval.ratio(v, sum(weights), work) for v in weights]
    margins = [1-beta*(delta*(1-prob)/prob).sqrt() for prob in probabilities]
    if any(m.lo <= 0 for m in margins):
        raise ValueError("strict event margin unavailable")
    log_two = log1p_unit(one)
    kappa = maximum([rate*horizon for rate, horizon in zip(alpha, length)])
    if kappa.hi >= log_two.lo:
        raise ValueError("quality strict concavity not enclosed")
    deadline_targets = [vector(row, work) for row in p["deadline_targets"]]
    late_targets = [vector(row, work) for row in p["late_targets"]]
    if len(deadline_targets) != 4 or len(late_targets) != 4 or len(f["late_roots"]) != 4:
        raise ValueError("four branch shape")
    exp_length = [exp_interval(-rate*horizon) for rate, horizon in zip(alpha, length)]
    first_state = [z+x for z, x in zip(initial, control[0])]
    first_curves = quality_curves(first_state, alpha, length, exp_length)
    deadline = [quality_target(first_curves, targets) for targets in deadline_targets]
    late, root_records = [], []
    for j in range(4):
        state = [v+y for v, y in zip(first_state, control[j+1])]
        curves = quality_curves(state, alpha, length, exp_length)
        quality, state_gradient, alpha_gradient = quality_target(curves, late_targets[j])
        rhs = quality-dot(price, control[j+1])
        value, slope, record = root_at_center(f["late_roots"][j][0], rhs, a, b, c, log_two)
        root_records.append(record)
        late.append((value, slope, state_gradient, alpha_gradient))
    event_values = [r[0] for r in deadline]+[r[0] for r in late]
    mean, variance = dot(probabilities, event_values), zero
    for i in range(8):
        for j in range(i+1, 8):
            variance = variance+probabilities[i]*probabilities[j]*(event_values[i]-event_values[j]).square()
    risk_scale = (1+variance/delta).sqrt()
    rhs = mean-beta*delta*(risk_scale-1)-dot(price, control[0])
    value, slope, outer_record = root_at_center(f["outer_root"][0], rhs, a, b, c, log_two)
    root_records.append(outer_record)
    event_partials = [prob*(1-beta*(event-mean)/risk_scale)
                      for prob, event in zip(probabilities, event_values)]
    initial_gradient, alpha_gradient = [], []
    for i in range(4):
        gz = sum((event_partials[j]*deadline[j][1][i] for j in range(4)), zero)
        ga = sum((event_partials[j]*deadline[j][2][i] for j in range(4)), zero)
        for j in range(4):
            factor = event_partials[j+4]/late[j][1]
            gz, ga = gz+factor*late[j][2][i], ga+factor*late[j][3][i]
        initial_gradient.append(gz/slope)
        alpha_gradient.append(ga/slope)
    gradient = [[g-cost/slope for g, cost in zip(initial_gradient, price)]]
    for j in range(4):
        factor = event_partials[j+4]/late[j][1]/slope
        gradient.append([factor*(g-cost) for g, cost in zip(late[j][2], price)])
    flat_gradient, flat_control = [v for row in gradient for v in row], [v for row in control for v in row]
    support = maximum([maximum(gradient[0]),
                       sum((maximum([zero]+row) for row in gradient[1:]), zero)])
    gap = (support-dot(flat_gradient, flat_control)).intersect(low=0)
    error_z, error_z_coordinates = saved_error_bound(initial_gradient, f["initial_gradient"], work)
    error_q, error_q_coordinates = saved_error_bound(flat_gradient, [v for row in f["gradient"] for v in row], work)
    output = {"value": value.wire(), "root_records": root_records,
              "mean": mean.wire(), "variance": variance.wire(), "risk_scale": risk_scale.wire(),
              "probabilities": [v.wire() for v in probabilities],
              "event_partials": [v.wire() for v in event_partials],
              "control_gradient": [[v.wire() for v in row] for row in gradient],
              "initial_gradient": [v.wire() for v in initial_gradient],
              "alpha_gradient": [v.wire() for v in alpha_gradient],
              "full_support_gap": gap.wire(),
              "saved_initial_partial_error_l2_upper": error_z.wire(),
              "saved_control_gradient_error_l2_upper": error_q.wire(),
              "saved_initial_coordinate_error_uppers": [v.wire() for v in error_z_coordinates],
              "saved_control_coordinate_error_uppers": [v.wire() for v in error_q_coordinates],
              "zero_service_exact_optimum": all(v.hi == 0 for v in flat_control) and gap.hi == 0,
              "new_control_solves": 0, "new_root_searches": 0, "model_calls": 0}
    state = {"length": length, "kappa": kappa, "price": price, "a": a, "b": b, "c": c,
             "delta": delta, "beta": beta, "probabilities": probabilities, "margins": margins,
             "gap": gap, "error_z": error_z}
    return output, state


def _input_vector(saved_point, override, work):
    # Preserve admission of the frozen old reference; it is not the new parameter.
    vector(saved_point, work)
    if type(override) not in (list, tuple) or len(override) != 4:
        raise ValueError("four explicit interval parameter coordinates required")
    work.hit("radial_interval_input_admission", len(override))
    if any(type(value) is not Interval or value.work is not work for value in override):
        raise ValueError("same original Interval type and Work required")
    return [Interval(value.lo, value.hi, work) for value in override]


def evaluate_saved(candidate, work):
    """Exact original point API delegation, including its existing field meanings."""
    return _original_point_evaluate_saved(candidate, work)


def evaluate_saved_intervals(candidate, work, initial, alpha):
    """Fixed saved q/centers, new parameter boxes; never midpoint conversion."""
    output, state = _evaluate_interval_body(candidate, work, initial, alpha)
    rename = {
        "saved_initial_partial_error_l2_upper":
            "saved_initial_reference_difference_l2_upper",
        "saved_control_gradient_error_l2_upper":
            "saved_control_reference_difference_l2_upper",
        "saved_initial_coordinate_error_uppers":
            "saved_initial_reference_coordinate_difference_uppers",
        "saved_control_coordinate_error_uppers":
            "saved_control_reference_coordinate_difference_uppers",
    }
    for old, new in rename.items():
        output[new] = output.pop(old)
    state["saved_initial_reference_difference"] = state.pop("error_z")
    output["parameter_input_mode"] = "explicit_initial_alpha_intervals"
    output["saved_gradient_scope"] = (
        "old saved gradient versus the new real-parameter gradient; "
        "not a numerical-error-only certificate at the same parameters")
    output["local_root_failure_prefix_scope"] = (
        "only a completed evaluate return includes its local root_records; "
        "an exception retains outer input/work/first-error, not unreturned roots")
    return output, state
