"""Read-only replay of the saved failed solve; no solve, SVD, fit or fresh data."""
import hashlib
import json
import time
from fractions import Fraction
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
SOURCE = HERE.parent / "state_probe" / "fit_v1"


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def ratio(x):
    return {"numerator": str(x.numerator), "denominator": str(x.denominator)}


def main():
    started = time.monotonic()
    paths = [SOURCE / "FAILED_SOLVE.npz", SOURCE / "FAILED_SOLVE.json",
             SOURCE / "EXECUTION_RECEIPT.json", SOURCE / "SOURCE_SEAL.json"]
    pins = {str(p): sha(p) for p in paths}
    metadata = json.loads(paths[1].read_text())
    assert metadata["artifact_sha256"] == pins[str(paths[0])]
    z = np.load(paths[0], allow_pickle=False)
    d32, y, w, w32 = z["design32"], z["target64"], z["weights64"], z["weights32"]
    d = d32.astype(np.float64)
    penalty, lam, s, rank = z["penalty"], float(z["lambda"]), z["singular64"], int(z["rank"])
    assert lam == 0.0 and d.shape == (128, 58)
    assert np.array_equal(d, z["augmented64"])
    assert np.array_equal(y, z["rhs64"])
    assert np.array_equal(w.astype(np.float32), w32)
    p64, p32 = d @ w, d32 @ w32
    gradient = d.T @ (p64 - y)
    stationarity = float(np.max(np.abs(gradient)) / (1 + np.max(np.abs(d.T @ y))))
    assert stationarity == float(z["stationarity"])
    # Independent exact dyadic arithmetic for the actual stored FP32 design and
    # stored FP64 weights/targets. This is an evaluation of w, never a new solve.
    f = Fraction.from_float
    df = [[f(float(v)) for v in row] for row in d32]
    wf = [f(float(v)) for v in w]
    yf = [f(float(v)) for v in y]
    residual = [sum((a*b for a, b in zip(row, wf)), Fraction()) - t
                for row, t in zip(df, yf)]
    exact_gradient = [sum((row[j]*r for row, r in zip(df, residual)), Fraction())
                      for j in range(d.shape[1])]
    exact_rhs = [sum((row[j]*t for row, t in zip(df, yf)), Fraction())
                 for j in range(d.shape[1])]
    exact_stationarity = max(map(abs, exact_gradient)) / (1 + max(map(abs, exact_rhs)))
    cutoff = float(z["relative_cutoff"])
    implied_rank = int(np.count_nonzero(s > cutoff * s[0]))
    assert rank == implied_rank
    weight_diagnostics = []
    for j in np.argsort(np.abs(w))[-8:][::-1]:
        j = int(j)
        weight_diagnostics.append({"column": j, "weight64": float(w[j]),
            "max_abs_design_column": float(np.max(np.abs(d[:, j]))),
            "column_l2_norm": float(np.linalg.norm(d[:, j])),
            "max_abs_coordinate_contribution": float(np.max(np.abs(d[:, j] * w[j])))})
    receipt = json.loads((SOURCE / "EXECUTION_RECEIPT.json").read_text())
    result = {
        "schema": "hepta.state-probe.v1-failure-independent-diagnosis.v1",
        "input_sha256": pins, "script_sha256": sha(Path(__file__)),
        "context": metadata["context"], "original_execution_receipt": receipt,
        "shape": list(d.shape), "lambda": lam, "reported_and_recomputed_rank": rank,
        "relative_cutoff": cutoff, "absolute_cutoff": cutoff * float(s[0]),
        "singular_values_archived": s.tolist(),
        "smallest_retained_singular_value": float(s[rank-1]),
        "condition_on_retained_space": float(s[0]/s[rank-1]),
        "first_discarded_singular_value": float(s[rank]),
        "normalized_stationarity_numpy": stationarity,
        "normalized_stationarity_exact_dyadic": ratio(exact_stationarity),
        "normalized_stationarity_exact_as_float": float(exact_stationarity),
        "max_gradient_coordinate_numpy": int(np.argmax(np.abs(gradient))),
        "max_abs_weight64": float(np.max(np.abs(w))),
        "l2_weight64": float(np.linalg.norm(w)),
        "largest_weight_coordinates": weight_diagnostics,
        "precast_mse": float(np.mean((p64-y)**2)),
        "deployed_fp32_mse": float(np.mean((p32.astype(np.float64)-y)**2)),
        "max_abs_precast_vs_deployed_prediction_gap": float(np.max(np.abs(p64-p32))),
        "max_abs_deployed_prediction": float(np.max(np.abs(p32))),
        "branch_rows": [int(np.count_nonzero(d32[:, 28])), int(np.count_nonzero(d32[:, 57]))],
        "penalized_slopes": int(np.sum(penalty)), "unpenalized_intercept_columns": [28,57],
        "new_solve_calls": 0, "new_svd_calls": 0, "task_forward_calls": 0,
        "fresh_files_read": 0, "wall_seconds": time.monotonic()-started,
        "failure_confirmed": exact_stationarity > Fraction(1, 10_000_000),
    }
    assert result["failure_confirmed"]
    assert pins == {str(p): sha(p) for p in paths}
    (HERE / "V1_FAILURE_DIAGNOSIS.json").write_text(json.dumps(result, indent=2)+"\n")
    print(json.dumps({k: result[k] for k in ["failure_confirmed", "normalized_stationarity_numpy",
          "normalized_stationarity_exact_as_float", "condition_on_retained_space",
          "max_abs_weight64", "branch_rows", "wall_seconds"]}, indent=2))


if __name__ == "__main__":
    main()
