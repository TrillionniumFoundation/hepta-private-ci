"""Select one numerical dyadic proof witness; never fit or install model weights.

The independent verifier does not import this module or trust its diagnostics.
"""
import argparse
import hashlib
import json
from pathlib import Path
import struct
import time
import numpy as np

PARENT_SHA = "cf5231e13ba4278741b7c5550474f36a302eaf1730f5a8f2084aa1b46450d3bc"
SEAL_SHA = "06a2484e613d533c1e82ea7d3dd4f96993f42e58ea70fe30a2e634387e5971eb"
NAMES = ("protection_hidden", "calibration_hidden", "transfer_hidden", "fresh64_hidden",
         "teacher_hidden", "teacher_selected_logits", "targets", "writable")


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def quantize(values, bits):
    return [int(round(float(value)*(1 << bits))) for value in values]


def generate(parent, seal, output):
    started = time.monotonic_ns()
    if sha(parent) != PARENT_SHA or sha(seal) != SEAL_SHA or output.exists():
        raise ValueError("fixed parent/seal identities and fresh output required")
    with np.load(parent, allow_pickle=False) as archive:
        arrays = {key: archive[key].copy() for key in NAMES}
    identities = {key: {"shape": list(value.shape), "dtype": value.dtype.str,
        "raw_c_order_sha256": hashlib.sha256(np.ascontiguousarray(value).tobytes()).hexdigest(),
        "interpretation": "signed integer" if key in ("targets", "writable") else "exact stored IEEE binary32 rational"}
        for key, value in arrays.items()}
    P = arrays["protection_hidden"].astype(np.float64)
    R = np.vstack((arrays["calibration_hidden"], arrays["transfer_hidden"])).astype(np.float64)
    S = arrays["fresh64_hidden"].astype(np.float64)
    M = np.vstack((P, R, S))
    row = 0  # Fixed first target row, no adaptive target-row search.
    writable, target = arrays["writable"], int(arrays["targets"][row])
    target_column = int(np.flatnonzero(writable == target)[0])
    logits = arrays["teacher_selected_logits"][row].astype(np.float64)
    competitors = [int(i) for i in np.argsort(-logits, kind="stable") if i != target_column]
    competitor_column = competitors[0]
    h = arrays["teacher_hidden"][row].astype(np.float64)
    margin = 2-logits[target_column]+logits[competitor_column]
    if margin <= 0:
        raise ValueError("the fixed target row did not give a useful necessary margin")
    _, singular, right = np.linalg.svd(P, full_matrices=True)
    if len(singular) != 16 or singular[-1] <= 0:
        raise ValueError("unexpected protection geometry")
    V = right[16:].T
    C = R.T@R/96+S.T@S/64
    x = V@np.linalg.solve(V.T@C@V, V.T@h)
    aP = np.linalg.solve(P@P.T, P@(h-C@x))
    a0 = np.concatenate((aP, R@x/96, S@x/64))
    selected = list(range(128))
    A = M[selected].T
    inverse = np.linalg.inv(A)
    if not np.isfinite(a0).all() or not np.isfinite(inverse).all():
        raise ValueError("numerical witness is not finite")
    a_bits = b_bits = 40
    gates = json.loads(seal.read_text())["scientific_gates"]
    values = {"rho": gates["rho"], "tolerance": gates["protection_max_logit_drift"],
              "individual_budget": gates["actual_risk96_max"]}
    witness = {"schema": "hepta.pft.exact-joint-margin-witness.v1",
        "parent_sha256": PARENT_SHA, "sealed_manifest_sha256": SEAL_SHA,
        "generator_sha256": sha(__file__), "array_identities": identities,
        "teacher_row": row, "target_token": target,
        "competitor_token": int(writable[competitor_column]),
        "selected_rows": selected, "a0_binary_exponent": a_bits,
        "a0_numerators": quantize(a0, a_bits), "inverse_binary_exponent": b_bits,
        "inverse_numerators": [quantize(line, b_bits) for line in inverse],
        "protocol_binary64_hex": {key: struct.pack(">d", value).hex() for key, value in values.items()},
        "selection": "first teacher row; highest-logit other writable token; first128 rows; 40 binary fractional bits",
        "model_calls": 0, "candidate_fits": 0, "new_candidates": 0}
    K = float(96*np.sum(a0[16:112]**2)+64*np.sum(a0[112:]**2))
    report = {"schema": "hepta.pft.exact-joint-margin-generation.v1", "witness_only_not_proof": True,
        "numeric_margin": float(margin), "numeric_weighted_coefficient_square": K,
        "numeric_lower_estimate": float(margin**2/(4*K)),
        "numeric_representation_residual_infinity": float(np.linalg.norm(M.T@a0-h, np.inf)),
        "selected_matrix_condition": float(np.linalg.cond(A)),
        "numpy_version": np.__version__, "model_calls": 0, "candidate_fits": 0,
        "new_candidates": 0, "target_rows_tried": 1, "coefficient_bits": a_bits,
        "inverse_bits": b_bits, "elapsed_nanoseconds": time.monotonic_ns()-started}
    if sha(parent) != PARENT_SHA or sha(seal) != SEAL_SHA:
        raise ValueError("bound inputs changed")
    output.mkdir(parents=True, exist_ok=False)
    (output/"WITNESS.json").write_text(json.dumps(witness, separators=(",", ":"))+"\n")
    report["witness_sha256"] = sha(output/"WITNESS.json")
    report["witness_bytes"] = (output/"WITNESS.json").stat().st_size
    (output/"GENERATION_REPORT.json").write_text(json.dumps(report, indent=2, allow_nan=False)+"\n")
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--parent", type=Path, required=True)
    parser.add_argument("--seal", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(generate(args.parent, args.seal, args.output), indent=2))
