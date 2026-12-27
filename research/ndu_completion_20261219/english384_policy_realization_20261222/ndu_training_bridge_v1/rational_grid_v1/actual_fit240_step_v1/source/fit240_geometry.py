"""Original parameter domain, uniform Q24 rounding ball, and one scalar profile."""
from fit240_exact import Q, ZERO, ONE, wire

RHO = (57, 2 * Q)
SIDE_RADIUS = (1, 8)
CONTROL_RADIUS = (1, 2)
BIAS_RADIUS = (1, 8)
READER_ROUND = (3, 2 * Q)
CLIP = (1, 16)
COST_UPPER = (600, 1)


def geometry(rows, columns, affine, R, out):
    out.update(complete=False, columns=[], affine_rows=0,
               domain_source="original actor_scale.constraints: 1/8,1/2,1/8",
               strict_ball_is_sufficient_not_necessary=True,
               all_four_columns_checked_including_illegal=True)
    gaps, feasible, clip_feasible = [], True, True
    for a, column in enumerate(columns):
        sides = []
        for side in range(2):
            square = 0
            l1 = 0
            for p in column[side * 384:(side + 1) * 384]:
                square = R.add(square, R.mul(p, p))
                l1 = R.add(l1, abs(p))
            norm2 = R.rational(square, Q * Q)
            lo, hi = R.sqrt_bounds(norm2)
            passed = R.compare(64 * square, Q * Q) <= 0 and l1 <= 3 * Q
            feasible = feasible and passed
            gap = R.minus(SIDE_RADIUS, hi)
            gaps.append(gap)
            sides.append({"square_numerator": str(square), "norm_squared": wire(norm2),
                          "norm_lower": wire(lo), "norm_upper": wire(hi),
                          "l1_q24": l1, "passed": passed})
        control = 0
        for p in column[768:800]:
            control = R.add(control, abs(p))
        bias = abs(column[800])
        passed = 2 * control <= Q and 8 * bias <= Q
        feasible = feasible and passed
        gaps.append(R.over(R.minus(CONTROL_RADIUS, R.rational(control, Q)), (6, 1)))
        gaps.append(R.minus(BIAS_RADIUS, R.rational(bias, Q)))
        out["columns"].append({"action": a, "sides": sides,
                               "control_l1_q24": control, "bias_abs_q24": bias,
                               "control_bias_passed": passed})
    for row, dots in zip(rows, affine):
        for a in range(4):
            headroom = R.minus(R.minus(CLIP, READER_ROUND),
                               R.rational(abs(dots[a]), Q * Q))
            clip_feasible = clip_feasible and headroom[0] >= 0
            gaps.append(R.over(headroom, (29, 1)))
            out["affine_rows"] += 1
    h = R.minimum(gaps)
    out.update(complete=True, integer_C_feasible=feasible,
               native_clip_geometry_passed=clip_feasible,
               safe_ball_lower=wire(h), uniform_rounding_radius=wire(RHO),
               rounding_dimension=3204, sqrt_dimension_upper=57,
               control_l1_lipschitz_upper=6, affine_lipschitz_upper=29)
    return feasible, h


def coefficients(moment, smoothness, h, R, out):
    out.update(complete=False, external_fraction_bits=32, dimension=1,
               full_gradient_deterministic=True, batch_size=1,
               multigroup_sampling_optimization_claimed=False)
    mlo = R.directed32(moment, False)
    mhi = R.directed32(moment, True)
    L = R.directed32(smoothness, True)
    _, norm_hi = R.sqrt_bounds(mhi)
    bound = R.directed32(norm_hi, True)
    out.update(exact_moment=wire(moment), exact_global_L=wire(smoothness),
               m_lower=wire(mlo), m_upper=wire(mhi), A=[wire(mhi)],
               L=wire(L), B_bound=wire(bound), R_g=wire(bound),
               rho=wire(RHO), tau=["1", "64"], delta=["3", str(Q)],
               sample_cost=["0", "1"], k0=wire(COST_UPPER),
               cost_scope="whole successful child CPU budget; external control plane excluded")
    R.need(R.cmp(mlo, moment) <= 0 and R.cmp(moment, mhi) <= 0
           and R.cmp(smoothness, L) <= 0
           and R.cmp(mhi, R.times(bound, bound)) <= 0,
           "directed_coefficient_implications")
    if moment[0] == 0:
        out.update(complete=True, stop_reason="zero_full_gradient", eta_max=wire(ZERO))
        return None
    room = R.minus(h, RHO)
    if room[0] <= 0:
        out.update(complete=True, stop_reason="uniform_rounding_ball_has_no_headroom",
                   eta_max=wire(ZERO))
        return None
    cap_exact = R.minimum([(1, 64), R.over(room, bound)])
    cap = R.directed32(cap_exact, False)
    out.update(eta_max_exact=wire(cap_exact), eta_max=wire(cap), complete=True)
    if cap[0] == 0:
        out["stop_reason"] = "eta_cap_underflows_fixed_external_grid"
        return None
    R.need(R.cmp(R.plus(R.times(cap, bound), RHO), h) <= 0,
           "uniform_C_and_clip_ball")
    return {"mlo": mlo, "mhi": mhi, "L": L, "B": bound,
            "Rg": bound, "rho": RHO, "cap": cap}


def scalar_profile(coeff, R, out):
    """Exact N=1 specialization; no generic FW, root search, or sampling."""
    out.update(complete=False, analytic_profiles=0, iterations=0,
               accepted_updates=0, q=[wire(ONE)], t=[wire(ONE)],
               effective_cost=wire(COST_UPPER), baseline_value=wire(ZERO),
               baseline_is_independent_no_update=True,
               bound_scope="maximum of the fixed conservative guarantee, not true task optimum",
               original_generic_grid_solver_executed=False)
    mlo, mhi, L = coeff["mlo"], coeff["mhi"], coeff["L"]
    rho, bound, cap = coeff["rho"], coeff["B"], coeff["cap"]
    r = R.minus(mlo, R.times(R.times(L, bound), rho))
    C0 = R.plus(R.times(coeff["Rg"], rho),
                R.over(R.times(L, R.times(rho, rho)), (2, 1)))
    out.update(r=wire(r), C0=wire(C0), active_at_eta_zero=wire(
        R.over((-C0[0], C0[1]), COST_UPPER)))
    if r[0] <= 0:
        out.update(complete=True, selected="no_op", stop_reason="nonpositive_robust_linear_term",
                   eta=wire(ZERO), lower=wire(ZERO), upper=wire(ZERO))
        return ZERO, ZERO
    curvature = R.times(L, mhi)
    eta = cap if curvature[0] == 0 else R.minimum([cap, R.over(r, curvature)])
    linear = R.times(r, eta)
    quadratic = R.over(R.times(curvature, R.times(eta, eta)), (2, 1))
    delta = R.minus(R.minus(linear, quadratic), C0)
    out.update(trial_eta=wire(eta), robust_descent_bound=wire(delta),
               last_returned_scalar_value=wire(delta))
    derivative = R.minus(r, R.times(curvature, eta))
    out["eta_derivative"] = wire(derivative)
    complement = R.times(derivative, R.minus(cap, eta))
    out["cap_complement"] = wire(complement)
    R.need(derivative[0] >= 0 and complement[0] == 0,
           "scalar_cap_KKT")
    H = R.over(ONE, COST_UPPER)
    z = R.times(eta, H)
    F = R.times(mhi, COST_UPPER)
    transformed = R.minus(
        R.minus(R.times(r, z),
                R.over(R.times(L, R.times(R.times(z, z), F)), (2, 1))),
        R.times(C0, H))
    value = R.over(delta, COST_UPPER)
    R.need(R.cmp(value, transformed) == 0, "profile_grid_change_of_variables")
    out.update(analytic_profiles=1, trial_eta=wire(eta), H=wire(H), z=wire(z), F=wire(F),
               active_value=wire(value), robust_descent_bound=wire(delta),
               eta_derivative=wire(derivative), cap_complement=wire(complement))
    if delta[0] <= 0:
        out.update(complete=True, selected="no_op", stop_reason="active_lower_bound_nonpositive",
                   eta=wire(ZERO), lower=wire(ZERO), upper=wire(ZERO))
        return ZERO, ZERO
    out.update(complete=True, selected="one_update", eta=wire(eta),
               lower=wire(value), upper=wire(value))
    return eta, delta
