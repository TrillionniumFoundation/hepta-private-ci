"""Independent roots, full small trees, covariance checks and grid refinement."""
import argparse
from dataclasses import replace
import hashlib
import json
import math
from pathlib import Path
import platform
import time
import traceback

import numpy as np
import scipy
from scipy.optimize import brentq

from .problems import linear_exact, linear_reference, nonlinear_control
from .solver import Driver, Problem, action_values, implicit_values, make_grid, solve


def oracle_root(mean, reward, z, dt, driver):
    link = math.tanh(z) if driver.z_link == "tanh" else z
    v = mean+dt*(reward+driver.beta*link)
    radius = dt*abs(driver.kappa)
    low, high = (v-radius)/(1-dt*driver.alpha)-1, (v+radius)/(1-dt*driver.alpha)+1
    return brentq(lambda u: u-mean-dt*(reward+driver.alpha*u+
                   driver.kappa*math.tanh(u)+driver.beta*link), low, high,
                  xtol=2e-14, rtol=4*np.finfo(float).eps)


def root_checks():
    rng = np.random.default_rng(291003)
    errors, residuals, iterations = [], [], []
    for k in range(256):
        d = Driver(*rng.uniform(-0.6, 0.6, 3), z_link=("linear" if k % 2 else "tanh"))
        dt = float(rng.uniform(0.001, 0.5))
        m, r, z = (float(x) for x in rng.normal(size=3))
        u, residual, count = implicit_values(m, r, z, dt, d)
        errors.append(abs(float(u)-oracle_root(m, r, z, dt, d)))
        residuals.append(residual); iterations.append(count)
    assert max(errors) < 5e-12
    return {"cases": len(errors), "max_brent_error": max(errors),
            "max_root_residual": max(residuals), "max_root_iterations": max(iterations)}


def projection_checks():
    p = nonlinear_control(); g = make_grid(p, 8)
    rng = np.random.default_rng(291004)
    next_value = rng.normal(size=8)
    y = np.stack((np.roll(next_value, 1), next_value, np.roll(next_value, -1)))
    mean = np.sum(g.probabilities*y[None, :, :], axis=1)
    z = np.sum(g.z_weights*y[None, :, :], axis=1)
    rem = y[None, :, :]-mean[:, None, :]-z[:, None, :]*g.noise
    zero_mean = float(abs(np.sum(g.probabilities*rem, axis=1)).max())
    zero_cov = float(abs(np.sum(g.probabilities*rem*g.noise, axis=1)).max())
    variance = np.sum(g.probabilities*rem*rem, axis=1)
    true_values = action_values(p, g, next_value, 0)[0]
    wrong_grid = replace(g, z_weights=g.z_weights*g.variance[:, None, :]/g.dt)
    wrong_values = action_values(p, wrong_grid, next_value, 0)[0]
    ablated = replace(p, driver=replace(p.driver, beta=0.0))
    zero_beta_difference = float(abs(action_values(ablated, g, next_value, 0)[0]
                                    -action_values(ablated, wrong_grid, next_value, 0)[0]).max())
    two = Problem(terminal=np.cos, drift=lambda x, a: 0.2,
                  reward=lambda t, x, a: 0.0, driver=Driver(beta=0.2),
                  period=8.0, sigma=1.0, horizon=1.0, actions=(0.0,))
    two_g = make_grid(two, 8, 1)
    two_mean = (two_g.probabilities*y[None, :, :]).sum(1)
    two_z = (two_g.z_weights*y[None, :, :]).sum(1)
    two_rem = y[None, :, :]-two_mean[:, None, :]-two_z[:, None, :]*two_g.noise
    two_variance = float((two_g.probabilities*two_rem*two_rem).sum(1).max())
    assert zero_mean < 2e-14 and zero_cov < 2e-14
    assert variance.max() > 0.01 and two_variance < 1e-27
    assert abs(true_values-wrong_values).max() > 1e-5 and zero_beta_difference == 0
    return {"states_actions": 24, "admission": g.admission,
            "maximum_orthogonal_remainder_variance": float(variance.max()),
            "remainder_mean_error": zero_mean, "remainder_noise_covariance_error": zero_cov,
            "two_point_remainder_variance": two_variance,
            "wrong_dt_divisor_action_value_error": float(abs(true_values-wrong_values).max()),
            "wrong_dt_divisor_beta_zero_difference": zero_beta_difference}


def monotonicity_checks():
    rng = np.random.default_rng(291005); errors = []; minimum = math.inf
    drivers = [Driver(), Driver(beta=-0.45, z_link="linear"),
               Driver(alpha=0.1, kappa=-0.25, beta=0.35)]
    for d in drivers:
        p = replace(nonlinear_control(), driver=d); g = make_grid(p, 16)
        value = rng.normal(size=16); u, z, _, _ = action_values(p, g, value, 0)
        fu = d.alpha+d.kappa*(1-np.tanh(u)**2)
        fz = d.beta*(1-np.tanh(z)**2) if d.z_link == "tanh" else np.full_like(z, d.beta)
        derivative = g.probabilities*(1+g.dt*fz[:, None, :]*g.noise/g.variance[:, None, :])
        derivative /= (1-g.dt*fu)[:, None, :]
        minimum = min(minimum, float(derivative.min()))
        for j in range(16):
            perturb = np.zeros(16); perturb[j] = 1e-5
            up = action_values(p, g, value+perturb, 0)[0]
            down = action_values(p, g, value-perturb, 0)[0]
            assert (up-down).min() >= -2e-13
            for branch, offset in enumerate((-1, 0, 1)):
                row = (j-offset) % 16
                errors.extend(abs((up[:, row]-down[:, row])/(2e-5)-derivative[:, branch, row]))
    assert max(errors) < 2e-8 and minimum > 0
    # This deliberately inadmissible linear-z example has a negative coefficient.
    # p=(-,+)=.125, p0=.75, dt=Sigma=.25, xi=(-1,0,1), beta=2.
    invalid_terminal_increase = 0.125+0.25*2*(-0.125/0.25)
    assert invalid_terminal_increase < 0
    rejected = []
    bad_cases = [
        ("diffusion_cfl", lambda: make_grid(nonlinear_control(), 128, 1)),
        ("z_monotonicity", lambda: make_grid(replace(nonlinear_control(), driver=Driver(beta=20)), 16)),
        ("implicit_uniqueness", lambda: make_grid(Problem(
            terminal=np.cos, drift=lambda x, a: 0, reward=lambda t, x, a: 0,
            sigma=0.01, driver=Driver(alpha=2, kappa=0, beta=0)), 8, 1)),
        ("zero_diffusion", lambda: replace(nonlinear_control(), sigma=0)),
        ("illegal_policy", lambda: solve(nonlinear_control(), 8, policy=np.zeros((1, 8)))),
    ]
    for name, operation in bad_cases:
        try:
            operation()
        except ValueError as exc:
            rejected.append({"name": name, "message": str(exc)})
        else:
            raise AssertionError("invalid profile accepted: "+name)
    return {"coordinate_derivatives": len(errors), "max_derivative_error": float(max(errors)),
            "minimum_exact_derivative": minimum, "rejections": rejected,
            "inadmissible_monotonicity_counterexample": {
                "raised_successor_value": 1, "resulting_current_value_change": invalid_terminal_increase}}


def tree_checks():
    p = replace(nonlinear_control(), horizon=0.12)
    nodes, steps = 8, 3
    solved = solve(p, nodes, steps); h = p.period/nodes; dt = p.horizon/steps
    counts = {"nodes": 0, "implicit_roots": 0}

    def tree(step, index):
        counts["nodes"] += 1
        x = index*h
        if step == steps:
            return float(p.terminal(x))
        values = []
        for a in p.actions:
            b = float(p.drift(x, a)); q = dt*p.sigma*p.sigma/(h*h)
            weights = [q/2-b*dt/(2*h), 1-q, q/2+b*dt/(2*h)]
            noises = [(-h-b*dt)/p.sigma, -b*dt/p.sigma, (h-b*dt)/p.sigma]
            ys = [tree(step+1, (index+j) % nodes) for j in (-1, 0, 1)]
            mean = sum(w*y for w, y in zip(weights, ys))
            sigma2 = sum(w*xi*xi for w, xi in zip(weights, noises))
            z = sum(w*y*xi for w, y, xi in zip(weights, ys, noises))/sigma2
            values.append(oracle_root(mean, float(p.reward(step*dt, x, a)), z, dt, p.driver))
            counts["implicit_roots"] += 1
        return max(values)

    reference = np.array([tree(0, i) for i in range(nodes)])
    error = float(abs(reference-solved["value"]).max())
    assert error < 5e-12
    return {"grid_nodes": nodes, "time_steps": steps, "actions": len(p.actions),
            "independent_tree_counts": counts, "max_value_error": error,
            "memoization_used": False, "solver_transition_or_root_called_by_tree": False}


def linear_refinement():
    records = []
    for alpha in (-0.15, 0.0, 0.2):
        for beta in (-0.4, 0.0, 0.4):
            rows = []
            for nodes in (16, 32, 64, 128):
                p = linear_reference(alpha=alpha, beta=beta); result = solve(p, nodes)
                exact_u, exact_z = linear_exact(p, result["x"])
                rows.append({"nodes": nodes, "steps": result["admission"]["steps"],
                             "u_error_inf": float(abs(result["value"]-exact_u).max()),
                             "z_error_inf": float(abs(result["z"]-exact_z).max()),
                             "max_root_residual": float(result["step_root_residuals"].max())})
            assert rows[-1]["u_error_inf"] < 0.003 and rows[-1]["z_error_inf"] < 0.004
            records.append({"alpha": alpha, "beta": beta, "grids": rows,
                            "u_refinement_improved": rows[-1]["u_error_inf"] < rows[0]["u_error_inf"],
                            "z_refinement_improved": rows[-1]["z_error_inf"] < rows[0]["z_error_inf"]})
    return {"configurations": len(records), "solves": len(records)*4, "records": records}


def nonlinear_refinement(output):
    p = nonlinear_control(); started = time.perf_counter(); reference = solve(p, 512)
    reference_seconds = time.perf_counter()-started
    rows = []; medium = None
    arrays = {"reference_value": reference["value"], "reference_z": reference["z"],
              "reference_step_root_residuals": reference["step_root_residuals"],
              "reference_step_control_gaps": reference["step_control_gaps"],
              "reference_step_root_iterations": reference["step_root_iterations"]}
    for nodes in (16, 32, 64, 128, 256):
        started = time.perf_counter(); result = solve(p, nodes, retain_history=(nodes == 128))
        target = reference["value"][::512//nodes]; target_z = reference["z"][::512//nodes]
        rows.append({"nodes": nodes, "admission": result["admission"],
                     "u_mean_uniform_grid": float(result["value"].mean()),
                     "u_reference_error_inf": float(abs(result["value"]-target).max()),
                     "z_reference_error_inf": float(abs(result["z"]-target_z).max()),
                     "max_root_residual": float(result["step_root_residuals"].max()),
                     "max_control_gap": float(result["step_control_gaps"].max()),
                     "root_error_budget_exact_arithmetic": result["root_error_budget_exact_arithmetic"],
                     "elapsed_seconds": time.perf_counter()-started})
        arrays[f"value_{nodes}"] = result["value"]
        arrays[f"z_{nodes}"] = result["z"]
        arrays[f"step_root_residuals_{nodes}"] = result["step_root_residuals"]
        arrays[f"step_control_gaps_{nodes}"] = result["step_control_gaps"]
        arrays[f"step_root_iterations_{nodes}"] = result["step_root_iterations"]
        if nodes == 128:
            medium = result
    evaluated = solve(p, 128, policy=medium["policy"])
    policy_error = float(abs(evaluated["value"]-medium["value"]).max())
    assert policy_error < 5e-12
    fixed = []
    for index, action in enumerate(p.actions):
        policy = np.full(medium["policy"].shape, index, dtype=np.uint8)
        result = solve(p, 128, policy=policy)
        difference = medium["value"]-result["value"]
        assert difference.min() > -2e-11
        fixed.append({"action": action, "value_mean": float(result["value"].mean()),
                      "feedback_gain_min": float(difference.min()),
                      "feedback_gain_max": float(difference.max()),
                      "policy_improvement_gap": float(result["step_control_gaps"].max())})
        arrays[f"constant_policy_{index}_value"] = result["value"]
        arrays[f"constant_policy_{index}_step_control_gaps"] = result["step_control_gaps"]
    arrays.update(x_128=medium["x"], policy_128=medium["policy"],
                  value_history_128=medium["value_history"], z_128=medium["z"],
                  step_root_residuals_128=medium["step_root_residuals"],
                  step_action_separations_128=medium["step_minimum_action_separations"])
    u_improved = all(rows[i+1]["u_reference_error_inf"] < rows[i]["u_reference_error_inf"]
                     for i in range(len(rows)-1))
    z_improved = all(rows[i+1]["z_reference_error_inf"] < rows[i]["z_reference_error_inf"]
                     for i in range(len(rows)-1))
    assert u_improved and z_improved
    assert rows[-1]["u_reference_error_inf"] < 1e-4 and rows[-1]["z_reference_error_inf"] < 4e-4
    np.savez_compressed(output/"CONTROL_NUMERICS.npz", **arrays)
    return {"reference_nodes": 512, "reference_admission": reference["admission"],
            "reference_seconds": reference_seconds, "reference_is_exact_continuous_solution": False,
            "reference_uses_same_solver_on_finer_grid": True,
            "reference_root_error_budget_exact_arithmetic": reference["root_error_budget_exact_arithmetic"],
            "computed_policy_gap_budget_exact_arithmetic_128": 2*medium["root_error_budget_exact_arithmetic"],
            "grids": rows, "fixed_policy_replay_error": policy_error, "constant_policy_comparisons": fixed,
            "u_refinement_improved_each_level": u_improved,
            "z_refinement_improved_each_level": z_improved,
            "reference_step_root_residuals": reference["step_root_residuals"].tolist()}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output-dir", type=Path, required=True)
    args = parser.parse_args(); args.output_dir.mkdir(parents=True, exist_ok=False)
    source = Path(__file__).parent
    report = {"schema": "hepta.general-ndu-control-qualification.v1", "all_passed": False,
              "scope": "Numerical nonlinear scalar periodic NDU control; no natural decoder or neural solver claim",
              "environment": {"python": platform.python_version(), "numpy": np.__version__,
                              "scipy": scipy.__version__, "platform": platform.system()},
              "source_sha256": {n: hashlib.sha256((source/n).read_bytes()).hexdigest()
                 for n in ("__init__.py", "solver.py", "problems.py", "qualify.py")}}
    started = time.perf_counter()
    try:
        for name, function in (("independent_roots", root_checks), ("noise_projection", projection_checks),
                               ("monotonicity", monotonicity_checks), ("independent_tree", tree_checks),
                               ("known_linear_refinement", linear_refinement)):
            report[name] = function()
            print(json.dumps({"completed": name}), flush=True)
        report["nonlinear_unknown_solution"] = nonlinear_refinement(args.output_dir)
        report["all_passed"] = True
    except Exception:
        report["failure"] = traceback.format_exc()
        raise
    finally:
        report["elapsed_seconds"] = time.perf_counter()-started
        (args.output_dir/"QUALIFICATION.json").write_text(json.dumps(report, indent=2, allow_nan=False)+"\n")
    print(json.dumps({"all_passed": True, "elapsed_seconds": report["elapsed_seconds"]}), flush=True)


if __name__ == "__main__":
    main()
