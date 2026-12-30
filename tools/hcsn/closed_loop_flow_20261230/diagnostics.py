"""Continuous-time/contraction diagnostics, separate from the discrete BP oracle."""
import math
import numpy as np
from scipy.integrate import solve_ivp
import torch
from . import cases, model, reference


def tensor(value):
    return torch.tensor(value, dtype=torch.float64)


def arrays(result):
    return result["p_history"].detach().numpy(), result["q_history"].detach().numpy()


def continuous(p, q, W, H, c, kind, duration, times, check, counts, protocol, label):
    before = counts["continuous_ODE_rhs_calls"]
    initial = np.r_[p.ravel(), q.ravel()]
    function = cases.input_function(kind)
    field = lambda t, s: reference.continuous_rhs(t, s, W, H, c, function)
    solution = solve_ivp(field, (0., duration), initial, method="DOP853", t_eval=times,
                         rtol=protocol["ode_rtol"], atol=protocol["ode_atol"])
    check("continuous_ODE_success", solution.success, label)
    check("continuous_ODE_rhs_accounting", counts["continuous_ODE_rhs_calls"]-before == solution.nfev, label)
    if not solution.success or not np.isfinite(solution.y).all():
        raise ArithmeticError("continuous ODE reference failed: " + str(solution.message))
    values = solution.y.T
    return values[:, :6].reshape(-1, 2, 3), values[:, 6:].reshape(-1, 2, 2, 3), solution.nfev


def run_convergence(c, check, counts, protocol):
    p, q, W, H = cases.initial()
    duration = protocol["convergence"]["duration"]
    op, oq, calls = continuous(p, q, W, H, c, "smooth", duration, [duration],
                               check, counts, protocol, "time_convergence")
    rows, errors = [], []
    for steps in protocol["convergence"]["steps"]:
        table = cases.input_table("smooth", duration, steps)
        result = model.trajectory(*map(tensor, (p, q, W, H, c, table)), duration=duration, steps=steps)
        actual_p, actual_q = arrays(result)
        error = float(cases.distance(actual_p[-1], actual_q[-1], op[-1], oq[-1]))
        errors.append(error)
        rows.append({"steps": steps, "weighted_state_error": error,
                     "p": actual_p[-1].tolist(), "q": actual_q[-1].tolist()})
    check("time_convergence_errors_resolved", min(errors) > protocol["convergence"]["resolution_floor"])
    if min(errors) <= 0 or not np.isfinite(errors).all():
        raise ArithmeticError("invalid time convergence error")
    orders = [math.log(errors[i]/errors[i+1], 2) for i in range(len(errors)-1)]
    check("time_errors_decrease", all(a > b for a, b in zip(errors[:-1], errors[1:])))
    lo, hi = protocol["convergence"]["observed_order_interval"]
    check("first_order_time_convergence", all(lo <= x <= hi for x in orders))
    return {"scheme": "left-sampled external input and old-state exponential Euler",
            "continuous_p": op[-1].tolist(), "continuous_q": oq[-1].tolist(),
            "ODE_rhs_calls": calls, "grids": rows, "observed_orders": orders,
            "scope": "combined input/state freezing error to a smooth-input continuous ODE, not a BP oracle"}


def run_contraction(c, check, counts, protocol):
    p, q, W, H = cases.initial()
    other_p, other_q = cases.alternate_initial()
    duration, steps = protocol["contraction"]["duration"], protocol["contraction"]["steps"]
    table = cases.input_table("constant", duration, steps)
    histories = []
    for ip, iq in ((p, q), (other_p, other_q)):
        result = model.trajectory(*map(tensor, (ip, iq, W, H, c, table)), duration=duration, steps=steps)
        histories.append(arrays(result))
    distances = cases.distance(*histories[0], *histories[1])
    d0, h = float(distances[0]), duration/steps
    rho = (1+math.exp(-h/4))/2
    discrete_bound = d0*rho**np.arange(steps+1)
    tolerance = protocol["contraction"]["numeric_allowance"]
    check("two_distinct_complete_initial_states", d0 > 0)
    check("discrete_rho_global_envelope", np.max(distances-discrete_bound) <= tolerance)
    check("discrete_rho_stepwise", np.max(distances[1:]-rho*distances[:-1]) <= tolerance)
    p_error = max(float(np.max(np.abs(ph.sum(-1)-1))) for ph, _ in histories)
    p_min = min(float(ph.min()) for ph, _ in histories)
    q_violation = max(max(float(np.max(-qh)), float(np.max(qh-np.array([4., 1., .25]))))
                      for _, qh in histories)
    check("contraction_discrete_probability_invariant", p_error <= tolerance and p_min >= -tolerance)
    check("contraction_discrete_memory_invariant", q_violation <= tolerance)
    grid = np.linspace(0., duration, steps+1)
    continuous_histories, calls = [], []
    for index, (ip, iq) in enumerate(((p, q), (other_p, other_q))):
        op, oq, nfev = continuous(ip, iq, W, H, c, "constant", duration, grid,
                                  check, counts, protocol, "contraction_"+str(index))
        continuous_histories.append((op, oq))
        calls.append(nfev)
    ode_distances = cases.distance(*continuous_histories[0], *continuous_histories[1])
    continuous_bound = d0*np.exp(-grid/8)
    check("continuous_exp_gamma_envelope", np.max(ode_distances-continuous_bound) <= tolerance)
    check("continuous_pair_initial_distance", abs(float(ode_distances[0])-d0) <= tolerance)
    def pack(pair):
        return {"p_history": pair[0].tolist(), "q_history": pair[1].tolist()}
    return {"weighted_distance_definition": "max(cell probability L1, lambda_m*abs(memory difference))",
            "duration": duration, "steps": steps, "initial_distance": d0, "rho": rho,
            "continuous_gamma": .125, "numeric_allowance": tolerance,
            "times": grid.tolist(), "discrete_distances": distances.tolist(),
            "discrete_bound": discrete_bound.tolist(), "continuous_distances": ode_distances.tolist(),
            "continuous_bound": continuous_bound.tolist(), "ODE_rhs_calls": calls,
            "discrete_trajectories": [pack(x) for x in histories],
            "continuous_trajectories": [pack(x) for x in continuous_histories],
            "scope": "same fixed input/parameters, two complete initial states; finite numerical consistency"}
