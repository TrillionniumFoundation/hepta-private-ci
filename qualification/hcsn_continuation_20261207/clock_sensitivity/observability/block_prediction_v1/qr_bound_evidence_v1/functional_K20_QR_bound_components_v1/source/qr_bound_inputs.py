"""Pinned original curvature carriers; only the frozen thirteen arrays are decoded."""
import hashlib
import io
import json
import os
from pathlib import Path
import time

import numpy as np

BASE = Path("/home/qian-qi/hepta-cells-ca1a-clock-20261207-audit/v2")
ORIGINAL = BASE / "functional_K20_reduced_curvature_v1"
COMPLETE = BASE / "functional_K20_reduced_curvature_complete_v1/COMPLETE.json"
PINS_SHA = "a070d95861bc34e3dcc53bfb3787312a1f8fdb7c7dfcfefd8fcde9761f1993dc"
KEYS = ("a", "F", "r", "M", "a_QR_return_0", "a_QR_return_1", "Ra_singular_values_return_0",
    "CF", "DM_raw_return", "Qperp", "Hh_true_unsymmetrized", "true_eigh_return_0", "horizontal_gradient")
MODELS = ("860201__hcsn", "860201__ordinary_linear", "860203__hcsn", "860203__ordinary_linear")
COST_KEYS = (
    "source_sha_bytes", "source_sha_files", "source_sha_seconds",
    "input_sha_bytes", "input_sha_checks", "input_sha_seconds", "decoded_arrays", "decoded_bytes", "decode_seconds",
    "decoded_saved_residual_positions", "decoded_explicit_residual_derived_positions", "array_validation_positions",
    "matrix_calls", "matrix_scalar_multiplies", "residual_matrix_scalar_multiplies", "kronecker_calls",
    "kronecker_scalar_multiplies", "norm_calls", "norm_scalar_positions", "elementwise_positions", "reduction_positions",
    "scalar_formula_blocks", "scalar_formula_seconds", "retained_array_bytes", "retained_array_seconds",
    "journal_bytes_written", "journal_files_written", "journal_write_seconds", "journal_encode_seconds",
    "journal_raw_array_bytes", "journal_readback_bytes", "journal_readback_files", "journal_readback_seconds",
    "journal_completed_checkpoints")


def new_cost():
    return {key: 0 for key in COST_KEYS}


def original_unknown_absent():
    return not os.path.lexists(BASE / "observability_train_v1")


def verified(path, expected, cost, checks):
    began = time.perf_counter()
    raw = path.read_bytes()
    sha = hashlib.sha256(raw).hexdigest()
    seconds = time.perf_counter() - began
    cost["input_sha_bytes"] += len(raw)
    cost["input_sha_checks"] += 1
    cost["input_sha_seconds"] += seconds
    checks.append({"path": str(path), "bytes": len(raw), "sha256": sha, "expected": expected, "seconds": seconds})
    if sha != expected["sha256"] or ("bytes" in expected and len(raw) != expected["bytes"]):
        raise ValueError("original_immutable_file_identity")
    return raw


def load_all(cost, checks, reads):
    if not original_unknown_absent():
        raise RuntimeError("original_UNKNOWN_output_appeared_no_merge")
    pins = json.loads(verified(Path(__file__).with_name("QR_BOUND_ENDPOINTS.json"), {"sha256": PINS_SHA}, cost, checks))
    previous = json.loads(verified(ORIGINAL / "results/RESULTS.json", pins["previous_results"], cost, checks))
    previous_return = json.loads(verified(ORIGINAL / "stdout", pins["previous_stdout"], cost, checks))
    complete = json.loads(verified(COMPLETE, pins["previous_complete"], cost, checks))
    roster = [(seed, model) for seed in (930823, 930827) for model in MODELS]
    if complete["full_derived_artifact"]["sha256"] != pins["previous_complete_archive_sha256"] \
            or previous["source_commit"] != pins["previous_source_commit"] \
            or [(r["seed"], r["model"]) for r in pins["rows"]] != roster \
            or [(r["seed"], r["model"]) for r in previous["rows"]] != roster:
        raise ValueError("whole_original_roster_and_source")
    loaded = []
    for endpoint, old in zip(pins["rows"], previous["rows"], strict=True):
        name = f"{endpoint['seed']}__{endpoint['model']}"
        if endpoint["relative_directory"] != name or tuple(endpoint["selected_array_keys"]) != KEYS:
            raise ValueError("frozen_original_directory_and_decode_roster")
        directory = ORIGINAL / "results" / name
        manifest = json.loads(verified(directory / "MANIFEST.json", endpoint["manifest"], cost, checks))
        if manifest["members"] != endpoint["members"] or old["checkpoint"]["manifest_sha256"] != endpoint["manifest"]["sha256"]:
            raise ValueError("same_original_checkpoint")
        if set(endpoint["members"]) != {"INTENT.json", "RECORD.json", "ARRAYS.npz"}:
            raise ValueError("fixed_checkpoint_members")
        originals = {key: verified(directory / key, expected, cost, checks) for key, expected in endpoint["members"].items()}
        record = json.loads(originals["RECORD.json"])
        if record["array_index"] != endpoint["complete_array_index"] or len(record["array_index"]) != 43 \
                or record["record"]["status"] != "OBSERVED_FIXED_ENDPOINT":
            raise ValueError("complete_original_array_descriptors")
        descriptors = {value["key"]: value for value in record["array_index"]}
        saved = {}
        with np.load(io.BytesIO(originals["ARRAYS.npz"]), allow_pickle=False) as archive:
            if len(archive.files) != 43 or set(archive.files) != set(descriptors):
                raise ValueError("complete_NPZ_key_roster")
            for key in KEYS:
                began = time.perf_counter()
                value, expected = archive[key], descriptors[key]
                sha = hashlib.sha256(value.tobytes()).hexdigest()
                seconds = time.perf_counter() - began
                cost["decoded_arrays"] += 1
                cost["decoded_bytes"] += value.nbytes
                cost["decode_seconds"] += seconds
                cost["array_validation_positions"] += value.size
                if key == "r":
                    cost["decoded_saved_residual_positions"] += value.size
                if key in ("r", "M", "DM_raw_return", "Hh_true_unsymmetrized", "true_eigh_return_0", "horizontal_gradient"):
                    cost["decoded_explicit_residual_derived_positions"] += value.size
                reads.append({"member": name, "key": key, "bytes": value.nbytes, "raw_sha256": sha,
                    "shape": list(value.shape), "dtype": str(value.dtype), "seconds": seconds})
                if value.dtype != np.dtype("float64") or expected["dtype"] != "float64" or list(value.shape) != expected["shape"] \
                        or value.nbytes != expected["bytes"] or sha != expected["raw_sha256"] or not np.isfinite(value).all():
                    raise ValueError("original_FP64_array_identity")
                saved[key] = value
        loaded.append((endpoint, saved, record["record"]))
    return loaded, previous, previous_return
