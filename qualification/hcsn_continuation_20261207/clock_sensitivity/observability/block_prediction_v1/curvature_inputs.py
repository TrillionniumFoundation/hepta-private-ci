"""Exact original K20/ TRAIN readers; no target-array access or fit API."""
import hashlib
import json
import os
from pathlib import Path
import time

import numpy as np

BASE = Path("/home/qian-qi/hepta-cells-ca1a-clock-20261207-audit/v2")
K20 = BASE / "functional_block_K20_TRAIN_continuation_v1/results"
TRAIN = BASE / "observability_train_controlled_v2/results"
ENDPOINTS_SHA = "f7c98da2540f4f6e915116b51e13743e355f8ab293886500910ffbcdfef165cc"
K20_SHA = "0d027f61e0c35b689407b3b872d184e09b52b0a621117b6264b93581d7393f3c"
K20_STDOUT_SHA = "9f8ae5843ecf2558f3eee43f6ee31d3736a62620b278a00047f06bce478d36e4"
TRAIN_MANIFEST_SHA = "95588bed00dcd3b54ec8bb4a9832e85a068cc4e7a22c76bc3093023d51d1c37e"
TRAIN_NPZ_SHA = "bca551c7120d597075e275279c1df00952f4f5d926d3ed46bce189fd53d9318a"
MODELS = ("860201__hcsn", "860201__ordinary_linear", "860203__hcsn", "860203__ordinary_linear")
COST_KEYS = (
    "input_sha_bytes", "input_sha_checks", "input_sha_seconds", "decoded_arrays", "decoded_bytes", "decode_seconds",
    "decoded_label_residual_positions", "matrix_scalar_multiplies", "residual_matrix_scalar_multiplies",
    "contraction_scalar_multiplies", "residual_contraction_scalar_multiplies", "kronecker_scalar_multiplies", "norm_scalar_positions",
    "attempted_thin_qr", "attempted_complete_qr", "attempted_svd", "attempted_eigh", "attempted_diagnostic_solve",
    "thin_qr_seconds", "complete_qr_seconds", "svd_seconds", "eigh_seconds", "diagnostic_solve_seconds", "gauge_checks",
    "retained_array_bytes", "retained_array_seconds", "journal_bytes_written", "journal_files_written", "journal_write_seconds",
    "journal_encode_seconds", "journal_raw_array_bytes", "journal_readback_bytes", "journal_readback_files",
    "journal_readback_seconds", "journal_completed_checkpoints")


def new_cost():
    return {key: 0 for key in COST_KEYS}


def original_unknown_absent():
    return not os.path.lexists(BASE / "observability_train_v1")


def verified(path, expected, cost, checks, size=None):
    began = time.perf_counter()
    data = path.read_bytes()
    actual = hashlib.sha256(data).hexdigest()
    elapsed = time.perf_counter() - began
    cost["input_sha_bytes"] += len(data)
    cost["input_sha_checks"] += 1
    cost["input_sha_seconds"] += elapsed
    checks.append({"path": str(path), "bytes": len(data), "sha256": actual, "expected": expected, "seconds": elapsed})
    if actual != expected or (size is not None and len(data) != size):
        raise ValueError("immutable_original_source_bytes")
    return data


def array(data, descriptor, archive, cost, reads):
    began = time.perf_counter()
    key = descriptor["key"]
    value = data[key]
    digest = hashlib.sha256(value.tobytes()).hexdigest()
    elapsed = time.perf_counter() - began
    cost["decoded_arrays"] += 1
    cost["decoded_bytes"] += value.nbytes
    cost["decode_seconds"] += elapsed
    reads.append({"archive": archive, "key": key, "shape": list(value.shape), "dtype": str(value.dtype),
        "bytes": value.nbytes, "raw_sha256": digest, "seconds": elapsed})
    if value.dtype != np.dtype("float64") or descriptor["dtype"] != "float64" or list(value.shape) != descriptor["shape"] \
            or value.nbytes != descriptor["bytes"] or digest != descriptor["raw_sha256"] or not np.isfinite(value).all():
        raise ValueError("complete_original_FP64_array_identity")
    if key in ("final__data_residual_q", "final__mesh_prediction_q"):
        cost["decoded_label_residual_positions"] += value.size
    return value


def load_all(cost, checks, reads):
    if not original_unknown_absent():
        raise RuntimeError("original_UNKNOWN_output_appeared_no_merge")
    endpoints = json.loads(verified(Path(__file__).with_name("CURVATURE_ENDPOINTS.json"), ENDPOINTS_SHA, cost, checks))
    result = json.loads(verified(K20 / "RESULTS.json", K20_SHA, cost, checks))
    complete_return = json.loads(verified(K20.parent / "stdout", K20_STDOUT_SHA, cost, checks))
    manifest = json.loads(verified(TRAIN / "MANIFEST.json", TRAIN_MANIFEST_SHA, cost, checks))
    if manifest["TRAIN.npz"] != TRAIN_NPZ_SHA or endpoints["TRAIN_npz_sha256"] != TRAIN_NPZ_SHA:
        raise ValueError("same_TRAIN_archive_identity")
    verified(TRAIN / "TRAIN.npz", TRAIN_NPZ_SHA, cost, checks)
    expected_roster = [(seed, model) for seed in (930823, 930827) for model in MODELS]
    if [(r["seed"], r["model"]) for r in endpoints["rows"]] != expected_roster \
            or [(r["seed"], r["model"]) for r in result["rows"]] != expected_roster:
        raise ValueError("complete_unselected_original_roster")
    loaded = []
    with np.load(TRAIN / "TRAIN.npz", allow_pickle=False) as train:
        for endpoint in endpoints["rows"]:
            expected_dir = f"{endpoint['seed']}__{endpoint['model']}/final"
            if endpoint["relative_directory"] != expected_dir:
                raise ValueError("fixed_endpoint_directory")
            directory = K20 / expected_dir
            if not directory.resolve().is_relative_to(K20.resolve()):
                raise ValueError("original_checkpoint_path")
            raw = verified(directory / "MANIFEST.json", endpoint["manifest_sha256"], cost, checks)
            actual_manifest = json.loads(raw)
            if actual_manifest["members"] != endpoint["members"] or endpoint["manifest_sha256"] != endpoint["checkpoint_manifest_sha256_from_original_RESULTS"]:
                raise ValueError("same_checkpoint_manifest")
            for name, info in endpoint["members"].items():
                if name not in ("INTENT.json", "RECORD.json", "ARRAYS.npz"):
                    raise ValueError("fixed_checkpoint_member_name")
                verified(directory / name, info["sha256"], cost, checks, info["bytes"])
            with np.load(directory / "ARRAYS.npz", allow_pickle=False) as original:
                if set(original.files) != {v["key"] for v in endpoint["array_index"]}:
                    raise ValueError("complete_final_original_array_roster")
                arrays = {v["key"]: array(original, v, expected_dir, cost, reads) for v in endpoint["array_index"]}
            for key in ("channel", "full_scale", "target_scale", "output_scale"):
                if np.any(arrays["frozen_units__" + key] <= 0):
                    raise ValueError("positive_original_units")
            expected_keys = [f"{endpoint['seed']}__{endpoint['model']}__{dt}__aligned" for dt in (0.025, 0.0125)]
            if [v["key"] for v in endpoint["TRAIN_native_arrays"]] != expected_keys:
                raise ValueError("fixed_two_dt_native_arrays_only")
            native = np.asarray([array(train, v, "TRAIN", cost, reads) for v in endpoint["TRAIN_native_arrays"]])
            if native.shape != (2, 64, 4, 226):
                raise ValueError("original_native_state_shape")
            loaded.append((endpoint, native, arrays))
    return loaded, result, complete_return
