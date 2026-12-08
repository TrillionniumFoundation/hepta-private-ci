"""Pinned inputs and accounting for a new K3-to-K20 TRAIN continuation."""
import hashlib
import importlib.util
import json
from pathlib import Path
import time

import numpy as np

BASE = Path("/home/qian-qi/hepta-cells-ca1a-clock-20261207-audit/v2")
TRAIN = BASE / "observability_train_controlled_v2/results"
ORIGINAL = BASE / "functional_block_K3_TRAIN_v1/results/ALL_PARAMETERS_AND_RESIDUALS.npz"
RECOVERED = BASE / "functional_block_K3_metadata_recovery_v1/results/RECOVERED_RESULTS.json"
GRADIENT = BASE / "functional_block_K3_final_gradient_v1/results/RESULTS.json"
PINS = {
    str(TRAIN / "MANIFEST.json"): "95588bed00dcd3b54ec8bb4a9832e85a068cc4e7a22c76bc3093023d51d1c37e",
    str(ORIGINAL): "3a84c35e67d0441bed3a209701056c4dee833c8462db5de70809fb06f1c569d9",
    str(RECOVERED): "c743d06679b9032f60f3ca519997b5170ae494d0351f5b10a0a5ba129b5da585",
    str(GRADIENT): "5ce5513b95b55eab288cf294ae7f3e17ffb9f6961e681f71d9e71da4938ba893",
}
MODELS = ("860201__hcsn", "860201__ordinary_linear", "860203__hcsn", "860203__ordinary_linear")
MODEL_KEYS = ("basis", "heads", "slow")
EVAL_KEYS = ("coefficients", "slow_head", "prediction_q", "data_residual_q", "mesh_prediction_q", "penalty_parameters")
NUMERIC_COST_KEYS = (
    "attempted_solves", "attempted_A", "attempted_B", "completed_solves", "lstsq_invocations",
    "solver_rhs_label_equations", "solver_residual_label_terms", "design_identity_label_terms",
    "objective_evaluations", "objective_label_residual_terms", "objective_prediction_scalar_multiplies",
    "product_scalar_multiplies", "attempted_rank_svd", "attempted_qr", "accepted_A", "accepted_B",
    "rejected_increasing_proposals", "numeric_stops", "retained_array_bytes", "design_seconds", "lstsq_seconds",
    "solve_total_seconds", "rank_svd_seconds", "qr_seconds", "objective_seconds", "product_seconds",
    "retained_array_seconds", "raw_capture_bytes", "raw_capture_seconds")
SIDE_COST_KEYS = ("input_sha_bytes", "input_sha_checks", "input_sha_seconds", "decoded_arrays", "decoded_bytes",
    "decode_seconds", "journal_bytes_written", "journal_files_written", "journal_write_seconds",
    "journal_encode_seconds", "journal_raw_array_bytes", "journal_readback_bytes", "journal_readback_files",
    "journal_readback_seconds", "journal_completed_checkpoints")


def module(name, filename):
    spec = importlib.util.spec_from_file_location(name, Path(__file__).with_name(filename))
    loaded = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(loaded)
    return loaded


def new_cost():
    return {key: 0 for key in NUMERIC_COST_KEYS + SIDE_COST_KEYS}


def check_sources(cost):
    began = time.perf_counter()
    pins = dict(PINS)
    for member, sha in json.loads((TRAIN / "MANIFEST.json").read_text()).items():
        path = TRAIN / member
        if not path.resolve().is_relative_to(TRAIN.resolve()):
            raise ValueError("TRAIN_manifest_member_path")
        pins[str(path)] = sha
    for name, expected in pins.items():
        raw = Path(name).read_bytes()
        cost["input_sha_bytes"] += len(raw)
        cost["input_sha_checks"] += 1
        if hashlib.sha256(raw).hexdigest() != expected:
            raise ValueError("immutable_complete_K20_inputs")
    if (BASE / "observability_train_v1").exists():
        raise RuntimeError("original_unknown_artifact_appeared")
    cost["input_sha_seconds"] += time.perf_counter() - began


def read_array(data, archive, key, cost, reads):
    began = time.perf_counter()
    value = data[key]
    if value.dtype != np.dtype("float64") or not np.isfinite(value).all():
        raise ValueError("finite_original_FP64")
    elapsed = time.perf_counter() - began
    reads.append({"archive": archive, "key": key, "shape": list(value.shape), "dtype": str(value.dtype),
        "bytes": value.nbytes, "raw_sha256": hashlib.sha256(value.tobytes()).hexdigest(), "seconds": elapsed})
    cost["decoded_arrays"] += 1
    cost["decoded_bytes"] += value.nbytes
    cost["decode_seconds"] += elapsed
    return value


def initial(data, prefix, cost, reads):
    def read(tag, key):
        return read_array(data, "K3_original", prefix + "__" + tag + "__" + key, cost, reads)

    model = {key: read("final", key) for key in MODEL_KEYS}
    saved = {key: read("final", key) for key in EVAL_KEYS}
    units = {key: read("frozen_units", key) for key in ("channel", "full_scale", "target_scale", "output_scale")}
    stationarity = read("step6_A_solver", "stationarity")
    return model, saved, units, stationarity


def retain(target, tag, values, cost):
    began = time.perf_counter()
    for key, value in values.items():
        target[tag + "__" + key] = value.copy()
        cost["retained_array_bytes"] += value.nbytes
    cost["retained_array_seconds"] += time.perf_counter() - began


def compare(left, right, label):
    error = float(np.max(np.abs(np.asarray(left) - np.asarray(right))))
    if error > 2e-10 * (1 + float(np.max(np.abs(right)))) or not np.isfinite(error):
        raise ArithmeticError(label)
    return error
