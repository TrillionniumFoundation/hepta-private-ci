"""Local algebra verification v2; no real-model editing, HIA, or RSI claim."""
from pathlib import Path
import json
import platform
import numpy as np


def projected_edit(weight, x, target, basis, eta):
    residual = target - weight @ x
    z = x - basis @ (basis.T @ x)
    # Exact zero is already satisfied, regardless of the protected projection.
    # This zero update is neither an edit nor a newly achieved improvement.
    if np.all(residual == 0):
        return np.zeros_like(weight), z, "already_satisfied"
    if np.linalg.norm(z) <= 1e-12 * max(1.0, np.linalg.norm(x)):
        return np.zeros_like(weight), z, "blocked_by_protected_span"
    delta = eta * np.outer(residual, z) / (1.0 + eta * (z @ z))
    return delta, z, "edited"


def run():
    records = []
    for seed in range(20):
        rng = np.random.default_rng(seed)
        for width, rank in [(8, 0), (8, 3), (16, 7), (32, 15)]:
            basis = np.linalg.qr(rng.normal(size=(width, rank)))[0]
            weight = rng.normal(size=(5, width))
            x = rng.normal(size=width)
            target = rng.normal(size=5)
            eta = float(10 ** rng.uniform(-2, 2))
            delta, z, state = projected_edit(weight, x, target, basis, eta)
            before = target - weight @ x
            after = target - (weight + delta) @ x
            expected = before / (1.0 + eta * (z @ z))
            preserve_error = float(np.linalg.norm(delta @ basis))
            formula_error = float(np.linalg.norm(after - expected))
            unconstrained = eta * np.outer(before, x) / (1.0 + eta * (x @ x))
            records.append({
                "seed": seed, "width": width, "protected_rank": rank,
                "eta": eta, "state": state,
                "protected_drift": preserve_error,
                "residual_formula_error": formula_error,
                "residual_before": float(np.linalg.norm(before)),
                "residual_after": float(np.linalg.norm(after)),
                "unconstrained_protected_drift": float(np.linalg.norm(unconstrained @ basis)),
            })
            assert state == "edited"
            assert preserve_error < 1e-10
            assert formula_error < 1e-10
            assert np.linalg.norm(after) <= np.linalg.norm(before) + 1e-10
        width, rank = 16, 5
        basis = np.linalg.qr(rng.normal(size=(width, rank)))[0]
        weight = rng.normal(size=(5, width))
        x = basis @ rng.normal(size=rank)
        target = weight @ x + rng.normal(size=5)
        delta, z, state = projected_edit(weight, x, target, basis, 1.0)
        records.append({
            "seed": seed, "width": width, "protected_rank": rank,
            "state": state, "projected_input_norm": float(np.linalg.norm(z)),
            "update_norm": float(np.linalg.norm(delta)),
            "residual_before": float(np.linalg.norm(target - weight @ x)),
            "residual_after": float(np.linalg.norm(target - (weight + delta) @ x)),
        })
        assert state == "blocked_by_protected_span"
        assert np.count_nonzero(delta) == 0
    edited = [r for r in records if r["state"] == "edited"]
    protected = [r for r in edited if r["protected_rank"] > 0]
    output = {
        "schema": "hepta.protected-cell-edit.local-algebra.v2",
        "experiment": "constrained_linear_cell_readout",
        "scope": "local numerical identity verification only; no real-model editing, HIA execution or RSI benchmark",
        "python": platform.python_version(), "numpy": np.__version__,
        "random_seeds": list(range(20)), "edited_cases": len(edited),
        "already_satisfied_cases": sum(r["state"] == "already_satisfied" for r in records),
        "already_satisfied_is_not_new_gain": True,
        "correctly_blocked_conflicting_cases": sum(
            r["state"] == "blocked_by_protected_span" for r in records),
        "max_protected_drift": max(r["protected_drift"] for r in edited),
        "max_residual_formula_error": max(r["residual_formula_error"] for r in edited),
        "mean_unconstrained_protected_drift": float(np.mean([
            r["unconstrained_protected_drift"] for r in protected])),
        "records": records,
    }
    with Path(__file__).with_name("protected_cell_edit_results_v2.json").open("x", encoding="utf-8") as handle:
        json.dump(output, handle, indent=2, allow_nan=False)
        handle.write("\n")
    print(json.dumps({k: v for k, v in output.items() if k != "records"}, indent=2))


if __name__ == "__main__":
    run()
