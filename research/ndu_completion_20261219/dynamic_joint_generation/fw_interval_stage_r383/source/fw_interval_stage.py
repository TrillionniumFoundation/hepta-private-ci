"""SOURCE_ONLY: exact interval interface for a fixed same-event portfolio.

No sqrt, H, model, provider, iteration driver, or parameter write.
The caller must establish fixed p/X/random-cost, convex smooth common cost,
one true source point, and the full H domain before using global claims.
"""
from fractions import Fraction

INPUT_BITS = 2048
WORK_BITS = 8192
MAX_EVENTS = 32
MAX_ASSETS = 16


class StageRefusal(ValueError):
    pass


def require(ok, reason):
    if not ok:
        raise StageRefusal(reason)


def q(value, external=False):
    require(type(value) is Fraction, "explicit Fraction required")
    cap = INPUT_BITS if external else WORK_BITS
    require(max(abs(value.numerator).bit_length(),
                value.denominator.bit_length()) <= cap, "rational bit budget")
    return value


def qsum(values):
    result = Fraction(0)
    for value in values:
        result = q(result + q(value))
    return result


def band(value, external=False):
    require(type(value) is tuple and len(value) == 2, "closed tuple interval")
    q(value[0], external)
    q(value[1], external)
    require(value[0] <= value[1], "ordered interval")
    return value


def add(a, b):
    a, b = band(a), band(b)
    return q(a[0] + b[0]), q(a[1] + b[1])


def sub(a, b):
    a, b = band(a), band(b)
    return q(a[0] - b[1]), q(a[1] - b[0])


def mul(a, b):
    a, b = band(a), band(b)
    products = [q(x * y) for x in a for y in b]
    return min(products), max(products)


def scale(a, b):
    b = q(b)
    return mul(a, (b, b))


def square(a):
    low, high = band(a)
    values = (q(low * low), q(high * high))
    return (Fraction(0) if low <= 0 <= high else min(values)), max(values)


def total(values):
    result = Fraction(0), Fraction(0)
    for value in values:
        result = add(result, value)
    return result


def simplex(alpha):
    require(type(alpha) is tuple and 1 <= len(alpha) <= MAX_ASSETS, "asset cap")
    for value in alpha:
        require(q(value, True) >= 0, "nonnegative portfolio weight")
    require(qsum(alpha) == 1, "exact feasible simplex")
    return alpha


def expectation(probabilities, values):
    require(len(probabilities) == len(values), "same complete event support")
    return total(scale(value, p) for p, value in zip(probabilities, values))


def variance_box(probabilities, values, mean=None):
    if mean is None:
        mean = expectation(probabilities, values)
    second = expectation(probabilities, tuple(square(x) for x in values))
    raw = sub(second, square(mean))
    low = min(x[0] for x in values)
    high = max(x[1] for x in values)
    popoviciu = q((high - low) ** 2 / 4)
    result = max(Fraction(0), raw[0]), min(popoviciu, raw[1])
    band(result)
    return result, second, (low, high)


def prepare_moments(probabilities, payoff_matrix, random_cost, alpha, delta):
    """Full same-event intervals, not independence assumptions or marginal joins."""
    alpha = simplex(alpha)
    require(q(delta, True) > 0, "fixed positive original delta")
    n, d = len(probabilities), len(alpha)
    require(type(probabilities) is tuple and 1 <= n <= MAX_EVENTS, "event cap")
    for p in probabilities:
        require(q(p, True) > 0, "positive fixed support; delete zero atoms explicitly")
    require(qsum(probabilities) == 1, "exact fixed nominal law")
    require(type(payoff_matrix) is tuple and len(payoff_matrix) == n
            and type(random_cost) is tuple and len(random_cost) == n,
            "one same-event matrix and cost")
    for row in payoff_matrix:
        require(type(row) is tuple and len(row) == d, "all same-event outputs")
        for value in row:
            band(value, True)
    for value in random_cost:
        band(value, True)
    payoffs = tuple(sub(total(scale(x, a) for x, a in zip(row, alpha)), c)
                    for row, c in zip(payoff_matrix, random_cost))
    mean = expectation(probabilities, payoffs)
    variance, second, domain = variance_box(probabilities, payoffs, mean)
    columns = tuple(tuple(row[j] for row in payoff_matrix) for j in range(d))
    column_means = tuple(expectation(probabilities, col) for col in columns)
    cross = tuple(expectation(
        probabilities, tuple(mul(y, x) for y, x in zip(payoffs, col)))
        for col in columns)
    covariance = tuple(sub(e, mul(mean, m)) for e, m in zip(cross, column_means))
    column_variances = tuple(variance_box(probabilities, col, m)[0]
                             for col, m in zip(columns, column_means))
    radicand = (q(1 + variance[0] / delta), q(1 + variance[1] / delta))
    return {
        "probabilities": probabilities, "payoff_matrix": payoff_matrix,
        "random_cost": random_cost, "alpha": alpha, "delta": delta,
        "payoff_intervals": payoffs, "full_payoff_domain": domain,
        "mean": mean, "second_moment": second, "variance": variance,
        "radicand": radicand, "column_means": column_means,
        "cross_moments": cross, "covariances": covariance,
        "column_variances": column_variances,
        "law_or_decoder_allowed_to_change_with_alpha": False,
        "independent_outputs_not_assumed": True,
    }


def enclose_stage(probabilities, payoff_matrix, random_cost, alpha,
                  beta, delta, common_cost, common_cost_gradient,
                  common_cost_smoothness, sqrt_interval):
    """Consume and square-check an external outward sqrt; never evaluate one."""
    require(q(beta, True) >= 0, "fixed nonnegative beta")
    require(q(common_cost_smoothness, True) >= 0, "nonnegative global cost L")
    band(common_cost, True)
    d = len(alpha)
    require(type(common_cost_gradient) is tuple
            and len(common_cost_gradient) == d, "all common-cost partials")
    for value in common_cost_gradient:
        band(value, True)
    root = band(sqrt_interval, True)
    data = prepare_moments(probabilities, payoff_matrix, random_cost, alpha, delta)
    low, high = data["radicand"]
    require(1 <= root[0] <= root[1]
            and q(root[0] ** 2) <= low and q(root[1] ** 2) >= high,
            "external sqrt interval covers full radicand interval")
    inverse_root = q(1 / root[1]), q(1 / root[0])
    shift = sub(root, (Fraction(1), Fraction(1)))
    value = sub(sub(data["mean"], scale(shift, q(beta * delta))), common_cost)
    gradient = tuple(
        sub(sub(m, scale(mul(cov, inverse_root), beta)), cost)
        for m, cov, cost in zip(data["column_means"], data["covariances"],
                               common_cost_gradient))
    trace_upper = qsum(v[1] for v in data["column_variances"])
    smoothness = q(beta * trace_upper + common_cost_smoothness)
    data.update(
        status="ENCLOSED_UNDER_STATED_SOURCE_CONTRACT",
        beta=beta, common_cost=common_cost,
        common_cost_gradient=common_cost_gradient,
        common_cost_global_smoothness=common_cost_smoothness,
        sqrt_interval=root, inverse_root_interval=inverse_root,
        value_interval=value, gradient_intervals=gradient,
        global_f_smoothness_upper=smoothness,
        global_cost_convexity_and_source_identity_not_proved_by_this_function=True,
        sqrt_calls=0, H_calls=0, model_calls=0, parameter_writes=0,
    )
    return data


def fw_metrics(alpha, gradient_intervals):
    alpha = simplex(alpha)
    require(type(gradient_intervals) is tuple
            and len(gradient_intervals) == len(alpha), "all partial intervals")
    gradient = tuple(band(g) for g in gradient_intervals)
    direction_bands = []
    for j in range(len(alpha)):
        direction = tuple(Fraction(int(k == j)) - a for k, a in enumerate(alpha))
        direction_bands.append(total(scale(g, z) for g, z in zip(gradient, direction)))
    gap_upper = max(v[1] for v in direction_bands)
    require(gap_upper >= 0, "simplex FW gap upper cannot be negative")
    chosen = max(range(len(alpha)), key=lambda j: gradient[j][0])
    error = q(max(g[1] for g in gradient) - gradient[chosen][0])
    require(error >= 0, "nonnegative approximate LMO error")
    return {
        "directional_derivative_intervals": tuple(direction_bands),
        "gap_upper": gap_upper, "chosen_vertex": chosen,
        "chosen_direction_lower": direction_bands[chosen][0],
        "linear_oracle_error_upper": error,
        "tie_order": "lowest asset index among maximal lower partials",
    }


def actual_difference_gain(alpha, written_alpha, gradient_intervals, smoothness):
    """Exact lifted ACTUAL endpoints; no assumption that a proposal was written."""
    alpha, written_alpha = simplex(alpha), simplex(written_alpha)
    require(len(alpha) == len(written_alpha), "same simplex")
    require(q(smoothness) >= 0, "one whole-domain smoothness upper")
    require(type(gradient_intervals) is tuple
            and len(gradient_intervals) == len(alpha), "all partial intervals")
    differences = tuple(q(b-a) for a, b in zip(alpha, written_alpha))
    directional = total(scale(band(g), z)
                        for g, z in zip(gradient_intervals, differences))
    square_norm = qsum(q(z*z) for z in differences)
    lower = q(directional[0] - smoothness * square_norm / 2)
    return {"actual_difference": differences, "square_norm": square_norm,
            "directional_interval": directional, "f_gain_lower": lower,
            "parameter_write_performed": False,
            "whole_domain_smoothness_is_a_required_contract": True}


def propose_or_stop(alpha, gradient_intervals, smoothness,
                    h_slope_lower, value_tolerance):
    """One finite rational decision, with no hidden iteration or adoption."""
    alpha = simplex(alpha)
    require(q(smoothness) >= 0 and q(h_slope_lower, True) > 0
            and q(value_tolerance, True) >= 0, "fixed nonnegative bounds")
    metrics = fw_metrics(alpha, gradient_intervals)
    shared = {"metrics": metrics, "parameter_write_performed": False,
              "simplex_only_additional_constraints_not_checked": True,
              "H_domain_and_fixed_profile_are_required": True,
              "global_stage_value_gap_upper": q(metrics["gap_upper"] / h_slope_lower)}
    if metrics["gap_upper"] <= h_slope_lower * value_tolerance:
        return dict(shared, status="STAGE_GAP_BOUND_REACHED", alpha=alpha)
    j = metrics["chosen_vertex"]
    lower = metrics["chosen_direction_lower"]
    if lower <= 0:
        return dict(shared, status="REFINE_OR_KEEP_NOT_OPTIMALITY",
                    reason="positive true gain not proved by current gradient box")
    direction = tuple(Fraction(int(k == j)) - a for k, a in enumerate(alpha))
    square_norm = qsum(q(z*z) for z in direction)
    require(square_norm > 0, "zero direction cannot have positive lower derivative")
    step = (Fraction(1) if smoothness == 0 else
            min(Fraction(1), q(lower / (smoothness * square_norm))))
    require(0 < step <= 1, "feasible FW interpolation")
    proposed = tuple(q(a + step*z, True) for a, z in zip(alpha, direction))
    simplex(proposed)
    bound = actual_difference_gain(alpha, proposed, gradient_intervals, smoothness)
    require(bound["f_gain_lower"] > 0, "conditional analytic improvement")
    return dict(shared, status="RATIONAL_SIMPLEX_PROPOSAL_ONLY", vertex=j, step=step,
                proposed_alpha=proposed, predicted_gain=bound,
                fixed_gamma_rate_theorem_not_claimed_for_this_step=True)


def fixed_gamma_value_gap(iterations, smoothness, lmo_error, diameter_squared=Fraction(2)):
    """Bound for the stated gamma_t=2/(t+2) algorithm, not arbitrary accepts."""
    require(type(iterations) is int and 1 <= iterations <= 1000000,
            "finite predeclared iteration count")
    require(q(smoothness) >= 0 and q(lmo_error) >= 0
            and q(diameter_squared) >= 0, "global nonnegative rate constants")
    return q(2 * smoothness * diameter_squared / (iterations + 2) + lmo_error)


def recursive_regret(local_stage_gaps, continuation_gains, terminal_error):
    """Finite-horizon composition only under the exact-continuation F7 contract."""
    require(type(local_stage_gaps) is tuple and type(continuation_gains) is tuple
            and len(local_stage_gaps) == len(continuation_gains)
            and len(local_stage_gaps) <= 1024, "fixed finite horizon")
    result = q(terminal_error)
    require(result >= 0, "nonnegative terminal gap")
    suffixes = [result]
    for gap, gain in reversed(tuple(zip(local_stage_gaps, continuation_gains))):
        require(q(gap) >= 0 and q(gain) >= 0, "nonnegative full-node bounds")
        result = q(gap + gain * result)
        suffixes.append(result)
    return {
        "root_regret_upper": result,
        "reverse_suffix_bounds": tuple(suffixes),
        "exact_continuation_or_optimal_continuation_contract_required": True,
        "arbitrary_critic_two_sided_error_not_implicitly_zero": True,
        "uniform_all_states_actions_bounds_required": True,
    }
