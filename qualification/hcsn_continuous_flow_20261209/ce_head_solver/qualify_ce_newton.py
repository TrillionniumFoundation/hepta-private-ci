"""Independent small-construction checks; never reads HCSN samples or models."""
import argparse
import json
import math
from pathlib import Path

import numpy as np

from ce_newton import CEProblem, Options, solve


def checks(require_torch=False):
    rng = np.random.default_rng(1082026)
    x = np.column_stack((rng.normal(size=(47, 5)), np.ones(47)))
    y = np.arange(47) % 4
    theta = rng.normal(scale=0.4, size=(6, 4))
    direction = rng.normal(size=theta.shape)
    direction /= np.linalg.norm(direction)
    problem = CEProblem(x, y, 4, 0.17)
    objective, gradient, p = problem.terms(theta)
    hessian_direction = problem.hessian_vector(p, direction)
    eps = 2e-5
    plus, gp, _ = problem.terms(theta + eps * direction)
    minus, gm, _ = problem.terms(theta - eps * direction)
    first_error = abs((plus - minus) / (2 * eps) - np.sum(gradient * direction))
    second_error = float(np.max(np.abs((gp - gm) / (2 * eps) - hessian_direction)))
    assert first_error < 1e-8, first_error
    assert second_error < 1e-8, second_error
    another = rng.normal(size=theta.shape)
    ha = problem.hessian_vector(p, another)
    symmetry_error = float(abs(np.sum(another * hessian_direction) - np.sum(direction * ha)))
    assert symmetry_error < 1e-10, symmetry_error

    # Independent global oracle: intercept-only optimum = empirical class frequencies.
    counts = np.array([9, 15, 24])
    iy = np.repeat(np.arange(3), counts)
    ix = np.ones((len(iy), 1))
    start = np.array([[-1.3, 0.7, 2.1]])
    found, result = solve(ix, iy, start, 0.3,
                          Options(gradient_tolerance=1e-11, max_seconds=20))
    assert result["status"] == "converged", result
    logits = found[0] - found[0].max()
    predicted = np.exp(logits) / np.exp(logits).sum()
    expected = counts / counts.sum()
    oracle_probability_error = float(np.max(np.abs(predicted - expected)))
    oracle_entropy_error = abs(result["objective"] + float(np.sum(expected * np.log(expected))))
    assert oracle_probability_error < 2e-11, oracle_probability_error
    assert oracle_entropy_error < 1e-12, oracle_entropy_error
    assert abs(found.mean() - start.mean()) < 1e-12

    # A genuine nonlinear softmax problem and an independent scipy implementation.
    sx = np.column_stack((rng.normal(size=(113, 7)), np.ones(113)))
    sy = np.arange(113) % 4
    sstart = rng.normal(scale=0.2, size=(8, 4))
    sfound, sr = solve(sx, sy, sstart, 0.04,
                        Options(gradient_tolerance=1e-9, max_seconds=30))
    assert sr["status"] == "converged", sr
    from scipy.optimize import minimize
    from scipy.special import logsumexp

    def independent_objective(flat):
        current = flat.reshape(8, 4)
        z = sx @ current
        return float(np.mean(logsumexp(z, axis=1) - z[np.arange(len(sy)), sy])
                     + 0.04 * np.sum(current[:-1] ** 2) / 2)

    reference = minimize(independent_objective, sstart.ravel(), method="BFGS",
                         options={"maxiter": 1500, "gtol": 2e-7})
    reference_gap = abs(reference.fun - sr["objective"])
    assert reference_gap < 1e-9, (reference_gap, reference.message)

    torch_result = {"available": False, "executed": False}
    try:
        import torch
    except ImportError:
        if require_torch:
            raise
    else:
        torch.set_num_threads(1)
        tx = torch.tensor(x, dtype=torch.float64)
        ty = torch.tensor(y, dtype=torch.int64)
        tt = torch.tensor(theta, dtype=torch.float64, requires_grad=True)
        td = torch.tensor(direction, dtype=torch.float64)
        tl = torch.nn.functional.cross_entropy(tx @ tt, ty) + 0.17 * tt[:-1].square().sum() / 2
        tg, = torch.autograd.grad(tl, tt, create_graph=True)
        thv, = torch.autograd.grad((tg * td).sum(), tt)
        gradient_error = float(np.max(np.abs(tg.detach().cpu().numpy() - gradient)))
        hv_error = float(np.max(np.abs(thv.detach().cpu().numpy() - hessian_direction)))
        objective_error = abs(float(tl.detach()) - objective)
        assert gradient_error < 1e-12 and hv_error < 1e-12 and objective_error < 1e-12
        from run_ce_study import torch_callback, run_lbfgs
        baseline_options = Options(max_seconds=30)
        callback = torch_callback(sx, sy, 0.04)
        _, newton_record = solve(sx, sy, sstart, 0.04, baseline_options,
                                derivative_callback=callback)
        # Real parent-coordinate arrays can be column-major. This regression
        # exercises the actual LBFGS entry with unchanged values and F strides.
        fortran_start = np.asfortranarray(sstart)
        assert fortran_start.flags.f_contiguous and not fortran_start.flags.c_contiguous
        assert np.array_equal(fortran_start, sstart)
        _, lbfgs_record = run_lbfgs(sx, sy, fortran_start, 0.04, baseline_options)
        assert newton_record["status"] == "converged", newton_record
        assert lbfgs_record["status"] == "converged", lbfgs_record
        assert newton_record["backward_calls"] > 0 and lbfgs_record["backward_calls"] > 0
        newton_objective_gap = abs(newton_record["objective"] - sr["objective"])
        lbfgs_objective_gap = abs(lbfgs_record["objective"] - sr["objective"])
        assert newton_objective_gap < 1e-10 and lbfgs_objective_gap < 1e-10
        torch_result = {"available": True, "executed": True, "version": torch.__version__,
                        "objective_error": objective_error, "gradient_error": gradient_error,
                        "hessian_vector_error": hv_error,
                        "newton_callback_objective_gap": newton_objective_gap,
                        "newton_callback_gradient_max": newton_record["gradient_max"],
                        "newton_callback_backward_calls": newton_record["backward_calls"],
                        "lbfgs_objective_gap": lbfgs_objective_gap,
                        "lbfgs_gradient_max": lbfgs_record["gradient_max"],
                        "lbfgs_fortran_parent_entry_checked": True,
                        "lbfgs_backward_calls": lbfgs_record["backward_calls"]}
    return {"status": "passed", "real_model_reads": 0, "real_data_reads": 0,
            "finite_difference_gradient_error": first_error,
            "finite_difference_hessian_vector_error": second_error,
            "hessian_symmetry_error": symmetry_error,
            "intercept_global_oracle_probability_error": oracle_probability_error,
            "intercept_global_oracle_entropy_error": oracle_entropy_error,
            "independent_scipy_objective_gap": reference_gap,
            "scipy_success": bool(reference.success), "scipy_message": str(reference.message),
            "synthetic_solver_gradient_max": sr["gradient_max"],
            "synthetic_solver_newton_steps": sr["completed_newton_steps"],
            "synthetic_solver_hvp_calls": sr["hessian_vector_calls"],
            "torch": torch_result}


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--require-torch", action="store_true")
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    result = checks(args.require_torch)
    raw = json.dumps(result, indent=2, sort_keys=True, allow_nan=False) + "\n"
    if args.output:
        with args.output.open("x") as stream:
            stream.write(raw)
    print(raw, end="")
