"""Replay fixed private PFT matrices; publish only identities and aggregates."""

import argparse
import hashlib
import json
import platform
import time
from pathlib import Path

import numpy as np

from field_spd import field_actions, riccati_design


INPUT_SHA256 = "88cea33b215e46b736486b2270e7f4b3adb21241e72ef22f7ccea55e892fffa8"
SOURCE_COMMIT = "9c214f2933d48e2bddb15534040437ea9d6b1990"


def decode_arrays(item):
    decoded = {}
    for name, record in item["arrays"].items():
        arr = np.asarray(record["values"], dtype=np.dtype(record["dtype"]))
        if list(arr.shape) != record["shape"]:
            raise ValueError(f"shape mismatch: {name}")
        actual = hashlib.sha256(arr.tobytes(order="C")).hexdigest()
        if actual != record["c_order_bytes_sha256"] or not np.isfinite(arr).all():
            raise ValueError(f"array identity mismatch: {name}")
        decoded[name] = arr
    return decoded


def difference(actual, expected):
    actual, expected = np.asarray(actual), np.asarray(expected)
    if actual.shape != expected.shape:
        raise ValueError("comparison shape mismatch")
    delta = actual - expected
    scale = float(np.linalg.norm(expected))
    absolute = float(np.max(np.abs(delta)))
    relative = float(np.linalg.norm(delta) / scale) if scale else absolute
    if not np.isfinite(absolute) or not np.isfinite(relative):
        raise ValueError("nonfinite comparison")
    return {"max_abs": absolute, "relative_frobenius": relative}


def dense_design(fs, ds, qs, h, lam, target):
    """Independent action-space Schur-complement reference (116-square)."""
    n, r, _ = fs.shape
    m = ds.shape[-1]
    p = np.zeros((n + 1, r, r)); ell = np.zeros((n + 1, r)); constant = np.zeros(n + 1)
    gain = np.zeros((n, m, r)); offset = np.zeros((n, m))
    p[n] = np.eye(r); ell[n] = -target; constant[n] = target @ target / 2
    for k in reversed(range(n)):
        d, f, pn, ln = ds[k], fs[k], p[k + 1], ell[k + 1]
        w = h * lam * np.eye(m) + d.T @ pn @ d
        cross = d.T @ pn @ f
        gain[k] = np.linalg.solve(w, cross)
        offset[k] = -np.linalg.solve(w, d.T @ ln)
        pk = h * np.eye(r) + f.T @ pn @ f - cross.T @ gain[k]
        p[k] = (pk + pk.T) / 2
        ell[k] = -h * target + f.T @ ln + cross.T @ offset[k]
        constant[k] = (constant[k + 1] + h * (target @ target) / 2
                       + np.trace(pn @ qs[k]) / 2 + (ln @ d @ offset[k]) / 2)
    return {"P": p, "ell": ell, "constant": constant, "K": gain, "v": offset}


def run(payload, protocol):
    if payload["source_commit"] != SOURCE_COMMIT:
        raise ValueError("unexpected manuscript commit")
    if (protocol["step"] != .01 or protocol["effort_weight"] != .03
            or protocol["horizon"] != 5 or protocol["target"] != [-.1, -.1]):
        raise ValueError("unexpected archive protocol")
    h, lam = protocol["step"], protocol["effort_weight"]
    target = np.asarray(protocol["target"], dtype=float)
    results = {}
    began = time.perf_counter()
    for name in ["gpt", "pythia"]:
        dataset = payload["datasets"][name]
        ref, stored = decode_arrays(dataset["reference"]), decode_arrays(dataset["policy"])
        if ref["J"].shape != (6, 2, 116):
            raise ValueError("unexpected field/action dimensions")
        full_d = h * ref["J"][1:]
        expected = {key: stored[key] for key in ["P", "ell", "constant"]}
        expected["K"] = np.stack([b @ k for b, k in zip(ref["B"], stored["K"])])
        expected["v"] = np.stack([b @ v for b, v in zip(ref["B"], stored["v"])])
        orthogonal = max(float(np.linalg.norm(b.T @ b - np.eye(2))) for b in ref["B"])
        lifted = difference(np.stack([d @ b.T for d, b in zip(ref["D"], ref["B"])]), full_d)
        if orthogonal > 1e-10 or lifted["relative_frobenius"] > 1e-10:
            raise ValueError("archive basis does not give the asserted full-action lift")
        start = time.perf_counter()
        dense = dense_design(ref["F"], full_d, ref["Q"], h, lam, target)
        dense_seconds = time.perf_counter() - start
        dense_diff = {key: difference(dense[key], expected[key]) for key in expected}
        owner_results = {}
        for owners in [1, 2, 4, 8]:
            partition = [np.array_split(d, owners, axis=1) for d in full_d]
            start = time.perf_counter()
            actual = riccati_design(ref["F"], partition, ref["Q"], h, lam, target)
            elapsed = time.perf_counter() - start
            comparisons = {key: difference(actual[key], expected[key]) for key in expected}
            dense_comparison = {key: difference(actual[key], dense[key]) for key in expected}
            if any(v["max_abs"] > 1e-8 or v["relative_frobenius"] > 1e-8
                   for v in list(comparisons.values()) + list(dense_comparison.values()) + list(dense_diff.values())):
                raise ValueError(f"archive replay mismatch: {name}/{owners}")
            owner_results[str(owners)] = {
                "seconds_single_observation": elapsed, "stored_policy_comparison": comparisons,
                "dense_policy_comparison": dense_comparison,
                "stage_diagnostics": actual["diagnostics"],
            }
        results[name] = {
            "field_dimension": 2, "parameter_dimension": 116, "stages": 5,
            "basis_orthogonality_max_frobenius": orthogonal, "full_action_lift_comparison": lifted,
            "dense_vs_stored": dense_diff, "dense_seconds_single_observation": dense_seconds,
            "owner_partitions": owner_results,
        }
    stage_infos = [d for result in results.values() for part in result["owner_partitions"].values()
                   for d in part["stage_diagnostics"]]
    return {
        "schema": "hepta.pft.field-spd-archive.v1", "passed": True,
        "source_repository": payload["source_repository"], "source_commit": SOURCE_COMMIT,
        "input_sha256": INPUT_SHA256, "archive_identities": payload["archive_identities"],
        "environment": {"python": platform.python_version(), "numpy": np.__version__,
                        "system": platform.system(), "machine": platform.machine()},
        "cases": results,
        "summary": {
            "datasets": 2, "unique_stages": 10, "owner_partition_variants": [1, 2, 4, 8],
            "checked_stage_solves": len(stage_infos), "rhs_per_stage": 3,
            "maximum_relative_gradient": max(max(d["relative_gradient_per_rhs"]) for d in stage_infos),
            "maximum_relative_action_error_bound": max(max(d["relative_action_error_bound_per_rhs"]) for d in stage_infos),
            "maximum_stored_policy_absolute_error": max(v["max_abs"] for result in results.values()
                  for part in result["owner_partitions"].values() for v in part["stored_policy_comparison"].values()),
            "maximum_reduced_dimension": max(d["retained_rank"] for d in stage_infos),
        },
        "elapsed_seconds": time.perf_counter() - began,
        "scope": {
            "frozen_pretrained_feature_adapter_parameters": 116,
            "new_model_training": False, "new_quality_test": False, "native_hia": False,
            "physical_multi_peer_run": False, "timings_establish_training_speedup": False,
            "original_confirmation_final_replayed": False,
            "private_raw_inputs_published_in_result": False,
        },
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--arrays", type=Path, required=True)
    parser.add_argument("--protocol", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    raw = args.arrays.read_bytes()
    if hashlib.sha256(raw).hexdigest() != INPUT_SHA256:
        raise ValueError("input payload byte identity mismatch")
    protocol_raw = args.protocol.read_bytes()
    result = run(json.loads(raw), json.loads(protocol_raw))
    result["protocol_sha256"] = hashlib.sha256(protocol_raw).hexdigest()
    result["new_source_sha256"] = {name: hashlib.sha256(Path(__file__).with_name(name).read_bytes()).hexdigest()
                                    for name in ["field_spd.py", "run_archive.py", "test_field_spd.py"]}
    args.output.write_text(json.dumps(result, indent=2, allow_nan=False) + "\n")
    print(json.dumps(result["summary"], indent=2))


if __name__ == "__main__":
    main()
