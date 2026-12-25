"""Fixed Fraction examples for one shared-parameter trust step; no model or RNG."""
from fractions import Fraction as F
from itertools import product

CASES = ("E1", "E2", "E3", "E4", "E5", "E6", "E7", "E8")
INPUTS = {
    "E1": {"theta": "1/2", "step": "1/4", "L": "1/24", "epsilon": "0"},
    "E2": {"theta": "1/2", "step": "1/4", "L": "1/24", "epsilon": "1/48"},
    "E3": {"theta": "0", "step": "1/4", "L": "1/24", "epsilon": "0"},
    "E4": {"theta": "0", "step": "3/2", "L": "2", "epsilon": "0"},
    "E5": {"theta": "0", "step": "1/4", "L": "2", "epsilon": "0"},
    "E6": {"theta": "0", "step": "1/64", "degree": 65, "value_error": "1/16"},
    "E7": {"theta": ["0", "1/16"], "budget": "1", "horizon": 3},
    "E8": {"old": "0", "new": ["3/20", "1/4"], "old_error": "1/10", "new_error": "1/10"},
}
PLUS = ("1/12", "2", "-1/48")
MINUS = ("1/12", "-2/3", "-1/48")


def tick(work, key, count=1):
    work[key] = work.get(key, 0) + count


def polynomial(coefficients, theta, derivative, work):
    tick(work, ("polynomial_values", "polynomial_gradients", "polynomial_curvatures")[derivative])
    coefficients = [F(x) for x in coefficients]
    for _ in range(derivative):
        coefficients = [i * coefficients[i] for i in range(1, len(coefficients))]
    return sum((c * theta ** i for i, c in enumerate(coefficients)), F(0))


def implicit(theta, encoder_sign, work):
    tick(work, "implicit_nodes")
    p, h, x = F(1, 2) + theta / 4, F(1, 2), encoder_sign * theta
    vp, vm = x + 1, x - 1
    gap, denominator = vp - vm, 1 - h / 2
    mean, noise_square = p * vp + (1 - p) * vm, p * (1 - p) * gap ** 2 / h
    value = (mean + h * noise_square / 16) / denominator
    encoder = encoder_sign / denominator
    probability = gap / (4 * denominator)
    normalization = (1 - 2 * p) * gap ** 2 / (64 * denominator)
    alpha_plus = (p + p * (1 - p) * gap / 8) / denominator
    alpha_minus = (1 - p - p * (1 - p) * gap / 8) / denominator
    residual = value - mean - h * (value / 2 + noise_square / 16)
    return dict(p=p, h=h, encoder_state=x, children=(vp, vm), value=value, noise_square=noise_square,
                encoder=encoder, probability=probability, normalization=normalization,
                gradient=encoder + probability + normalization, residual=residual,
                denominator=denominator, alpha=(alpha_plus, alpha_minus))


def lower_bound(gradient, step, epsilon, curvature, work):
    tick(work, "quadratic_bound_calls")
    if epsilon < 0 or curvature < 0:
        raise ValueError("Negative bound")
    return gradient * step - epsilon * abs(step) - curvature * step ** 2 / 2


def chebyshev_dual(degree, theta, work):
    values, derivs = [F(1), theta], [F(0), F(1)]
    for n in range(1, degree):
        values.append(2 * theta * values[-1] - values[-2])
        derivs.append(2 * values[-2] + 2 * theta * derivs[-1] - derivs[-2])
        tick(work, "chebyshev_recurrence_updates")
    return [dict(degree=i, value=v, derivative=derivs[i]) for i, v in enumerate(values)]


def completion_paths(theta, budget, horizon, work):
    out = {}
    for action, charge, terminal in (("a", F(1, 2) + theta, 2 + 2 * theta), ("safe", F(1, 2), F(1))):
        tick(work, "completion_paths")
        left, paid, elapsed, rows = budget, F(0), 0, []
        for name, fee in (("public_receipt", F(0)), (action, charge), ("STOP", F(1, 2))):
            admitted = fee <= left and elapsed + 1 <= horizon
            rows.append(dict(event=name, before_budget=left, fee=fee, admitted=admitted))
            tick(work, "completion_event_checks")
            tick(work, "completion_admitted" if admitted else "completion_refused")
            if not admitted:
                break
            left, paid, elapsed = left - fee, paid + fee, elapsed + 1
        complete = len(rows) == 3 and rows[-1]["event"] == "STOP" and rows[-1]["admitted"]
        out[action] = dict(complete=complete, paid=paid, remaining=left, elapsed=elapsed, trace=rows,
                           planned_total=charge + F(1, 2), terminal=terminal, value=terminal - paid if complete else None)
    return out


def e1(a, work):
    t, s, L = F(a["theta"]), F(a["step"]), F(a["L"])
    old, new = implicit(t, 1, work), implicit(t + s, 1, work)
    r0, r1 = polynomial(PLUS, t, 0, work), polynomial(PLUS, t + s, 0, work)
    rg, rh = polynomial(PLUS, t, 1, work), polynomial(PLUS, t, 2, work)
    gain, bound = r1 - r0, lower_bound(old["gradient"], s, F(0), L, work)
    domain = dict(theta=(F(-1, 2), F(1)), probability=(F(3, 8), F(3, 4)),
                  child_gap=(F(3, 2), F(5, 2)), alpha_lower=(F(1, 2), F(49, 192)))
    feasible = F(-1, 2) <= min(t, t+s) and max(t, t+s) <= 1
    tests = [
        ("old_matches_polynomial", old["value"], r0), ("new_matches_polynomial", new["value"], r1),
        ("gradient_matches_polynomial", old["gradient"], rg), ("old_value", r0, F(69, 64)),
        ("new_value", r1, F(1207, 768)), ("encoder_contribution", old["encoder"], F(4, 3)),
        ("probability_noise_contribution", old["probability"] + old["normalization"], F(31, 48)),
        ("full_gradient", rg, F(95, 48)), ("implicit_residuals", (old["residual"], new["residual"]), (F(0), F(0))),
        ("child_sensitivity_sum", sum(old["alpha"]), F(4, 3)),
        ("sample_child_sensitivities_positive", all(v > 0 for row in (old, new) for v in row["alpha"]), True),
        ("uniform_profile_margin", (F(1, 4) * (1 - F(3, 4) * F(5, 2) / 8) / F(3, 4)), domain["alpha_lower"][1]),
        ("curvature_lower", rh, -L), ("true_gain", gain, F(379, 768)),
        ("bound_is_tight", bound, gain), ("strict_accept", feasible and bound > 0, True)]
    return dict(old=old, new=new, reference=(r0, r1, rg, rh), domain=domain, gain=gain, bound=bound, feasible=feasible), tests


def e2(a, work):
    t, s, L, eps = F(a["theta"]), F(a["step"]), F(a["L"]), F(a["epsilon"])
    old = implicit(t, 1, work)
    r0, r1 = polynomial(PLUS, t, 0, work), polynomial(PLUS, t + s, 0, work)
    rg = polynomial(PLUS, t, 1, work)
    bad = old["encoder"] + old["probability"]
    error = abs(bad - rg)
    corrected, false_bound = lower_bound(bad, s, eps, L, work), lower_bound(bad, s, F(0), L, work)
    feasible = F(-1, 2) <= min(t, t+s) and max(t, t+s) <= 1
    tests = [
        ("true_gradient", old["gradient"], rg), ("omitted_normalization_gradient", bad, F(2)),
        ("actual_gradient_error", error, F(1, 48)), ("declared_error_covers", error <= eps, True),
        ("corrected_bound", corrected, F(379, 768)), ("corrected_bound_is_tight", corrected, r1 - r0),
        ("false_bound", false_bound, F(383, 768)), ("false_overstatement", false_bound - (r1 - r0), F(1, 192)),
        ("false_bound_violates", false_bound > r1 - r0, True), ("corrected_strict_accept", feasible and corrected > 0, True)]
    return dict(old=old, reference=(r0, r1, rg), estimated_gradient=bad, error=error, epsilon=eps,
                true_gain=r1 - r0, corrected_bound=corrected, false_bound=false_bound, feasible=feasible), tests


def e3(a, work):
    t, s, L = F(a["theta"]), F(a["step"]), F(a["L"])
    old, new = implicit(t, -1, work), implicit(t + s, -1, work)
    r0, r1 = polynomial(MINUS, t, 0, work), polynomial(MINUS, t + s, 0, work)
    rg, rh = polynomial(MINUS, t, 1, work), polynomial(MINUS, t, 2, work)
    bad = old["probability"] + old["normalization"]
    good_bound, bad_bound = lower_bound(rg, s, F(0), L, work), lower_bound(bad, s, F(0), L, work)
    feasible = F(-1, 2) <= min(t, t+s) and max(t, t+s) <= 1
    tests = [
        ("full_gradient_matches", old["gradient"], rg), ("full_gradient_value", rg, F(-2, 3)),
        ("omitted_encoder_gradient", bad, F(2, 3)), ("encoder_contribution", old["encoder"], F(-4, 3)),
        ("both_values_match", (old["value"], new["value"]), (r0, r1)),
        ("true_gain", r1 - r0, F(-43, 256)), ("wrong_bound", bad_bound, F(127, 768)),
        ("correct_bound_tight", good_bound, r1 - r0), ("wrong_gate_accepts", bad_bound > 0, True),
        ("correct_gate_rejects", good_bound > 0, False), ("gradient_sign_reversal", rg * bad < 0, True),
        ("curvature_and_support", rh == -L and all(0 < row["p"] < 1 for row in (old, new)), True)]
    return dict(old=old, new=new, reference=(r0, r1, rg, rh), omitted_gradient=bad,
                true_gain=r1 - r0, correct_bound=good_bound, false_bound=bad_bound, feasible=feasible), tests


def quadratic_case(name, a, work):
    t, s, L = F(a["theta"]), F(a["step"]), F(a["L"])
    coefficients = ("0", "1", "-1") if name == "E4" else ("0", "0", "1")
    r0, r1 = polynomial(coefficients, t, 0, work), polynomial(coefficients, t + s, 0, work)
    g, curvature = polynomial(coefficients, t, 1, work), polynomial(coefficients, t, 2, work)
    bound = lower_bound(g, s, F(0), L, work)
    expected_gain = F(-3, 4) if name == "E4" else F(1, 16)
    expected_bound = F(-3, 4) if name == "E4" else F(-1, 16)
    tests = [
        ("old_value", r0, F(0)), ("new_value", r1, expected_gain),
        ("gradient", g, F(1) if name == "E4" else F(0)),
        ("curvature", curvature, F(-2) if name == "E4" else F(2)),
        ("valid_lower_curvature", curvature >= -L, True), ("true_gain", r1 - r0, expected_gain),
        ("sufficient_lower_bound", bound, expected_bound), ("gate_accepts", bound > 0, False),
        ("actual_improvement", r1 > r0, name == "E5")]
    return dict(coefficients=coefficients, reference=(r0, r1, g, curvature), step=s,
                true_gain=r1 - r0, bound=bound, feasible=True), tests


def e6(a, work):
    t, s, eps = F(a["theta"]), F(a["step"]), F(a["value_error"])
    rows = chebyshev_dual(a["degree"], t, work)
    closed = [dict(degree=n, value=F(0) if n % 2 else F((-1) ** (n // 2)),
                   derivative=F(n * (-1) ** (n // 2)) if n % 2 else F(0)) for n in range(66)]
    tick(work, "chebyshev_closed_levels", len(closed))
    r0, r1 = polynomial(("0", "-1"), t, 0, work), polynomial(("0", "-1"), t + s, 0, work)
    g = polynomial(("0", "-1"), t, 1, work)
    estimate, error = g + rows[-1]["derivative"] / 16, abs(rows[-1]["derivative"] / 16)
    wrong, correct = lower_bound(estimate, s, eps, F(0), work), lower_bound(estimate, s, error, F(0), work)
    tests = [
        ("trace_count", len(rows), 66), ("chebyshev_gradient", rows[-1]["derivative"], F(65)),
        ("chebyshev_value", rows[-1]["value"], F(0)), ("true_gradient", g, F(-1)),
        ("critic_gradient", estimate, F(49, 16)), ("gradient_error", error, F(65, 16)),
        ("true_gain", r1 - r0, F(-1, 64)), ("wrong_value_error_bound", wrong, F(3, 64)),
        ("correct_gradient_error_bound", correct, F(-1, 64)), ("wrong_accepts", wrong > 0, True),
        ("correct_rejects", correct > 0, False), ("gradient_error_exceeds_value_error", error > eps, True),
        ("independent_closed_degree_reference", rows, closed)]
    return dict(recurrence=rows, analytic_at_zero=closed, reference=(r0, r1, g), estimated_gradient=estimate,
                gradient_error=error, value_error_bound=eps, true_gain=r1 - r0, wrong_bound=wrong,
                correct_bound=correct, feasible=(-1 <= min(t, t+s) and max(t, t+s) <= 1), uniform_bound_basis="T_n(cos t)=cos(nt); analytic input, not a finite-grid proof"), tests


def e7(a, work):
    ts, budget = tuple(F(t) for t in a["theta"]), F(a["budget"])
    rows = [completion_paths(t, budget, a["horizon"], work) for t in ts]
    best = [max(v["value"] for v in row.values() if v["complete"]) for row in rows]
    winners = [tuple(k for k, v in row.items() if v["complete"] and v["value"] == b) for row, b in zip(rows, best)]
    formal = tuple(1 + t for t in ts)
    tests = [
        ("old_a_completes", rows[0]["a"]["complete"], True), ("old_safe_completes", rows[0]["safe"]["complete"], True),
        ("new_a_rejected", rows[1]["a"]["complete"], False), ("new_safe_completes", rows[1]["safe"]["complete"], True),
        ("planned_costs", tuple(row["a"]["planned_total"] for row in rows), (F(1), F(17, 16))),
        ("unconstrained_formal_values", formal, (F(1), F(17, 16))),
        ("old_replayed_values", (rows[0]["a"]["value"], rows[0]["safe"]["value"]), (F(1), F(0))),
        ("old_best_feasible", best[0], F(1)), ("new_best_feasible", best[1], F(0)),
        ("feasible_winners", winners, [("a",), ("safe",)]),
        ("rejected_event_is_stop", rows[1]["a"]["trace"][-1]["event"], "STOP"),
        ("rejected_stop_not_paid", rows[1]["a"]["paid"], F(9, 16)),
        ("rejected_remaining_budget", rows[1]["a"]["remaining"], F(7, 16)),
        ("formal_gain_but_infeasible_step", formal[1] > formal[0] and not rows[1]["a"]["complete"], True)]
    return dict(paths=rows, theta=ts, unconstrained_values=formal, best_feasible=best,
                winners=winners, fixed_a_update_feasible=False, feasible_value_change=best[1] - best[0]), tests


def e8(a, work):
    old, e0, e1 = F(a["old"]), F(a["old_error"]), F(a["new_error"])
    news, rows = tuple(F(x) for x in a["new"]), []
    for new in news:
        tick(work, "endpoint_bound_calls")
        corners = [dict(old=x, new=y, difference=y-x) for x, y in product((old-e0, old+e0), (new-e1, new+e1))]
        tick(work, "endpoint_corner_pairs", len(corners))
        rows.append(dict(estimate=new, observed_gain=new-old, lower=new-old-e0-e1,
                         corners=corners, minimum=min(c["difference"] for c in corners)))
    actual_old, actual_new = F(1, 10), F(1, 20)
    tests = [
        ("observed_gaps", tuple(r["observed_gain"] for r in rows), (F(3, 20), F(1, 4))),
        ("lower_bounds", tuple(r["lower"] for r in rows), (F(-1, 20), F(1, 20))),
        ("all_corners_reference", tuple(r["minimum"] for r in rows), tuple(r["lower"] for r in rows)),
        ("true_counterexample_gain", actual_new-actual_old, F(-1, 20)),
        ("counterexample_inside_intervals", abs(actual_old-old)<=e0 and abs(actual_new-news[0])<=e1, True),
        ("first_naive_accepts", rows[0]["observed_gain"]>0, True),
        ("first_correct_rejects", rows[0]["lower"]>0, False),
        ("second_correct_accepts", rows[1]["lower"]>0, True),
        ("second_worst_case_gain", rows[1]["minimum"], F(1, 20)),
        ("corner_counts", tuple(len(r["corners"]) for r in rows), (4, 4))]
    return dict(interval_trials=rows, counterexample=(actual_old, actual_new), feasible=True), tests


def build_case(name, work):
    if name not in CASES:
        raise ValueError(name)
    tick(work, "case_calls")
    a = INPUTS[name]
    if name in ("E4", "E5"):
        return quadratic_case(name, a, work)
    return {"E1": e1, "E2": e2, "E3": e3, "E6": e6, "E7": e7, "E8": e8}[name](a, work)
