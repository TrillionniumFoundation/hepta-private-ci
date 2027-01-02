"""Independent train/validation-only check of every raw-budget candidate.

Does not import the fitting implementation or load evaluation artifacts.
Uses exact rational sums of FP32 coefficient squares for the norm claim,
and a separate augmented least-squares solver for KKT and fit comparison.
"""

from datetime import datetime, timezone
from fractions import Fraction
import hashlib
import json
from pathlib import Path
import time

import numpy as np
import scipy
from scipy.linalg import lstsq


HERE = Path(__file__).resolve().parent
ARTIFACTS = HERE / "artifacts"
INPUT = HERE.parent / "hcsn_snapshot/qualification/hcsn_rollover_audit_20261206/robustness_results"


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def exact_norm_budget(a, cap):
    squared = sum((Fraction.from_float(float(v)) ** 2 for v in a), Fraction(0))
    cap_squared = Fraction.from_float(float(cap)) ** 2
    return squared <= cap_squared, cap_squared - squared


def main():
    started = time.perf_counter()
    seal = json.loads((ARTIFACTS / "CANDIDATES_SEAL.json").read_text())
    for name, expected in seal["sha256"].items():
        if sha(ARTIFACTS / name) != expected:
            raise AssertionError("Candidate digest changed: " + name)
    for name, expected in seal["parent_input_sha256"].items():
        if sha(INPUT / name) != expected:
            raise AssertionError("Archived input digest changed: " + name)
    original = np.load(INPUT / "fit_arrays.npz", allow_pickle=False)
    original_candidates = np.load(INPUT / "candidates.npz", allow_pickle=False)
    emitted = np.load(ARTIFACTS / "all_caps.npz", allow_pickle=False)
    fit = json.loads((ARTIFACTS / "FIT.json").read_text())
    selection = json.loads((ARTIFACTS / "SELECTION.json").read_text())
    yt = original["train_targets"].astype(float).reshape(-1)
    yv = original["validation_targets"].astype(float)
    ymean = yt.mean()
    yc = yt - ymean
    n = len(yt)
    labels = [row["label"] for row in selection["scores_by_cap"]]
    bundles = {label: np.load(ARTIFACTS / f"candidates_cap_{label}.npz", allow_pickle=False) for label in labels}
    all_rows = []
    exact_admissions = 0
    for row in fit["rows"]:
        key = f"{row['seed']}_{row['arm']}"
        train = original[f"{key}__train_features"].reshape(-1, 24)
        valid = original[f"{key}__validation_features"].reshape(-1, 24)
        x = train.astype(float)
        mean_x = x.mean(axis=0)
        xc = x - mean_x
        xs = xc / np.sqrt(n)
        ys = yc / np.sqrt(n)
        h = xc.T @ yc / n
        for index, record in enumerate(row["grid"]):
            label, cap, lam = record["cap_label"], record["cap"], record["lambda"]
            bundle = bundles[label]
            a = bundle[f"{key}__weights"][:-1]
            w = bundle[f"{key}__weights"]
            center = bundle[f"{key}__center"]
            scale = bundle[f"{key}__scale"]
            if a.dtype != np.float32 or not np.array_equal(scale, np.ones(24, dtype=np.float32)):
                raise AssertionError("Serialized raw-coefficient contract mismatch")
            if not np.array_equal(w, emitted[f"{key}__grid_weights"][index]):
                raise AssertionError("Grid/bundle coefficient mismatch")
            if not np.array_equal(center, mean_x.astype(np.float32)):
                raise AssertionError("Center is not the training mean")
            for hidden in ("input", "bias", "recurrent"):
                hidden_key = f"{row['seed']}__hidden__{hidden}"
                if not np.array_equal(bundle[hidden_key], original_candidates[hidden_key]):
                    raise AssertionError("Encoder parameter changed")
            gap = None
            if cap is not None:
                passed, gap_fraction = exact_norm_budget(a, cap)
                if not passed:
                    raise AssertionError("Exact rational coefficient norm exceeds budget")
                exact_admissions += 1
                gap = float(gap_fraction)
            # Solve the same regularized stationarity equations by independently
            # forming an augmented design, without using the SVD secular code.
            augmented_x = np.vstack([xs, np.sqrt(lam) * np.eye(24)])
            augmented_y = np.r_[ys, np.zeros(24)]
            reference, _, rank, _ = lstsq(
                augmented_x, augmented_y, cond=np.finfo(float).eps * max(x.shape),
                lapack_driver="gelsd",
            )
            residual = xc.T @ (xc @ reference - yc) / n + lam * reference
            kkt = float(np.linalg.norm(residual) / max(np.linalg.norm(h), np.finfo(float).tiny))
            if kkt > 1e-7:
                raise AssertionError("Independent augmented KKT check failed")
            coefficient_difference = float(np.linalg.norm(a.astype(float) - reference))
            relative_difference = coefficient_difference / max(1.0, float(np.linalg.norm(reference)))
            if relative_difference > 3e-6:
                raise AssertionError("Stored solution differs from independent optimizer beyond FP32 contraction")
            actual = (((valid - center) / scale) @ a + w[-1]).reshape(6, 128)
            if not np.array_equal(actual, emitted[f"{key}__grid_validation_predictions"][index]):
                raise AssertionError("Stored validation predictions do not replay")
            mse = np.mean((actual.astype(float) - yv) ** 2, axis=1)
            nmse = mse / np.mean(yv ** 2, axis=1)
            if not np.allclose(nmse, record["validation_condition_nmse"], atol=1e-14, rtol=0):
                raise AssertionError("Validation metrics do not replay")
            all_rows.append({"seed": row["seed"], "arm": row["arm"], "cap": cap,
                             "exact_squared_budget_gap": gap, "independent_kkt_relative": kkt,
                             "reference_norm": float(np.linalg.norm(reference)),
                             "relative_coefficient_difference": relative_difference,
                             "augmented_design_rank": int(rank), "validation_replayed": True})
    scores = []
    for index in range(5):
        score = max(row["grid"][index]["worst_validation_nmse"] for row in fit["rows"])
        scores.append(score)
    minimum = min(scores[:-1])
    selected = next(i for i in range(4) if scores[i] <= minimum + 1e-12)
    if selected != selection["selected_index"]:
        raise AssertionError("Global minimax finite-cap choice does not replay")
    result = {
        "passed": True, "created_at_utc": datetime.now(timezone.utc).isoformat(),
        "candidate_count": len(all_rows), "finite_exact_norm_admissions": exact_admissions,
        "independent_solver": "scipy.linalg.lstsq with an augmented raw-centered design, LAPACK gelsd",
        "norm_comparison": "exact rational sum of squares of stored IEEE FP32 coefficients <= exact integer B^2",
        "selected_index_replayed": selected, "selected_cap_replayed": selection["selected_cap"],
        "encoder_unchanged_all_bundles": True, "all_validation_predictions_bitwise_replayed": True,
        "max_independent_kkt_relative": max(row["independent_kkt_relative"] for row in all_rows),
        "max_relative_coefficient_difference": max(row["relative_coefficient_difference"] for row in all_rows),
        "source_sha256": sha(Path(__file__)), "candidate_seal_sha256": sha(ARTIFACTS / "CANDIDATES_SEAL.json"),
        "seconds_after_imports": time.perf_counter() - started,
        "versions": {"numpy": np.__version__, "scipy": scipy.__version__},
        "evaluation_accessed": False, "rows": all_rows,
    }
    (HERE / "INDEPENDENT_VERIFICATION.json").write_text(json.dumps(result, indent=2, allow_nan=False) + "\n")
    print(json.dumps({k: v for k, v in result.items() if k != "rows"}, indent=2))


if __name__ == "__main__":
    main()
