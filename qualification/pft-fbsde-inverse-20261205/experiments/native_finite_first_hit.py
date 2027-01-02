#!/usr/bin/env python3
"""Frozen-context first-hit qualification using the exact PR #6835 generator.

This observer is new research code. It is not BatchedFlow.step's risk or call,
does not activate a model, and identifies no writer/readout/LLM parameters.
"""
import argparse
import hashlib
import importlib
import json
import math
import platform
import sys
import time
from dataclasses import asdict
from pathlib import Path

import numpy as np
import scipy
from scipy.linalg import expm, solve
from scipy.optimize import least_squares
import torch

ROOT = Path(__file__).resolve().parents[1]
SOURCE_ROOT = ROOT / "sources" / "PR-6835"
PIN = "3fea71b963e5106db085c9147ad73c1cdabee550"
FILES = {
    "qualification/hcsn_training/population_generator.py":
        "fc0322aa90a51c4c5a491d30dc8d1bd2dd7a0957",
    "qualification/hcsn_adaptive/batched_flow.py":
        "82b0c21bf34e3520a4db2ce043dc5d33adf1a85c",
}


def load_sources():
    records = []
    for name, expected in FILES.items():
        data = (SOURCE_ROOT / name).read_bytes()
        blob = hashlib.sha1(b"blob " + str(len(data)).encode() + b"\0" + data).hexdigest()
        if blob != expected:
            raise ValueError(f"pinned source mismatch: {name}")
        records.append({"path": name, "commit": PIN, "git_blob_sha": blob,
                        "sha256": hashlib.sha256(data).hexdigest()})
    sys.path.insert(0, str(SOURCE_ROOT))
    backend = importlib.import_module("qualification.hcsn_training.population_generator")
    flow = importlib.import_module("qualification.hcsn_adaptive.batched_flow")
    for module, name in ((backend, list(FILES)[0]), (flow, list(FILES)[1])):
        if Path(module.__file__).resolve() != (SOURCE_ROOT / name).resolve():
            raise ValueError("native import came from another source tree")
    return backend, flow, records


def check_generator(g):
    """g is the row generator: active states, lower-hit, upper-escape."""
    g = np.asarray(g, dtype=np.float64)
    if g.ndim == 2:
        g = g[None]
    if g.ndim != 3 or g.shape[-1] != g.shape[-2] or g.shape[-1] < 4:
        raise ValueError("square spatial generator required")
    if not np.isfinite(g).all():
        raise ValueError("nonfinite generator")
    diagonal = np.diagonal(g, axis1=-2, axis2=-1)
    off = g - diagonal[..., None] * np.eye(g.shape[-1])
    row_error = float(np.max(np.abs(g.sum(-1))))
    absorbing_error = float(np.max(np.abs(g[:, -2:, :])))
    if off.min() < -1e-12 or row_error > 1e-9 or absorbing_error > 1e-12:
        raise ValueError("invalid row generator or absorbing accounts")
    return g, {"max_row_sum_error": row_error,
               "minimum_offdiagonal": float(off.min()),
               "max_absorbing_row_error": absorbing_error}


def first_hit_transform(g, alpha, discounts):
    """Return alpha (lambda I-Q)^-1 r; no post-hit reset is included."""
    g, diagnostics = check_generator(g)
    n = g.shape[-1] - 2
    alpha = np.broadcast_to(np.asarray(alpha, dtype=float), (len(g), n))
    discounts = np.asarray(discounts, dtype=float)
    if (not np.isfinite(alpha).all() or alpha.min() < 0
            or np.any(alpha.sum(-1) > 1 + 1e-12)
            or discounts.ndim != 1 or not len(discounts)
            or not np.isfinite(discounts).all() or np.any(discounts <= 0)):
        raise ValueError("active subprobability and positive discounts required")
    out = np.empty((len(g), len(discounts)))
    max_residual = 0.0
    for j, row in enumerate(g):
        q, hit = row[:n, :n], row[:n, n]
        for k, lam in enumerate(discounts):
            a = lam * np.eye(n) - q
            h = solve(a, hit, check_finite=False)
            max_residual = max(max_residual, float(np.max(np.abs(a @ h - hit))))
            out[j, k] = alpha[j] @ h
    if (not np.isfinite(out).all() or out.min() < -1e-12
            or np.any(out > alpha.sum(-1)[:, None] + 1e-10)):
        raise ValueError("first-hit transform outside active-mass range")
    diagnostics["max_linear_residual"] = max_residual
    return out, diagnostics


def killed_exponential_check(g, alpha, discounts, tolerance=1e-11):
    """Independent route: add an Exp(lambda) killing clock and use expm.

    Hit absorption before the killing clock is q. At finite T the omitted
    contribution is at most active_mass*exp(-lambda*T), in exact arithmetic.
    """
    g, _ = check_generator(g)
    n = g.shape[-1] - 2
    alpha = np.broadcast_to(np.asarray(alpha, dtype=float), (len(g), n))
    direct, _ = first_hit_transform(g, alpha, discounts)
    results = []
    for j, row in enumerate(g):
        for k, lam in enumerate(discounts):
            killed = np.zeros((n + 3, n + 3))
            killed[:n, :n + 2] = row[:n]
            killed[:n, :n] -= lam * np.eye(n)
            killed[:n, -1] = lam
            horizon = -math.log(tolerance) / float(lam)
            probability = float(alpha[j] @ expm(killed * horizon)[:n, n])
            bound = float(alpha[j].sum() * math.exp(-lam * horizon))
            semigroup = expm(killed * .7)
            product = expm(killed * .23) @ expm(killed * .47)
            error = float(abs(probability - direct[j, k]))
            results.append({"row": j, "discount": float(lam), "horizon": horizon,
                            "resolvent_q": float(direct[j, k]),
                            "exponential_clock_hit_probability": probability,
                            "absolute_difference": error, "analytic_tail_bound": bound,
                            "semigroup_max_error": float(np.max(abs(semigroup - product))),
                            "passed_with_roundoff_allowance": error <= bound + 5e-10})
    return results


def frozen_physics(flow, native_drift, sigma, bins=24, extent=4.0, distance=.8):
    config = flow.FlowConfig(input_size=2, content_size=2, bins=bins,
                             extent=float(extent), sigma=float(sigma),
                             reset_margin=float(distance))
    model = flow.BatchedFlow(config)
    mu = torch.as_tensor(native_drift, dtype=torch.float64).reshape(-1)
    # Third return is spatial first-exit G. First return contains reset/phases.
    _, _, spatial = model._generator(mu)
    initial = model.initial_state(len(mu))
    alpha = initial.density[:, 0, :bins].detach().numpy()
    return model, spatial.detach().numpy(), alpha


def continuum_lower_value(x, native_drift, variance, discount, length=None):
    root = math.sqrt(native_drift**2 + 2 * discount * variance)
    rate = (root + native_drift) / variance
    value = np.exp(-rate * np.asarray(x))
    if length is not None:
        k = root / variance
        value *= (-np.expm1(-2 * k * (length - np.asarray(x)))
                  / -np.expm1(-2 * k * length))
    return value


def naive_halfline_inverse(q, distance, discounts):
    # This intentionally applies the WRONG continuous point-start model to G.
    rate = -np.log(q) / distance
    design = np.column_stack((np.ones(len(rate)), rate / 2))
    upper_mu, variance = np.linalg.lstsq(design, discounts / rate, rcond=None)[0]
    return {"inferred_native_drift": float(-upper_mu),
            "inferred_variance": float(variance),
            "positive_variance": bool(variance > 0)}


def convergence_experiments(flow):
    native_drift, variance, distance = .35, .45, .8
    discounts = np.array([.2, .8, 1.6])
    records = []
    configurations = ([("grid", n, 4.0) for n in (8, 16, 32, 64)]
                      + [("domain", n, n / 16) for n in (16, 24, 32, 48, 64)])
    for kind, bins, length in configurations:
        model, g, alpha = frozen_physics(
            flow, [native_drift], math.sqrt(variance), bins, length, distance)
        q, diagnostics = first_hit_transform(g, alpha, discounts)
        centers = model.centers.detach().numpy()
        bounded = np.array([alpha[0] @ continuum_lower_value(
            centers, native_drift, variance, lam, length) for lam in discounts])
        halfline = np.array([alpha[0] @ continuum_lower_value(
            centers, native_drift, variance, lam) for lam in discounts])
        point = np.array([continuum_lower_value(
            distance, native_drift, variance, lam).item() for lam in discounts])
        records.append({"sweep": kind, "bins": bins, "extent": length,
                        "grid_spacing": length / bins, "q_native": q[0].tolist(),
                        "q_continuum_finite_same_mixture": bounded.tolist(),
                        "q_continuum_halfline_same_mixture": halfline.tolist(),
                        "q_continuum_halfline_point_start": point.tolist(),
                        "max_grid_error": float(np.max(abs(q[0] - bounded))),
                        "max_finite_domain_effect": float(np.max(abs(bounded - halfline))),
                        "max_reset_mixture_effect": float(np.max(abs(halfline - point))),
                        "naive_point_halfline_inverse": naive_halfline_inverse(
                            q[0], distance, discounts), "diagnostics": diagnostics})
    return {"native_drift": native_drift, "variance": variance,
            "point_distance": distance, "discounts": discounts.tolist(), "cases": records,
            "scope": "All grids obey FlowConfig bins<=64; domain sweep holds h=1/16."}


def actual_native_case(flow, theta, inputs, bins=24):
    """Use actual BatchedFlow.step to obtain drift, then its spatial generator."""
    config = flow.FlowConfig(input_size=2, content_size=2, bins=bins,
                             extent=4.0, sigma=float(math.exp(theta[3])),
                             reset_margin=.8)
    model = flow.BatchedFlow(config)
    with torch.no_grad():
        model.drive.bias.copy_(torch.tensor([theta[0]], dtype=torch.float64))
        model.drive.weight.copy_(torch.as_tensor(theta[1:3][None], dtype=torch.float64))
        model.writer.bias.zero_()
        model.writer.weight.zero_()
        x = torch.as_tensor(inputs, dtype=torch.float64)
        state = model.initial_state(len(x))
        _, _, diagnostics = model.step(x, state)
        _, _, spatial = model._generator(diagnostics["drift"])
    alpha = state.density[:, 0, :bins].numpy()
    return model, spatial.numpy(), alpha, diagnostics["drift"].numpy()


def native_fit_experiment(backend, flow):
    truth = np.array([-.2, .45, -.3, math.log(.65)])
    inputs = np.array([(x, y) for x in (-1., 0., 1.) for y in (-1., 0., 1.)])
    discounts = np.array([.2, .8, 1.6])
    model, g, alpha, native_drift = actual_native_case(flow, truth, inputs)
    target, data_checks = first_hit_transform(g, alpha, discounts)
    with torch.no_grad():
        features, _, _ = model.step(torch.as_tensor(inputs, dtype=torch.float64),
                                    model.initial_state(len(inputs)))
    risk = features[:, model.feature_names.index("risk")].numpy()
    finite_risk = np.array([a @ expm(row * model.config.dt)[:len(a), len(a)]
                            for row, a in zip(g, alpha)])
    observation_distinction = {
        "duration": model.config.dt, "actual_step_risk": risk.tolist(),
        "same_duration_undiscounted_first_hit_scipy": finite_risk.tolist(),
        "finite_risk_max_difference": float(np.max(abs(risk - finite_risk))),
        "max_difference_from_discounted_q_by_lambda":
            np.max(abs(target - risk[:, None]), axis=0).tolist(),
        "actual_step_call": features[:, model.feature_names.index("call")].numpy().tolist(),
        "scope": "No boundary jump or initial refractory mass; risk is finite-time and undiscounted."}
    edges = model.edges
    forward_calls = 0

    def predicted(theta, xx):
        nonlocal forward_calls
        forward_calls += 1
        # The known native parameterization; not the linear-drift inverse.
        drift = model.config.base_drift + model.config.drift_scale * np.tanh(
            theta[0] + xx @ theta[1:3])
        faces = torch.as_tensor(drift[:, None], dtype=torch.float64).expand(
            len(xx), len(edges))
        spatial = backend.finite_volume_generator(edges, faces, float(math.exp(theta[3])))
        a = np.broadcast_to(alpha[0], (len(xx), len(alpha[0])))
        return first_hit_transform(spatial.numpy(), a, discounts)[0]

    native_formula_error = float(np.max(abs(
        model.config.base_drift + model.config.drift_scale
        * np.tanh(truth[0] + inputs @ truth[1:3]) - native_drift)))
    starts = [[0., .1, -.1, math.log(.5)],
              [-.5, .6, -.5, math.log(.9)],
              [.3, -.2, .2, math.log(.8)]]
    fits = []
    started = time.perf_counter()
    for initial in starts:
        before = forward_calls
        fit = least_squares(lambda z: (predicted(z, inputs) - target).ravel(),
                            initial, bounds=([-2., -2., -2., math.log(.2)],
                                             [2., 2., 2., math.log(1.5)]),
                            max_nfev=150, ftol=1e-12, xtol=1e-12, gtol=1e-12)
        singular = np.linalg.svd(fit.jac, compute_uv=False)
        fits.append({"initial": initial, "theta": fit.x.tolist(),
                     "success": bool(fit.success), "status": int(fit.status),
                     "total_forward_calls_including_finite_differences": forward_calls - before,
                     "nfev": int(fit.nfev), "cost": float(fit.cost),
                     "max_parameter_error": float(np.max(abs(fit.x - truth))),
                     "jacobian_rank": int(np.linalg.matrix_rank(fit.jac)),
                     "jacobian_singular_values": singular.tolist(),
                     "jacobian_condition": float(singular[0] / singular[-1])})
    chosen = np.array(min(fits, key=lambda z: z["cost"])["theta"])
    held_inputs = np.random.default_rng(731).uniform(-1, 1, (12, 2))
    _, true_g, held_alpha, true_drift = actual_native_case(flow, truth, held_inputs)
    _, fitted_g, fitted_alpha, fitted_drift = actual_native_case(flow, chosen, held_inputs)
    held_true, _ = first_hit_transform(true_g, held_alpha, discounts)
    held_pred, _ = first_hit_transform(fitted_g, fitted_alpha, discounts)
    independent = killed_exponential_check(fitted_g[:2], fitted_alpha[:2], discounts)
    return {"parameter_order": ["drive.bias", "drive.weight[0,0]",
                                "drive.weight[0,1]", "log(FlowConfig.sigma)"],
            "truth": truth.tolist(), "truth_sigma": .65, "truth_variance": .65**2,
            "fitted_sigma": float(math.exp(chosen[3])),
            "fitted_variance": float(math.exp(2 * chosen[3])),
            "config": asdict(model.config), "inputs": inputs.tolist(),
            "discounts": discounts.tolist(), "q_observations": target.tolist(),
            "initial_active_distribution": alpha[0].tolist(),
            "generation_route": "actual BatchedFlow.step diagnostics -> _generator third return",
            "actual_step_vs_known_drift_formula_max_error": native_formula_error,
            "data_generator_checks": data_checks, "fits": fits,
            "step_risk_is_not_discounted_q": observation_distinction,
            "all_starts_recovered_within_1e_6": all(z["max_parameter_error"] < 1e-6 for z in fits),
            "heldout_max_q_error": float(np.max(abs(held_pred - held_true))),
            "heldout_max_effective_drift_error": float(np.max(abs(fitted_drift - true_drift))),
            "heldout_exponential_clock_checks": independent,
            "fit_and_validation_seconds": time.perf_counter() - started,
            "total_fit_forward_calls": forward_calls,
            "scope": "Four native-family coordinates; exact synthetic q; local fits, not global uniqueness.",
            "unidentified_parameters": ["writer.weight", "writer.bias", "readout", "all LLM parameters"],
            "sigma_is_configuration_not_nn_parameter": True}


def direct_full_response_experiment(backend, flow):
    """Conditional linear inverse with stronger all-start-state observations.

    Full h_lambda is new information, not the scalar alpha*h used by NLS.
    Each drift-sign branch solves for abs(mu), variance; all valid branches
    are retained and physically identical zero-drift solutions are deduplicated.
    """
    truth = np.array([-.2, .45, -.3, math.log(.65)])
    inputs = np.array([(x, y) for x in (-1., 0., 1.) for y in (-1., 0., 1.)])
    discounts = np.array([.2, .8, 1.6])
    model, generators, alpha, true_drift = actual_native_case(flow, truth, inputs)
    n, edges = model.config.bins, model.edges
    base = backend.finite_volume_generator(edges, torch.zeros_like(edges), 1.).numpy()
    drift_parts = {sign: backend.finite_volume_generator(
        edges, torch.full_like(edges, sign), 1.).numpy() - base for sign in (-1., 1.)}
    counts = {"observation_resolvent_solves": 0, "branch_linear_solves": 0,
              "native_candidate_forward_solves": 0, "native_drive_linear_solves": 0,
              "heldout_observer_linear_solves": 0}

    def responses(g):
        return np.array([solve(lam * np.eye(n) - g[:n, :n], g[:n, n])
                         for lam in discounts])

    def recover(g):
        observed = responses(g)
        counts["observation_resolvent_solves"] += len(discounts)
        extended = [np.r_[h, 1., 0.] for h in observed]
        right = (discounts[:, None] * observed).ravel()
        branches, solutions = [], []
        for sign, advective in drift_parts.items():
            design = np.vstack([np.column_stack(((advective @ z)[:n],
                                                  (base @ z)[:n])) for z in extended])
            raw_speed, variance = np.linalg.lstsq(design, right, rcond=None)[0]
            counts["branch_linear_solves"] += 1
            speed = 0. if abs(raw_speed) < 1e-10 else float(raw_speed)
            rank = int(np.linalg.matrix_rank(design))
            residual = float(np.max(abs(design @ [raw_speed, variance] - right)))
            physical = bool(speed >= 0 and variance > 0 and rank == 2)
            forward_error = None
            if physical:
                candidate = backend.finite_volume_generator(
                    edges, torch.full_like(edges, sign * speed), math.sqrt(variance)).numpy()
                forward_error = float(np.max(abs(responses(candidate) - observed)))
                counts["native_candidate_forward_solves"] += len(discounts)
            accepted = bool(physical and residual <= 1e-10 and forward_error <= 1e-10)
            pair = [float(sign * speed), float(variance)]
            if accepted and not any(np.max(abs(np.array(pair) - old)) <= 1e-9 for old in solutions):
                solutions.append(pair)
            branches.append({"sign": sign, "raw_abs_drift": float(raw_speed),
                "variance": float(variance), "rank": rank,
                "condition": float(np.linalg.cond(design)), "linear_residual": residual,
                "forward_response_error": forward_error, "accepted": accepted})
        return {"branches": branches, "distinct_physical_solutions": solutions,
                "full_response_observations": observed.tolist()}

    cases = [recover(g) for g in generators]
    zero = backend.finite_volume_generator(edges, torch.zeros_like(edges), .65).numpy()
    zero_case = recover(zero)
    identified = all(len(row["distinct_physical_solutions"]) == 1 for row in cases)
    mapping = {"performed": False, "reason": "ambiguous_or_unidentified_physical_parameters"}
    if identified:
        values = np.array([row["distinct_physical_solutions"][0] for row in cases])
        scale = model.config.drift_scale
        spread = float(np.ptp(values[:, 1]))
        ratio = None if scale <= 0 else (values[:, 0] - model.config.base_drift) / scale
        if scale <= 0 or np.any(abs(ratio) >= 1):
            mapping = {"performed": False, "reason": "native_tanh_inverse_outside_domain"}
        elif spread > 1e-9:
            mapping = {"performed": False, "reason": "no_common_native_variance",
                       "common_variance_spread": spread}
        else:
            design = np.column_stack((np.ones(len(inputs)), inputs))
            response = np.arctanh(ratio)  # No clipping of an unsupported native mapping.
            weights = np.linalg.lstsq(design, response, rcond=None)[0]
            counts["native_drive_linear_solves"] += 1
            rank = int(np.linalg.matrix_rank(design))
            affine_error = float(np.max(abs(design @ weights - response)))
            if rank != 3 or affine_error > 1e-9:
                mapping = {"performed": False, "reason": "no_identified_affine_native_drive",
                           "drive_design_rank": rank, "drive_affine_residual": affine_error}
            else:
                sigma = math.sqrt(float(values[:, 1].mean()))
                recovered = np.r_[weights, math.log(sigma)]
                held = np.random.default_rng(981).uniform(-1, 1, (12, 2))
                _, gt, at, _ = actual_native_case(flow, truth, held)
                _, gc, ac, _ = actual_native_case(flow, recovered, held)
                qt, _ = first_hit_transform(gt, at, discounts)
                qc, _ = first_hit_transform(gc, ac, discounts)
                counts["heldout_observer_linear_solves"] += 2 * len(held) * len(discounts)
                mapping = {"performed": True, "theta": recovered.tolist(), "sigma": sigma,
                    "max_native_parameter_error": float(np.max(abs(recovered - truth))),
                    "max_effective_drift_error": float(np.max(abs(values[:, 0] - true_drift))),
                    "common_variance_spread": spread, "drive_design_rank": rank,
                    "drive_affine_residual": affine_error,
                    "heldout_actual_native_q_error": float(np.max(abs(qc - qt)))}
    return {"observation_contract": "all active starting states h_lambda, not one alpha*h",
        "contexts": len(inputs), "active_starts_per_context": n,
        "discounts": discounts.tolist(), "scalar_observation_count": len(inputs) * n * len(discounts),
        "comparison_scalar_q_observation_count": len(inputs) * len(discounts),
        "generator_decomposition": "G=abs(mu)*A_sign+variance*D from actual backend basis",
        "inverse_parameter_optimization_iterations": 0, "work": counts,
        "cases": cases, "zero_drift_branch_check": zero_case, "native_mapping": mapping,
        "common_variance_and_affine_mapping_tolerance": 1e-9,
        "zero_drift_tolerance": 1e-10, "physical_solution_dedup_tolerance": 1e-9,
        "scope": "Conditional direct subset with exact richer measurements; no same-information advantage claim."}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", default=str(Path(__file__).with_name(
        "native_finite_first_hit_results.json")))
    args = parser.parse_args()
    torch.set_num_threads(1)
    torch.manual_seed(731)
    backend, flow, sources = load_sources()
    started = time.perf_counter()
    _, g, alpha = frozen_physics(flow, [-.35, 0., .35], math.sqrt(.45))
    q, invariants = first_hit_transform(g, alpha, [.2, .8, 1.6])
    independent = killed_exponential_check(g, alpha, [.2, .8, 1.6])
    convergence = convergence_experiments(flow)
    fit = native_fit_experiment(backend, flow)
    direct = direct_full_response_experiment(backend, flow)
    result = {"schema": "hepta-native-finite-first-hit-qualification-v1",
              "source_commit": PIN, "source_pr": 6835, "source_pr_merged": False,
              "source_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
              "sources": sources, "software": {"python": platform.python_version(),
                  "numpy": np.__version__, "scipy": scipy.__version__,
                  "torch": str(torch.__version__), "device": "cpu", "torch_threads": 1},
              "observer": {"formula": "alpha solve(lambda I-Q, lower_hit_rate)",
                  "orientation": "row generator, lower hit, upper absorbing escape",
                  "initial_active_mass": alpha.sum(-1).tolist(),
                  "probing_discounts": [.2, .8, 1.6], "q": q.tolist(),
                  "generator_checks": invariants,
                  "independent_exponential_clock_checks": independent,
                  "all_checks_passed": all(z["passed_with_roundoff_allowance"] for z in independent)},
              "convergence": convergence, "native_parameter_fit": fit,
              "direct_full_response_inverse": direct,
              "elapsed_seconds": time.perf_counter() - started,
              "production_adoption": False, "runtime_loader_called": False,
              "limitations": ["new frozen-context observer, not native step risk or call",
                  "native source is a pinned unmerged research PR, not the current shadow loader source",
                  "synthetic exact transforms; no empirical confidence or task-quality claim",
                  "native fit uses iterative finite-difference NLS; it is not one-shot recovery",
                  "finite-grid, finite-domain, initial-mixture and refractory semantics remain explicit",
                  "no writer/readout/LLM identification; no authority or wire changes"]}
    Path(args.output).write_text(json.dumps(result, indent=2, allow_nan=False) + "\n")
    print(json.dumps({"output": args.output, "elapsed_seconds": result["elapsed_seconds"],
          "observer_checks_passed": result["observer"]["all_checks_passed"],
          "max_clock_difference": max(z["absolute_difference"] for z in independent),
          "native_all_starts_recovered": fit["all_starts_recovered_within_1e_6"],
          "native_heldout_q_error": fit["heldout_max_q_error"],
          "direct_full_response_mapping": direct["native_mapping"],
          "fit_forward_calls": fit["total_fit_forward_calls"]}, indent=2))


if __name__ == "__main__":
    main()
