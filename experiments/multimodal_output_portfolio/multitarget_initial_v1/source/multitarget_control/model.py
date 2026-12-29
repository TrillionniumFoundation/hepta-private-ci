"""Full 20D NDU and fixed-control initial-state partials; no law parameter path."""
from fractions import Fraction
import math
from scalar_control import h_slope, implicit_root
from .common import Work, exact_feasibility, feasibility, support_full
from .waterfill import curve, row as water_row


def _evaluate(profile, q, work, root_tolerance):
    feasible = feasibility(q)
    exact = exact_feasibility(q)
    if not feasible["observed_feasible"] or not exact["dyadic_feasible"]:
        raise ValueError("complete dyadic feasible policy required")
    first_state = [math.fsum((profile.initial[i], q[0][i])) for i in range(4)]
    last_state = [[math.fsum((profile.initial[i], q[0][i], q[j+1][i])) for i in range(4)] for j in range(4)]
    if any(not 0 <= s <= profile.length[i] for values in [first_state]+last_state for i, s in enumerate(values)):
        raise ValueError("actual absolute state left the declared [0,L] box")
    first = [curve(first_state[i], profile.alpha[i], profile.length[i]) for i in range(4)]
    deadline, late, rhs, roots, derivatives, last_curves = [], [], [], [], [], []
    for j in range(4):
        deadline.append(-math.fsum((first[i][0]-profile.deadline_targets[j][i])**2 for i in range(4)))
        last = [curve(last_state[j][i], profile.alpha[i], profile.length[i]) for i in range(4)]
        last_curves.append(last)
        net = -math.fsum((last[i][0]-profile.late_targets[j][i])**2 for i in range(4))
        net -= math.fsum(profile.price[i]*q[j+1][i] for i in range(4))
        root = implicit_root(net, profile, work.state, root_tolerance)
        rhs.append(net)
        late.append(root[0])
        roots.append(root)
        derivatives.append([2*last[i][1]*(profile.late_targets[j][i]-last[i][0]) for i in range(4)])
    events, probabilities = deadline+late, profile.probability
    mean = math.fsum(p*v for p, v in zip(probabilities, events))
    variance = math.fsum(probabilities[e]*(events[e]-mean)**2 for e in range(8))
    norm = math.sqrt(variance/profile.dt)
    scale = math.hypot(1, norm)
    root_rhs = mean-profile.dt*profile.risk_weight*(norm*(norm/(scale+1)))
    root_rhs -= math.fsum(profile.price[i]*q[0][i] for i in range(4))
    outer = implicit_root(root_rhs, profile, work.state, root_tolerance)
    slope = h_slope(outer[0], profile)
    risk_partials = [probabilities[e]*(1-profile.risk_weight*(events[e]-mean)/scale) for e in range(8)]
    weights = [v/slope for v in risk_partials]
    late_slopes = [h_slope(v, profile) for v in late]
    factors = [weights[j+4]/late_slopes[j] for j in range(4)]
    gz = [math.fsum(weights[j]*2*first[i][1]*(profile.deadline_targets[j][i]-first[i][0])
                     + factors[j]*derivatives[j][i] for j in range(4)) for i in range(4)]
    gx = [gz[i]-profile.price[i]/slope for i in range(4)]
    gy = [[factors[j]*(derivatives[j][i]-profile.price[i]) for i in range(4)] for j in range(4)]
    gradient = [gx]+gy
    gap = support_full(gradient)-math.fsum(gradient[j][i]*q[j][i] for j in range(5) for i in range(4))
    if (not all(math.isfinite(v) for vector in gradient+[gz] for v in vector)
            or not math.isfinite(gap) or min(weights) <= 0):
        raise ArithmeticError("nonfinite or nonmonotone full NDU evaluation")
    return {"value": outer[0], "policy": q, "gradient": gradient, "initial_gradient": gz,
            "gamma_full": gap, "feasibility": feasible, "exact_feasibility": exact,
            "first_state": first_state, "last_state": last_state, "deadline": deadline,
            "late_rhs": rhs, "late": late, "late_roots": roots, "outer_root": outer,
            "root_rhs": root_rhs, "outer_slope": slope, "weights": weights,
            "late_factors": factors, "mean": mean, "variance": variance,
            "atom_values": events, "event_probabilities": probabilities, "risk_scale": scale,
            "risk_partials": risk_partials, "late_slopes": late_slopes,
            "first_curve_values_slopes": first, "last_curve_values_slopes": last_curves,
            "initial_partial_scope": "fixed control and fixed law/fee/clock/target; no carry multiplier subtraction"}


def full(profile, q, work, root_tolerance=4e-14):
    work.begin("full", [list(values) for values in q])
    try:
        answer = _evaluate(profile, q, work, root_tolerance)
        work.complete()
        return answer
    except BaseException as error:
        work.attach(error)
        raise


def reduced(profile, x, work, root_tolerance=4e-14):
    work.begin("reduced", list(x))
    try:
        if len(x) != 4 or any(not math.isfinite(v) or v < 0 for v in x):
            raise ValueError("finite nonnegative early point required")
        reserve = 1-sum((Fraction(v) for v in x), Fraction())
        if reserve < 0:
            raise ValueError("early dyadic sum exceeds one")
        rows = []
        work.state["current_query"]["completed_water_rows"] = rows
        for j in range(4):
            rows.append(water_row(profile, x, j, reserve, work))
        q = [list(x)]+[r["amounts"] for r in rows]
        work.state["current_query"]["policy"] = q
        answer = _evaluate(profile, q, work, root_tolerance)
        # This proxy is an exact envelope only at the real canonical late optimum.
        # The final gate uses the actual full20D residual regardless of this proxy.
        weighted_lambda = math.fsum(max(0.0, *r) for r in answer["gradient"][1:])
        proxy = [v-weighted_lambda for v in answer["gradient"][0]]
        simple_gap = max(0.0, *proxy)-math.fsum(v*x_i for v, x_i in zip(proxy, x))
        row_gaps = [float(reserve)*max(0.0, *answer["gradient"][j+1])
                    - math.fsum(answer["gradient"][j+1][i]*q[j+1][i] for i in range(4)) for j in range(4)]
        error_bound = math.fsum(profile.probability[j+4]*(1+profile.risk_weight*math.sqrt(
            profile.dt*(1-profile.probability[j+4])/profile.probability[j+4]))
            * max(0.0, rows[j]["simplex_gap_observed"]) for j in range(4))
        error_bound /= (profile.h_linear-profile.h_curvature)**2
        answer.update(early=list(x), reserve=float(reserve), reserve_exact=str(reserve),
                      activity=[r["branch"] for r in rows], late_amounts=[r["amounts"] for r in rows],
                      water_rows=rows, reduced_gradient=proxy, gamma_simplex=simple_gap,
                      gamma_difference=answer["gamma_full"]-simple_gap,
                      weighted_row_gaps_observed=row_gaps,
                      gap_decomposition_error=answer["gamma_full"]-simple_gap-math.fsum(row_gaps),
                      weighted_lambda=weighted_lambda, inner_value_gap_bound_observed=error_bound,
                      derivative_scope="inexact waterfill envelope proxy; full20D final gate",
                      formal_inner_error_certificate=False)
        work.complete()
        return answer
    except BaseException as error:
        work.attach(error)
        raise
