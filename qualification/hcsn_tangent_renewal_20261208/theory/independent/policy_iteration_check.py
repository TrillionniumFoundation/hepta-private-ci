"""Independent finite-state QVI check for the nonlinear delayed-reset model.

The finite-state solver searches all statewise continue/reset policies. It does
not impose a threshold, reuse the BVP discretization, or use its derivatives.
The BVP is used only as a separately computed comparison after policy iteration.
"""
import argparse
import hashlib
import importlib.util
import json
import time
from pathlib import Path

import numpy as np
from scipy.sparse import diags
from scipy.sparse.linalg import spsolve


def solve_discrete(model, size):
    x = np.linspace(model.lower_search, model.cap, size)
    spacing = x[1] - x[0]
    drift = model.drift(x)
    left = model.diffusion / spacing**2 - drift / (2 * spacing)
    right = model.diffusion / spacing**2 + drift / (2 * spacing)
    if np.min(left) <= 0 or np.min(right) <= 0:
        raise ValueError("Centered stencil does not define positive jump rates")
    # Declared reflecting endpoints. The lower endpoint always ends up in the
    # reset set, so its chosen reflection does not enter the resulting policy.
    # A symmetric ghost point enforces U'=0 at the geometric endpoint,
    # giving twice the one-sided diffusion rate and zero drift contribution.
    left[0] = 0
    right[0] = 2 * model.diffusion / spacing**2
    right[-1] = 0
    left[-1] = 2 * model.diffusion / spacing**2
    generator = diags([left[1:], -(left + right), right[:-1]], [-1, 0, 1], format="csr")
    cont = diags(np.full(size, model.discount), format="csr") - generator
    j = int(np.searchsorted(x, model.reset) - 1)
    frac = (model.reset - x[j]) / spacing
    reset_indices = np.array([j, j + 1])
    reset_weights = np.array([1 - frac, frac])
    survival_discount = np.exp(-model.discount * model.delay)
    reward = model.reward(x)
    reset = np.zeros(size, dtype=bool)
    residual_tolerance = 3e-8
    history = []
    for iteration in range(100):
        matrix = cont.tolil()
        rhs = reward.copy()
        for i in np.flatnonzero(reset):
            matrix.rows[i] = [int(i)]
            matrix.data[i] = [1.0]
            for k, weight in zip(reset_indices, reset_weights):
                matrix[i, int(k)] -= survival_discount * weight
            rhs[i] = -model.reset_cost
        value = spsolve(matrix.tocsr(), rhs)
        jump_value = -model.reset_cost + survival_discount * (value[reset_indices] @ reset_weights)
        continue_residual = reward - cont @ value
        intervene_residual = jump_value - value
        new_reset = reset.copy()
        new_reset[intervene_residual > continue_residual + residual_tolerance] = True
        new_reset[continue_residual > intervene_residual + residual_tolerance] = False
        switches = int(np.count_nonzero(new_reset != reset))
        history.append({"iteration": iteration, "switches": switches})
        if switches == 0:
            break
        reset = new_reset
    else:
        raise ArithmeticError("Policy iteration did not converge")
    active = np.flatnonzero(~reset)
    stopped = np.flatnonzero(reset)
    is_threshold = bool(len(stopped) and len(active) and np.array_equal(stopped, np.arange(active[0])))
    if not is_threshold:
        raise ArithmeticError("Optimal discrete intervention set is not a lower interval")
    if reset[reset_indices].any():
        raise ArithmeticError("Reset destination is not in the continuation set")
    qvi_residual = np.maximum(continue_residual, intervene_residual)
    row = {
        "states": size,
        "spacing": float(spacing),
        "policy_iterations": len(history),
        "unconstrained_policy_is_threshold": is_threshold,
        "last_reset_node": float(x[stopped[-1]]),
        "first_continue_node": float(x[active[0]]),
        "max_qvi_residual": float(np.max(np.abs(qvi_residual))),
        "min_offdiagonal_jump_rate": float(min(left[1:].min(), right[:-1].min())),
        "reset_value": float(jump_value),
        "history": history,
    }
    return x, value, row


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--reference", type=Path, default=Path(__file__).resolve().parents[1] / "nonlinear_reset.py")
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    spec = importlib.util.spec_from_file_location("nonlinear_reset_reference", args.reference)
    module = importlib.util.module_from_spec(spec)
    import sys
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    model = module.Model()
    start = time.perf_counter()
    solutions = [solve_discrete(model, size) for size in (129, 257, 513, 1025, 2049)]
    boundary, field, _, _ = module.solve(model)
    rows = []
    for x, value, row in solutions:
        expected = field.sol(np.maximum(x, boundary))[0]
        row.update({
            "max_value_error_vs_independent_bvp": float(np.max(np.abs(value - expected))),
            "rms_value_error_vs_independent_bvp": float(np.sqrt(np.mean((value - expected)**2))),
            "threshold_midpoint_error": abs((row["last_reset_node"] + row["first_continue_node"]) / 2 - boundary),
            "boundary_in_discrete_switch_cell": bool(row["last_reset_node"] <= boundary <= row["first_continue_node"]),
        })
        rows.append(row)
    result = {
        "scope": "Independent centered positive-rate CTMC policy iteration, allowing continue or delayed reset at every state. Numerical consistency and refinement, not an interval proof.",
        "reference_sha256": hashlib.sha256(args.reference.read_bytes()).hexdigest(),
        "reference_boundary": boundary,
        "lower_boundary_note": "Artificial lower reflection is outside the optimized continuation region; every stopped state intervenes immediately.",
        "rows": rows,
        "elapsed_wall_seconds": time.perf_counter() - start,
    }
    if max(r["max_qvi_residual"] for r in rows) > 2e-7:
        raise ArithmeticError("QVI residual too large")
    if rows[-1]["max_value_error_vs_independent_bvp"] > 0.002:
        raise ArithmeticError("Fine-grid value does not match the continuum comparison")
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps({"reference_boundary": boundary, "rows": rows, "elapsed": result["elapsed_wall_seconds"]}, indent=2))


if __name__ == "__main__":
    main()
