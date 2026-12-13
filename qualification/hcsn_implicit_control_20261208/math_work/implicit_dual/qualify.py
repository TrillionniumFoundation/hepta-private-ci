"""Predeclared finite-model qualification of the new implicit controller.

54 contracts = 3 discounts x 3 clocks x 3 drives x 2 complete initial laws.
For each: independent dense primal, six tangent directions and three FD steps.
All oracle finite differences use the separately assembled dense Bellman chain.
"""
from pathlib import Path
import hashlib
import json
import platform
import time

import numpy as np

from controller import Controller
import dense_oracle as dense


HERE = Path(__file__).resolve().parent
FD_STEPS = (1e-3, 3e-4, 1e-4)
PRIMAL_TOL = 3e-10
GRAD_TOL = 2e-7
MASS_TOL = 2e-12


def vec(result):
    return np.r_[result["control"], result["observables"]]


def serializable(v):
    if isinstance(v, np.ndarray):
        return v.tolist()
    if isinstance(v, (np.floating, np.integer)):
        return v.item()
    if isinstance(v, dict):
        return {k: serializable(x) for k, x in v.items()}
    if isinstance(v, list):
        return [serializable(x) for x in v]
    return v


def qualify():
    started = time.perf_counter()
    rng = np.random.default_rng(12082026)
    rows = []
    worst_primal, worst_gradient, worst_mass = 0., 0., 0.
    largest_detached_error = 0.
    for discount in (.1, .3, 1.):
        for dt in (.025, .0125, .00625):
            ctl = Controller(discount=discount, dt=dt)
            for drive in (-20., 0., 20.):
                for law_id in range(2):
                    law = (rng.dirichlet(np.full(ctl.states, 2.)) if law_id == 0
                           else .9 * ctl.reset_law + .1 / ctl.states)
                    raw = np.array([.9, -1.1]) if len(rows) % 2 == 0 else np.array([-.7, 1.2])
                    result = ctl.solve_raw(drive, law, raw)
                    actual = vec(result)
                    reference = dense.solve(drive, law, result["gains"], discount, dt)
                    primal_error = float(np.max(np.abs(actual-reference)))
                    worst_primal = max(worst_primal, primal_error)
                    assert primal_error <= PRIMAL_TOL
                    assert result["control_error_bound"] <= 1e-10
                    assert result["implicit_denominator"] >= 1-result["contraction_bound"]-1e-12
                    assert np.min(result["value_fields"]) >= -1e-12
                    assert np.max(result["value_fields"]) <= 1+1e-12
                    P, _, _ = dense.transition(result["control"], dt)
                    mass_error = float(np.max(np.abs(P.sum(axis=1)-1)))
                    worst_mass = max(worst_mass, mass_error)
                    assert mass_error <= MASS_TOL and P.min() >= -1e-13

                    # Direction vector has [drive, raw_call_gain, raw_event_gain, complete law].
                    directions = []
                    for j in range(3):
                        direction = np.zeros(3+ctl.states)
                        direction[j] = 1
                        directions.append(direction)
                    for _ in range(3):
                        direction = rng.normal(size=3+ctl.states)
                        direction[3:] -= direction[3:].mean()
                        direction /= np.linalg.norm(direction)
                        directions.append(direction)
                    checks = []
                    for direction_id, direction in enumerate(directions):
                        a, raw_direction, state_direction = direction[0], direction[1:3], direction[3:]
                        predicted = np.r_[
                            result["control_drive_derivative"]*a
                            + result["control_raw_gain_derivatives"]@raw_direction
                            + result["control_law_derivative"]@state_direction,
                            result["observable_drive_derivatives"]*a
                            + result["observable_raw_gain_jacobian"]@raw_direction
                            + result["observable_law_jacobian"]@state_direction,
                        ]
                        for step in FD_STEPS:
                            plus_gain = ctl.gains_from_raw(raw+step*raw_direction)[0]
                            minus_gain = ctl.gains_from_raw(raw-step*raw_direction)[0]
                            plus = dense.solve(drive+step*a, law+step*state_direction,
                                               plus_gain, discount, dt)
                            minus = dense.solve(drive-step*a, law-step*state_direction,
                                                minus_gain, discount, dt)
                            finite_difference = (plus-minus)/(2*step)
                            error = float(np.max(np.abs(predicted-finite_difference)))
                            worst_gradient = max(worst_gradient, error)
                            assert error <= GRAD_TOL
                            checks.append({"direction": direction_id, "step": step,
                                           "analytic": predicted, "dense_fd": finite_difference,
                                           "max_absolute_error": error})
                    # Removing the implicit denominator is a real numerical negative control.
                    detached_drive_derivative = 1-(result["control"]/ctl.limit)**2
                    detached_error = abs(result["control_drive_derivative"]-detached_drive_derivative)
                    largest_detached_error = max(largest_detached_error, detached_error)
                    rows.append({"discount": discount, "dt": dt, "drive": drive,
                                 "law_id": law_id, "law": law, "raw_gains": raw,
                                 "gains": result["gains"], "bounds": ctl.value_derivative_bounds,
                                 "values": actual, "dense_values": reference,
                                 "primal_error": primal_error, "gradient_checks": checks,
                                 "contraction_bound": result["contraction_bound"],
                                 "implicit_denominator": result["implicit_denominator"],
                                 "fixed_point_residual": result["residual"],
                                 "root_price_evaluations": result["root_price_evaluations"],
                                 "detached_drive_derivative_error": detached_error,
                                 "transition_mass_error": mass_error})
    assert largest_detached_error > 1e-5

    # Point-mass boundary laws and a direct fixed-point iteration verify interfaces.
    ctl = Controller()
    gains = ctl.gains_from_raw(np.array([.9, -1.1]))[0]
    corners = []
    for node in (0, ctl.grid-1, ctl.grid, ctl.states-1):
        law = np.zeros(ctl.states)
        law[node] = 1
        solved = ctl.solve(0., law, gains)
        iterations = []
        for initial in (-ctl.limit, ctl.limit):
            u = initial
            residuals = []
            for k in range(120):
                values, _ = ctl.fields(u)
                new = ctl.limit*np.tanh((gains@(law@values))/ctl.limit)
                residuals.append(float(abs(new-u)))
                u = float(new)
                if residuals[-1] < 1e-12:
                    break
            assert abs(u-solved["control"]) < 1e-10
            iterations.append({"initial": initial, "steps": k+1,
                               "residuals": residuals, "root_error": abs(u-solved["control"])})
        corners.append({"node": node, "control": solved["control"], "iterations": iterations})

    rejections = []
    bads = {
        "zero discount": lambda: Controller(discount=0),
        "invalid contraction budget": lambda: Controller(budget=1),
        "unsupported clock": lambda: Controller(dt=.02),
        "negative mass": lambda: ctl.solve(0., np.r_[-1., np.ones(ctl.states-1)*2/(ctl.states-1)], gains),
        "incomplete state": lambda: ctl.solve(0., np.ones(ctl.grid)/ctl.grid, gains),
        "unsafe feedback": lambda: ctl.solve(0., ctl.reset_law, np.ones(2)*100),
        "nonfinite drive": lambda: ctl.solve(np.nan, ctl.reset_law, gains),
    }
    for name, fn in bads.items():
        try:
            fn()
        except (ValueError, ArithmeticError) as error:
            rejections.append({"case": name, "exception": type(error).__name__, "message": str(error)})
        else:
            raise AssertionError("Invalid case accepted: "+name)

    hashes = {str(p.relative_to(HERE)): hashlib.sha256(p.read_bytes()).hexdigest()
              for p in (HERE/"controller.py", HERE/"dense_oracle.py", HERE/"qualify.py", HERE/"UPSTREAM_MANIFEST.json")}
    return {"schema": "hcsn.implicit-dual.v1", "result": "PASS",
            "scope": "Finite-model local implicit control; no global network value/quality claim",
            "environment": {"python": platform.python_version(), "numpy": np.__version__},
            "source_hashes": hashes,
            "protocol": {"contracts": 54, "directions_per_contract": 6,
                         "fd_steps": FD_STEPS, "primal_tolerance": PRIMAL_TOL,
                         "gradient_tolerance": GRAD_TOL, "mass_tolerance": MASS_TOL},
            "summary": {"contracts": len(rows), "direction_step_checks": len(rows)*6*len(FD_STEPS),
                        "scalar_derivative_comparisons": len(rows)*6*len(FD_STEPS)*3,
                        "max_primal_absolute_error": worst_primal,
                        "max_derivative_absolute_error": worst_gradient,
                        "max_transition_mass_error": worst_mass,
                        "max_detached_drive_derivative_error": largest_detached_error,
                        "elapsed_seconds": time.perf_counter()-started},
            "contracts": rows, "corner_laws": corners, "rejections": rejections}


if __name__ == "__main__":
    out = HERE/"RESULTS.json"
    if out.exists():
        raise SystemExit("Refusing to overwrite RESULTS.json")
    result = serializable(qualify())
    out.write_text(json.dumps(result, indent=2)+"\n")
    print(json.dumps(result["summary"], indent=2))
