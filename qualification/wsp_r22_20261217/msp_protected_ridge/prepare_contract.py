"""Create the finite pre-execution contract. Does not import or run Torch."""
from pathlib import Path
import hashlib
import json

ROOT = Path(__file__).resolve().parent
X = [[1, 0, 1, 0], [0, 1, 0, 1], [0, 0, 1, 1], [1, 0, 2, -1], [0, 1, -1, 2], [1, 1, 0, 0]]
R = [[2, -1], [1, 3], [-1, 2], [3, 0], [0, -2], [2, 1]]
I4 = [[int(i == j) for j in range(4)] for i in range(4)]
EMPTY4 = [[] for _ in range(4)]
cases = [
    dict(id="protected_rank2", group="protected_rank2", x=X, r=R,
         p=[[1, 1, 0, 0], [2, 2, 0, 0], [0, 0, 1, 1]],
         oracle_basis=[[1, 0], [-1, 0], [0, 1], [0, -1]], expected_retained_rank=2),
    dict(id="unprotected", group="unprotected", x=X, r=R, p=[], oracle_basis=I4, expected_retained_rank=0),
    dict(id="fully_protected", group="fully_protected", x=X, r=R, p=I4, oracle_basis=EMPTY4, expected_retained_rank=4),
    dict(id="zero_features", group="zero_features", x=[[0, 0], [0, 0], [0, 0]],
         r=[[1], [-2], [3]], p=[], oracle_basis=[[1, 0], [0, 1]], expected_retained_rank=0),
    dict(id="threshold_weak", group="rank_threshold", x=[[1, 0], [0, 1]], r=[[0], [1]],
         p=[[1, 0], [0, 2.0 ** -56]], oracle_basis=[[0], [1]], expected_retained_rank=1),
    dict(id="threshold_rescaled", group="rank_threshold", x=[[1, 0], [0, 1]], r=[[0], [1]],
         p=[[1, 0], [0, 1]], oracle_basis=[[], []], expected_retained_rank=2),
    dict(id="colliding_features", group="architecture", x=[[1], [1]], r=[[-1], [1]],
         p=[[1]], oracle_basis=[[]], expected_retained_rank=1),
    dict(id="augmented_features", group="architecture", x=[[1, -1], [1, 1]], r=[[-1], [1]],
         p=[[1, 0]], oracle_basis=[[0], [1]], expected_retained_rank=1),
]
contract = {
    "schema": "msp-protected-ridge-finite-contract-v1",
    "source": {
        "repository": "dengzhe-hou/Model-Space-Programming",
        "commit": "9ed2aebf8a03c66efb418c1c19b5c4c096947ce6",
        "path": "baselines/fwsp/native/protected_ridge.py",
        "git_blob_sha1": "2728a7bba3162257009118d88471345e95230409",
        "sha256": hashlib.sha256((ROOT / "vendor/protected_ridge.py").read_bytes()).hexdigest(),
        "license": "MIT",
    },
    "scope": "Unmodified official primitive, synthetic matrices only; not MSP-Bench or model capability reproduction.",
    "number_of_groups": 6,
    "number_of_official_calls": 8,
    "device": "cpu",
    "input_dtype": "torch.float64",
    "expected_torch_version": "2.13.0+rocm7.14.0",
    "thread_count": 1,
    "minimum_mem_available_bytes_before_torch_import": 3 * 1024 ** 3,
    "maximum_internal_wall_seconds": 80,
    "absolute_numeric_tolerance": 1e-11,
    "stationarity_absolute_tolerance": 1e-10,
    "protection_absolute_tolerance": 1e-11,
    "cross_case_requirements": {
        "weak_threshold_unit_span_drift_gt": 0.5,
        "rescaled_threshold_update_max_abs_le": 1e-11,
        "colliding_feature_mse_ge": 1.0,
        "augmented_feature_mse_lt": 0.001,
        "augmented_feature_sign_correct": 2,
    },
    "oracle": {
        "arithmetic": "Python Fraction Gaussian elimination; independent constrained primal normal equations",
        "equations": "[(XU)^T(XU)/n + lambda U^TU]B=(XU)^TR/n; Delta=UB",
        "lambda": "Fraction.from_float(max(0.01 * mean(original X squared), binary64 epsilon)); same binary64 scalar as the official code",
        "basis": "Predeclared exact rational basis of the retained nullspace. In threshold_weak this is deliberately not the nullspace of the full exact-real P.",
        "certification_limit": "Real-algebraic oracle with numeric comparison tolerance, not an outward-rounded execution certificate.",
    },
    "prohibitions": ["No dataset or holdout access", "No model checkpoint", "No optimizer or backward", "No tuning after outcomes", "No architecture or source modification inside the official function", "No new idempotency key after unknown launch"],
    "cases": cases,
}
target = ROOT / "CONTRACT.json"
data = (json.dumps(contract, indent=2, sort_keys=True, allow_nan=False) + "\n").encode()
with target.open("xb") as f:
    f.write(data)
print(json.dumps({"path": str(target), "bytes": len(data), "sha256": hashlib.sha256(data).hexdigest(), "official_calls": 8}, sort_keys=True))
