"""Matched conditional readout least squares; no model/checkpoint access.

Torch is imported only when an L-BFGS arm is explicitly executed.  Real arrays
are not embedded here.  Rank truncation and floating residuals are reported,
not reinterpreted as exact constraints on the original input matrices.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass
import hashlib
import math
import os
from pathlib import Path
import resource
import sys
import time
from typing import Any, Callable

import numpy as np


ARMS = ("svd", "lbfgs_native", "lbfgs_shared_svd")


@dataclass(frozen=True)
class Settings:
    rank_rtol: float = 1e-12
    boundary_max_abs: float = 1e-6
    boundary_relative_frobenius: float = 1e-8
    protection_max_abs: float = 1e-8
    update_relative_difference: float = 1e-6
    energy_relative_difference: float = 1e-6
    objective_gap_relative_to_initial: float = 1e-12
    lbfgs_lr: float = 1.0
    lbfgs_max_iter: int = 1000
    lbfgs_max_eval: int = 5000
    lbfgs_history_size: int = 100
    lbfgs_tolerance_grad: float = 1e-12
    lbfgs_tolerance_change: float = 0.0
    lbfgs_line_search: str = "strong_wolfe"


REGISTERED_SETTINGS = Settings()


def finite_array(name: str, value: Any, *, ndim: int = 2) -> np.ndarray:
    if np.iscomplexobj(value):
        raise ValueError(f"{name}: complex input is not supported")
    a = np.array(value, dtype=np.float64, order="C", copy=True)
    if a.ndim != ndim or not np.isfinite(a).all():
        raise ValueError(f"{name}: expected a finite {ndim}-dimensional array")
    return a


def array_sha256(a: np.ndarray) -> str:
    a = np.ascontiguousarray(a)
    h = hashlib.sha256()
    h.update(str(a.dtype).encode("ascii"))
    h.update(repr(tuple(a.shape)).encode("ascii"))
    h.update(a.tobytes(order="C"))
    return h.hexdigest()


def max_abs(a: np.ndarray) -> float:
    return float(np.max(np.abs(a))) if a.size else 0.0


def norm_f(a: np.ndarray) -> float:
    # Scaled norm avoids needless overflow from squaring representable arrays.
    scale = max_abs(a)
    if scale == 0.0:
        return 0.0
    value = scale * float(np.sqrt(np.sum((a / scale) ** 2)))
    if not math.isfinite(value):
        raise FloatingPointError("Frobenius norm is not representable in float64")
    return value


def half_square_norm(a: np.ndarray) -> float:
    value = 0.5 * norm_f(a) ** 2
    if not math.isfinite(value):
        raise FloatingPointError("squared norm is not representable in float64")
    return value


def measure(function: Callable[[], Any]) -> tuple[Any, dict[str, float]]:
    wall = time.perf_counter()
    cpu = time.process_time()
    value = function()
    return value, {"wall_seconds": time.perf_counter() - wall,
                   "cpu_seconds": time.process_time() - cpu}


def add_costs(*costs: dict[str, float]) -> dict[str, float]:
    return {key: sum(float(cost[key]) for cost in costs)
            for key in ("wall_seconds", "cpu_seconds")}


def prepare_problem(H: Any, P: Any, R: Any,
                    settings: Settings = REGISTERED_SETTINGS) -> dict[str, Any]:
    """Shared P-nullspace construction; no target SVD in this phase."""
    H, P, R = (finite_array(name, value) for name, value in
               (("H", H), ("P", P), ("R", R)))
    if H.shape[0] == 0 or H.shape[1] == 0 or R.shape[1] == 0:
        raise ValueError("empty target, feature, or writable-output dimension")
    if P.shape[1] != H.shape[1] or R.shape[0] != H.shape[0]:
        raise ValueError("incompatible H/P/R shapes")
    if not 0.0 < settings.rank_rtol < 1.0:
        raise ValueError("rank_rtol must lie strictly between zero and one")
    if P.shape[0]:
        _, singular, vh = np.linalg.svd(P, full_matrices=True)
        cutoff = settings.rank_rtol * float(singular[0]) if singular.size else 0.0
        rank = int(np.count_nonzero(singular > cutoff))
        N = np.ascontiguousarray(vh[rank:].T)
    else:
        singular, cutoff, rank = np.empty(0), 0.0, 0
        N = np.eye(H.shape[1], dtype=np.float64)
    with np.errstate(over="raise", invalid="raise"):
        A = H @ N
        null_residual = P @ N
    for name, a in (("N", N), ("A", A), ("P N", null_residual)):
        if not np.isfinite(a).all():
            raise FloatingPointError(f"non-finite {name}")
    return {"H": H, "P": P, "R": R, "N": N, "A": A,
            "protection_singular_values": singular,
            "protection_rank": rank, "protection_cutoff": cutoff,
            "protection_full_row_rank": bool(rank == P.shape[0]),
            "nullspace_dimension": N.shape[1],
            "nullspace_original_P_max_abs": max_abs(null_residual),
            "nullspace_orthogonality_max_abs": max_abs(N.T @ N - np.eye(N.shape[1])),
            "input_sha256": {key: array_sha256(a) for key, a in
                             (("H", H), ("P", P), ("R", R))},
            "prepared_sha256": {"N": array_sha256(N), "A": array_sha256(A)}}


def target_cache(problem: dict[str, Any],
                 settings: Settings = REGISTERED_SETTINGS) -> dict[str, Any]:
    A = problem["A"]
    if A.shape[1] == 0:
        left = np.empty((A.shape[0], 0))
        singular = np.empty(0)
        vh = np.empty((0, 0))
    else:
        left, singular, vh = np.linalg.svd(A, full_matrices=False)
    cutoff = settings.rank_rtol * float(singular[0]) if singular.size else 0.0
    keep = singular > cutoff
    rank = int(np.count_nonzero(keep))
    V = np.ascontiguousarray(vh[keep].T)
    with np.errstate(over="raise", divide="raise", invalid="raise"):
        B = V / singular[keep] if rank else np.empty((A.shape[1], 0))
    if not np.isfinite(B).all():
        raise FloatingPointError("target preconditioner is not finite")
    with np.errstate(over="raise", invalid="raise"):
        AB = A @ B
        gram_error = AB.T @ AB - np.eye(rank)
    if not np.isfinite(gram_error).all():
        raise FloatingPointError("non-finite preconditioned Gram diagnostic")
    return {"left": np.ascontiguousarray(left[:, keep]), "singular_values": singular,
            "V": V, "B": np.ascontiguousarray(B), "rank": rank,
            "cutoff": cutoff, "full_row_rank": bool(rank == A.shape[0]),
            "no_target_truncation": bool(rank == min(A.shape)),
            "preconditioned_gram_error_max_abs": max_abs(gram_error),
            "cache_sha256": {"left": array_sha256(left[:, keep]),
                              "B": array_sha256(B),
                              "singular_values": array_sha256(singular)}}


def solve_svd(problem: dict[str, Any], cache: dict[str, Any]) -> tuple[np.ndarray, dict[str, Any]]:
    X = np.zeros((problem["A"].shape[1], problem["R"].shape[1]), dtype=np.float64)
    X[...] = cache["B"] @ (cache["left"].T @ problem["R"])
    U = problem["N"] @ X
    if not np.isfinite(U).all():
        raise FloatingPointError("SVD returned a non-finite increment")
    return U, {"method": "svd", "initial_increment_is_zero": True,
               "candidate_available": True, "failure": None,
               "closure_calls": 0, "closure_invocations": 0, "closure_budget_refusals": 0,
               "backward_calls": 0,
               "backward_calls_completed": 0, "optimizer_iterations": 0,
               "numpy_parameter_gradient_diagnostics": 0,
               "torch_optimizer_func_evals": 0, "trace": [],
               "algorithm": "truncated_SVD_minimum_norm_in_declared_nullspace"}


class ClosureBudgetExceeded(RuntimeError):
    pass


def _torch_storage_bytes(value: Any) -> int:
    """Unique live storage bytes, not allocator/process peak memory."""
    seen: set[tuple[int, int]] = set()
    total = 0

    def visit(x: Any) -> None:
        nonlocal total
        if hasattr(x, "untyped_storage") and hasattr(x, "numel"):
            storage = x.untyped_storage()
            key = (int(storage.data_ptr()), int(storage.nbytes()))
            if key not in seen:
                seen.add(key)
                total += key[1]
        elif isinstance(x, dict):
            for item in x.values():
                visit(item)
        elif isinstance(x, (tuple, list)):
            for item in x:
                visit(item)
    visit(value)
    return total


def initialize_torch() -> tuple[Any, dict[str, Any]]:
    """Fixed synthetic warmup captures lazy optimizer/autograd initialization.

    This function never receives real H/P/R. Its two scalar closures/backward
    calls are separately counted, and its full time remains in worker cost.
    """
    import torch
    torch.set_num_threads(1)
    # Fresh registered worker sets this once. Repeated synthetic calls may not.
    try:
        torch.set_num_interop_threads(1)
    except RuntimeError:
        if torch.get_num_interop_threads() != 1:
            raise
    torch.use_deterministic_algorithms(True)
    import torch.optim.lbfgs as implementation
    source = Path(implementation.__file__).resolve()
    scalar = torch.zeros(1, dtype=torch.float64, requires_grad=True)
    warmup_optimizer = torch.optim.LBFGS(
        [scalar], lr=1.0, max_iter=1, max_eval=2, history_size=1,
        tolerance_grad=1e-12, tolerance_change=0.0, line_search_fn="strong_wolfe")
    warmup_counts = {"closure": 0, "backward": 0}

    def warmup_closure() -> Any:
        if warmup_counts["closure"] >= 2:
            raise RuntimeError("fixed backend warmup exceeded its two-closure contract")
        warmup_counts["closure"] += 1
        warmup_optimizer.zero_grad(set_to_none=True)
        loss = 0.5 * ((scalar - 1.0) ** 2).sum()
        warmup_counts["backward"] += 1
        loss.backward()
        return loss

    warmup_optimizer.step(warmup_closure)
    if float(scalar.detach()[0]) != 1.0 or warmup_counts != {"closure": 2, "backward": 2}:
        raise RuntimeError("fixed backend scalar warmup did not meet its exact expected behavior")
    return torch, {"torch_version": torch.__version__,
                   "lbfgs_source_sha256": hashlib.sha256(source.read_bytes()).hexdigest(),
                   "torch_threads": torch.get_num_threads(),
                   "torch_interop_threads": torch.get_num_interop_threads(),
                   "device": "cpu", "dtype": "torch.float64",
                   "backend_warmup_closure_calls": warmup_counts["closure"],
                   "backend_warmup_backward_calls": warmup_counts["backward"],
                   "backend_warmup_objective": "fixed scalar 0.5*(x-1)^2 from x=0; independent of H/P/R",
                   "backend_warmup_has_no_actual_case_inputs": True}


def initialize_backend(arm: str) -> tuple[Any, dict[str, Any]]:
    # The same fixed LAPACK initialization is paid and reported for every arm.
    np.linalg.svd(np.eye(2, dtype=np.float64), full_matrices=False)
    info = {"numpy_svd_warmup_calls": 1,
            "numpy_svd_warmup_input": "fixed 2x2 identity, independent of H/P/R",
            "backend_warmup_closure_calls": 0, "backend_warmup_backward_calls": 0}
    backend = None
    if arm != "svd":
        backend, torch_info = initialize_torch()
        info.update(torch_info)
    return backend, info


def solve_lbfgs(problem: dict[str, Any], cache: dict[str, Any] | None,
                *, arm: str, torch: Any,
                settings: Settings = REGISTERED_SETTINGS) -> tuple[np.ndarray | None, dict[str, Any]]:
    if arm not in ARMS[1:]:
        raise ValueError("unknown L-BFGS arm")
    A = torch.tensor(problem["A"], dtype=torch.float64, device="cpu")
    R = torch.tensor(problem["R"], dtype=torch.float64, device="cpu")
    B = (torch.tensor(cache["B"], dtype=torch.float64, device="cpu")
         if arm == "lbfgs_shared_svd" and cache is not None else None)
    if arm == "lbfgs_shared_svd" and B is None:
        raise ValueError("shared-SVD arm requires the declared target cache")
    parameter_rows = A.shape[1] if B is None else B.shape[1]
    parameter = torch.zeros((parameter_rows, R.shape[1]), dtype=torch.float64,
                            device="cpu", requires_grad=True)
    report: dict[str, Any] = {
        "method": arm, "initial_increment_is_zero": True,
        "candidate_available": False, "failure": None,
        "closure_calls": 0, "closure_invocations": 0, "closure_budget_refusals": 0,
        "backward_calls": 0, "backward_calls_completed": 0,
        "numpy_parameter_gradient_diagnostics": 0,
        "trace": [], "optimizer_iterations": 0, "torch_optimizer_func_evals": 0,
        "parameter_shape": list(parameter.shape),
        "objective": "0.5 * sum((A @ X - R)**2), X=parameter or B@parameter",
        "line_search_implementation_note":
            "Torch 2.10 strong_wolfe has internal interval tolerance 1e-9 and y.s history threshold 1e-10",
    }
    if parameter.numel() == 0:
        report.update(candidate_available=True, termination="zero_dimensional_subproblem",
                      live_torch_storage_bytes=_torch_storage_bytes((A, R, B, parameter)),
                      optimizer_state_storage_bytes=0)
        return np.zeros((problem["H"].shape[1], problem["R"].shape[1])), report
    optimizer = torch.optim.LBFGS(
        [parameter], lr=settings.lbfgs_lr, max_iter=settings.lbfgs_max_iter,
        max_eval=settings.lbfgs_max_eval, history_size=settings.lbfgs_history_size,
        tolerance_grad=settings.lbfgs_tolerance_grad,
        tolerance_change=settings.lbfgs_tolerance_change,
        line_search_fn=settings.lbfgs_line_search,
    )
    wall_start, cpu_start = time.perf_counter(), time.process_time()

    def closure() -> Any:
        report["closure_invocations"] += 1
        if report["closure_calls"] >= settings.lbfgs_max_eval:
            report["closure_budget_refusals"] += 1
            raise ClosureBudgetExceeded("hard closure budget reached before another objective/gradient")
        report["closure_calls"] += 1
        optimizer.zero_grad(set_to_none=True)
        X = parameter if B is None else B @ parameter
        residual = A @ X - R
        loss = 0.5 * torch.sum(residual * residual)
        if not bool(torch.isfinite(loss)):
            raise FloatingPointError("non-finite closure loss")
        report["backward_calls"] += 1
        loss.backward()
        report["backward_calls_completed"] += 1
        if parameter.grad is None or not bool(torch.isfinite(parameter.grad).all()):
            raise FloatingPointError("missing/non-finite autograd gradient")
        report["trace"].append({
            "closure": report["closure_calls"], "loss": float(loss.detach()),
            "gradient_max_abs": float(parameter.grad.detach().abs().max()),
            "wall_seconds": time.perf_counter() - wall_start,
            "cpu_seconds": time.process_time() - cpu_start,
        })
        return loss

    U = None
    try:
        optimizer.step(closure)
        with torch.no_grad():
            X = parameter if B is None else B @ parameter
            U = problem["N"] @ X.detach().cpu().numpy()
        if not np.isfinite(U).all():
            raise FloatingPointError("non-finite L-BFGS candidate")
        report["candidate_available"] = True
    except Exception as exc:
        # Torch's trial-evaluation helper does not restore on closure exception.
        # Discard the whole arm; no trial point or retrospectively best point is used.
        with torch.no_grad():
            parameter.zero_()
        U = None
        report["failure"] = f"{type(exc).__name__}: {exc}"
        report["candidate_discarded_and_parameter_reset_to_zero"] = True
    state = optimizer.state.get(parameter, {})
    report["optimizer_iterations"] = int(state.get("n_iter", 0))
    report["torch_optimizer_func_evals"] = int(state.get("func_evals", 0))
    report["optimizer_state_storage_bytes"] = _torch_storage_bytes(state)
    report["live_torch_storage_bytes"] = _torch_storage_bytes((A, R, B, parameter, parameter.grad, state))
    if U is None:
        report["termination"] = "failure_no_candidate"
    else:
        X_np = parameter.detach().cpu().numpy()
        X_np = X_np if B is None else cache["B"] @ X_np
        grad_x = problem["A"].T @ (problem["A"] @ X_np - problem["R"])
        grad_parameter = grad_x if B is None else cache["B"].T @ grad_x
        report["numpy_parameter_gradient_diagnostics"] = 1
        grad_max = max_abs(grad_parameter)
        report["final_parameter_gradient_max_abs_numpy"] = grad_max
        report["gradient_tolerance_reached_numpy"] = bool(grad_max <= settings.lbfgs_tolerance_grad)
        if grad_max <= settings.lbfgs_tolerance_grad:
            report["termination"] = "gradient_tolerance_reached"
        elif report["optimizer_iterations"] >= settings.lbfgs_max_iter:
            report["termination"] = "iteration_limit_without_gradient_tolerance"
        elif report["torch_optimizer_func_evals"] >= settings.lbfgs_max_eval:
            report["termination"] = "evaluation_limit_without_gradient_tolerance"
        else:
            report["termination"] = "optimizer_returned_without_gradient_tolerance"
    return U, report


def candidate_metrics(problem: dict[str, Any], U: np.ndarray) -> dict[str, Any]:
    U = finite_array("U", U)
    if U.shape != (problem["H"].shape[1], problem["R"].shape[1]):
        raise ValueError("candidate shape mismatch")
    with np.errstate(over="raise", invalid="raise"):
        boundary = problem["H"] @ U - problem["R"]
        protection = problem["P"] @ U
        gradient = problem["A"].T @ boundary
    if not all(np.isfinite(a).all() for a in (boundary, protection, gradient)):
        raise FloatingPointError("non-finite common validation diagnostic")
    return {"objective": half_square_norm(boundary),
            "boundary_max_abs": max_abs(boundary),
            "boundary_relative_frobenius": norm_f(boundary) / max(1.0, norm_f(problem["R"])),
            "protection_max_abs": max_abs(protection),
            "energy": half_square_norm(U),
            "increment_frobenius": norm_f(U),
            "projected_gradient_max_abs": max_abs(gradient),
            "increment_sha256": array_sha256(U)}


def same_quality(problem: dict[str, Any], cache: dict[str, Any],
                 candidate: np.ndarray | None, reference: np.ndarray,
                 *, algorithm_failure: str | None = None,
                 settings: Settings = REGISTERED_SETTINGS) -> dict[str, Any]:
    reference_metrics = candidate_metrics(problem, reference)
    gate: dict[str, Any] = {
        "reference_metrics": reference_metrics,
        "numerical_rank_eligible": bool(problem["protection_full_row_rank"]
                                        and cache["full_row_rank"]),
        "candidate_available": candidate is not None,
        "algorithm_completed_without_failure": algorithm_failure is None,
        "same_boundary_and_minimum_norm_quality": False,
    }
    if candidate is None:
        return gate
    metrics = candidate_metrics(problem, candidate)
    difference = norm_f(candidate - reference) / max(1.0, norm_f(reference))
    energy_difference = abs(metrics["energy"] - reference_metrics["energy"]) / max(1.0, reference_metrics["energy"])
    objective_gap = metrics["objective"] - reference_metrics["objective"]
    criteria = {
        "boundary_max_abs_pass": metrics["boundary_max_abs"] <= settings.boundary_max_abs,
        "boundary_relative_frobenius_pass": metrics["boundary_relative_frobenius"] <= settings.boundary_relative_frobenius,
        "original_protection_pass": metrics["protection_max_abs"] <= settings.protection_max_abs,
        "reference_boundary_max_abs_pass": reference_metrics["boundary_max_abs"] <= settings.boundary_max_abs,
        "reference_boundary_relative_frobenius_pass": reference_metrics["boundary_relative_frobenius"] <= settings.boundary_relative_frobenius,
        "reference_original_protection_pass": reference_metrics["protection_max_abs"] <= settings.protection_max_abs,
        "update_relative_difference_pass": difference <= settings.update_relative_difference,
        "energy_relative_difference_pass": energy_difference <= settings.energy_relative_difference,
        "objective_gap_pass": objective_gap <= settings.objective_gap_relative_to_initial * max(1.0, half_square_norm(problem["R"])),
    }
    gate.update(metrics=metrics, update_relative_difference=difference,
                energy_relative_difference=energy_difference,
                objective_gap=objective_gap, criteria=criteria)
    gate["same_boundary_and_minimum_norm_quality"] = bool(
        gate["numerical_rank_eligible"] and algorithm_failure is None and all(criteria.values()))
    return gate


def process_memory() -> dict[str, Any]:
    peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    unit = 1 if sys.platform == "darwin" else 1024
    current = None
    status = Path("/proc/self/status")
    if status.exists():
        for line in status.read_text().splitlines():
            if line.startswith("VmRSS:"):
                current = int(line.split()[1]) * 1024
                break
    return {"peak_process_rss_bytes": int(peak) * unit,
            "current_process_rss_bytes": current,
            "scope": "process_lifetime_high_watermark_including_imports; fresh process required for per-arm attribution"}


def solve_arm(H: Any, P: Any, R: Any, arm: str,
              settings: Settings = REGISTERED_SETTINGS) -> tuple[np.ndarray | None, dict[str, Any]]:
    """One arm. Use a fresh process per registered case/arm/repetition."""
    if arm not in ARMS:
        raise ValueError("unknown arm")
    zero_cost = {"wall_seconds": 0.0, "cpu_seconds": 0.0}
    (backend, backend_info), backend_cost = measure(lambda: initialize_backend(arm))
    problem, common_cost = measure(lambda: prepare_problem(H, P, R, settings))
    cache, cache_cost = None, dict(zero_cost)
    if arm != "lbfgs_native":
        cache, cache_cost = measure(lambda: target_cache(problem, settings))
    if arm == "svd":
        (U, algorithm), kernel_cost = measure(lambda: solve_svd(problem, cache))
    else:
        (U, algorithm), kernel_cost = measure(lambda: solve_lbfgs(
            problem, cache, arm=arm, torch=backend, settings=settings))
    reference_cost = dict(zero_cost)
    if cache is None:
        cache, reference_cost = measure(lambda: target_cache(problem, settings))

    def validate() -> dict[str, Any]:
        reference, _ = solve_svd(problem, cache)
        return same_quality(problem, cache, U, reference,
                            algorithm_failure=algorithm["failure"], settings=settings)

    quality, validation_cost = measure(validate)
    report = {
        "schema": "pft.matched-readout-arm.v1", "arm": arm,
        "settings": asdict(settings), "algorithm": algorithm, "quality": quality,
        "backend": backend_info, "numpy_version": np.__version__,
        "all_closure_calls_including_backend_warmup": algorithm["closure_calls"] + backend_info["backend_warmup_closure_calls"],
        "all_closure_invocations_including_backend_warmup": algorithm["closure_invocations"] + backend_info["backend_warmup_closure_calls"],
        "all_backward_calls_including_backend_warmup": algorithm["backward_calls"] + backend_info["backend_warmup_backward_calls"],
        "shapes": {key: list(problem[key].shape) for key in ("H", "P", "R", "N", "A")},
        "input_sha256": problem["input_sha256"], "prepared_sha256": problem["prepared_sha256"],
        "cache_sha256": cache["cache_sha256"],
        "protection_rank": problem["protection_rank"],
        "target_rank": cache["rank"], "protection_cutoff": problem["protection_cutoff"],
        "target_cutoff": cache["cutoff"],
        "target_singular_values": cache["singular_values"].tolist(),
        "protection_singular_values": problem["protection_singular_values"].tolist(),
        "nullspace_original_P_max_abs": problem["nullspace_original_P_max_abs"],
        "nullspace_orthogonality_max_abs": problem["nullspace_orthogonality_max_abs"],
        "preconditioned_gram_error_max_abs": cache["preconditioned_gram_error_max_abs"],
        "costs": {"backend_initialization": backend_cost,
                  "common_P_nullspace_setup": common_cost,
                  "target_SVD_used_by_optimizer": cache_cost,
                  "optimizer_and_reconstruction": kernel_cost,
                  "target_SVD_only_for_comparison_validation": reference_cost,
                  "common_numerical_validation": validation_cost,
                  "conditional_solve": add_costs(common_cost, cache_cost, kernel_cost),
                  "array_computation_including_comparison_validation": add_costs(
                      backend_cost, common_cost, cache_cost, kernel_cost, reference_cost, validation_cost)},
        "full_pipeline_cost_complete": False, "full_pipeline_speedup": None,
        "conditional_timing_scope": "After fixed synthetic backend initialization/warmup; actual case starts at zero and pays its own new optimizer construction, factorizations and solve. Backend cost is separately included in full worker cost.",
        "common_validation_numpy_gradient_diagnostics": 2 if U is not None else 1,
        "missing_full_pipeline_components": ["upstream_feature_extraction_or_cache_provenance",
                                              "actual_installed_model_validation"],
        "numpy_problem_and_cache_array_bytes": sum(a.nbytes for a in
            [problem[key] for key in ("H", "P", "R", "N", "A")] +
            [cache[key] for key in ("left", "singular_values", "V", "B")]),
        "memory": process_memory(),
        "environment_threads": {name: os.environ.get(name) for name in
                                ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS")},
    }
    return U, report
