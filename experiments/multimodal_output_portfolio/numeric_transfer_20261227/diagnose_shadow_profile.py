"""Read-only R3 F64/F32 shadow diagnostics on the original1078 training rows."""

import argparse
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import platform
import resource
import sys
import time

for _variable in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ[_variable] = "1"

import numpy as np

import numeric_transfer_bound as bounds
import shadow_profile as shadow


SEEDS = (1103, 2207, 3301)
MODELS = ("initial_soft", "joint_moment", "joint_expected_net")
TRAIN_SHA = "912e9076b874cba4bf28ee19c6642eff317d40956fe85c5ef4f965dd9fd835f5"
MODEL_SHA = "fa688d20e359122d236275f44f74b67e4ad4d9846a65c66287c9fcda5ce4c921"
JOINT_PINS = {
    "reverse_array.py": "ff91c627651bc98940ec615bda94137deb87ea07e3e6260d1f9f8ecec1951629",
    "joint_model.py": "49649caa0901b747f260cdb2858c2ac65325b838f01b2c57843de9c434361d91",
    "execution.py": "6d23026c959ac92394038655d6fa605f64765fff2a54c831a74b01e2a0c07af9",
    "train_joint.py": "fa1b1b25960b7b3a95a700b899c1fd2cdebbe83b096871ce9da15a6258eecdaa",
    "PROTOCOL.json": "798b6d4e1b11dc8a128a1157c136cb95a4ba31718a447a741955416a90a41a8b"}


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def array_identity(value):
    value = np.ascontiguousarray(value)
    header = json.dumps({"shape": list(value.shape), "dtype": value.dtype.str}, sort_keys=True).encode()
    return hashlib.sha256(header + b"\0" + value.tobytes()).hexdigest()


def write_json(path, value):
    with Path(path).open("x", encoding="utf-8") as handle:
        json.dump(value, handle, indent=2, sort_keys=True, allow_nan=False)
        handle.write("\n")


def module_from_path(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def own_sources():
    return {name: digest(Path(__file__).with_name(name)) for name in
            ("diagnose_shadow_profile.py", "shadow_profile.py", "numeric_transfer_bound.py")}


def load_case(args, data, seed, name):
    folder = args.collections / ("r3_seed" + str(seed))
    source, result = folder / "r3", folder / "result"
    seal = json.loads((result / "CANDIDATE_SEAL.json").read_text())
    if (result / "FAILED_RUN.json").exists() or seal["seed"] != seed or seal["source_sha256"] != JOINT_PINS:
        raise ValueError("Candidate is failed or has a different source/seed binding")
    for filename, expected in JOINT_PINS.items():
        if digest(source / filename) != expected:
            raise ValueError("Collected joint source identity mismatch: " + filename)
    if seal["training_array_identities"] != {key: array_identity(value) for key, value in data.items()}:
        raise ValueError("Candidate training inputs differ")
    candidate = result / (name + ".npz")
    if set(seal["candidate_files"]) != set(MODELS) or digest(candidate) != seal["candidate_files"][name]:
        raise ValueError("Candidate coefficient identity mismatch")
    with np.load(candidate, allow_pickle=False) as archive:
        parameters = {key: archive[key].copy() for key in archive.files}
    for value in parameters.values():
        value.setflags(write=False)
    parameters32 = {key: value.astype(np.float32) for key, value in parameters.items()}
    for value in parameters32.values():
        value.setflags(write=False)
    law_path = result / (name + "_training_law.npz")
    manifest = json.loads((result / "FILE_MANIFEST.json").read_text())
    if digest(law_path) != manifest[law_path.name]["sha256"]:
        raise ValueError("Archived training law identity mismatch")
    with np.load(law_path, allow_pickle=False) as archive:
        if not np.array_equal(archive["id"], data["id"]):
            raise ValueError("Archived training-law row order changed")
        archived_moments = archive["moment"].copy()
    binding = {"seed": seed, "model": name, "candidate_sha256": digest(candidate),
               "candidate_seal_sha256": digest(result / "CANDIDATE_SEAL.json"),
               "archived_training_law_sha256": digest(law_path),
               "collection_manifest_sha256": digest(result / "FILE_MANIFEST.json"),
               "cast_f32_array_identities": {key: array_identity(value) for key, value in parameters32.items()}}
    return parameters, parameters32, float(seal["margin"]), archived_moments, binding


def qualify(args, data, joint, model):
    parameters, parameters32, margin, archived, binding = load_case(args, data, 1103, "initial_soft")
    profiles = (shadow.f64_profile(parameters, data["x"][:32], margin, joint),
                shadow.f32_profile(parameters32, data["x"][:32], margin, model))
    records = {}
    for profile in profiles:
        leaves = shadow.complete_leaves(profile, data["target"][:32], data["label"][:32])
        errors = {key: 0.0 for key in ("probability", "quality", "moment")}
        for row in range(4):
            p, q, moment = shadow.scalar_leaves(profile, row, data["target"][row], data["label"][row])
            errors["probability"] = max(errors["probability"], float(np.max(abs(p - leaves["probabilities"][row]))))
            errors["quality"] = max(errors["quality"], float(np.max(abs(q - leaves["quality"][row]))))
            errors["moment"] = max(errors["moment"], abs(moment - leaves["moment"][row]))
        if max(errors.values()) > 2e-12:
            raise AssertionError("Independent scalar full-law qualification failed")
        records[profile["raw_dtype"]] = {"maximum_absolute_errors": errors, "enumerated_paths": 1280,
                                          "dtype_ledger": profile["dtype_ledger"],
                                          "normalization": profile["normalization"]}
    f64_leaves = shadow.complete_leaves(profiles[0], data["target"][:32], data["label"][:32])
    difference = float(np.max(abs(f64_leaves["moment"] - archived[:32])))
    if difference > 2e-12:
        raise AssertionError("Normalized F64 initial law does not reproduce the archived initial law")
    receipt = {"schema": "hepta.numeric-transfer.shadow-qualification.v1", "passed": True,
               "profile_batch_rows": 32, "scalar_training_positions": [0, 1, 2, 3],
               "scalar_training_ids": data["id"][:4].tolist(), "candidate_binding": binding,
               "profiles": records, "maximum_F64_normalized_vs_archived_moment_error": difference,
               "source_sha256": own_sources(), "joint_source_sha256": JOINT_PINS,
               "numpy_model_sha256": MODEL_SHA, "training_npz_sha256": TRAIN_SHA,
               "scope": "Array-profile dtype and independent320leaf qualification, not actual single-path/HIA execution"}
    write_json(args.output / "SHADOW_PROFILE_QUALIFICATION.json", receipt)
    return receipt


def run_model(args, data, joint, model, seed, name):
    started = time.monotonic()
    parameters, parameters32, margin, archived, binding = load_case(args, data, seed, name)
    pieces, normalization = [], {dtype: {key: {"raw_sum_error": 0.0, "maximum_normalization_change": 0.0}
                                        for key in shadow.CONDITIONALS} for dtype in ("float64", "float32")}
    dtype_ledger = None
    for begin in range(0, len(data["id"]), 32):
        stop = begin + 32
        f64 = shadow.f64_profile(parameters, data["x"][begin:stop], margin, joint)
        f32 = shadow.f32_profile(parameters32, data["x"][begin:stop], margin, model)
        a = shadow.complete_leaves(f64, data["target"][begin:stop], data["label"][begin:stop])
        b = shadow.complete_leaves(f32, data["target"][begin:stop], data["label"][begin:stop])
        pieces.append(shadow.compare_profiles(f64, f32, a, b))
        dtype_ledger = f32["dtype_ledger"]
        for profile in (f64, f32):
            for conditional in shadow.CONDITIONALS:
                for metric, value in profile["normalization"][conditional].items():
                    normalization[profile["raw_dtype"]][conditional][metric] = max(
                        normalization[profile["raw_dtype"]][conditional][metric], value)
    rows = {key: np.concatenate([part[key] for part in pieces]) for key in pieces[0]}
    ce64, ce32 = (-np.log(rows[key].mean()) / 2.0 for key in ("moment_f64", "moment_f32"))
    global_conditional = rows["conditional_tv"].max(0)
    uniform_path_bound = bounds.hepta_path_tv(*global_conditional)
    fixed_input_mixture_bound = float(rows["branch_path_bound"].mean())
    maximum_quality_bound = float(rows["quality_error_bound"].max())
    observed_input_path_tv = float(rows["path_tv"].mean())
    ranges = {"R1_conservative": [-0.09, 1.0], "R2_R3_registered_dense": [-0.0711, 0.97004]}
    ce_bounds = {}
    for label, (lower, upper) in ranges.items():
        ce_bounds[label] = {"reward_interval": [lower, upper], "reward_span": upper - lower,
            "uniform_all_prefix_bound": bounds.entropic_joint_modulus(uniform_path_bound, maximum_quality_bound, 2.0, upper - lower),
            "fixed_input_mixture_bound": bounds.entropic_joint_modulus(fixed_input_mixture_bound, maximum_quality_bound, 2.0, upper - lower),
            "direct_full_path_TV_bound": bounds.entropic_joint_modulus(observed_input_path_tv, maximum_quality_bound, 2.0, upper - lower)}
        if abs(ce32 - ce64) > ce_bounds[label]["fixed_input_mixture_bound"] + 2e-12:
            raise AssertionError("Root CE transfer check failed")
    archived_error = float(np.max(np.abs(rows["moment_f64"] - archived)))
    if archived_error > 2e-12:
        raise AssertionError("Normalized F64 diagnostic differs materially from archived training law")
    result = {"binding": binding, "rows": len(data["id"]), "batch_rows": 32, "last_batch_rows": 22,
              "leaf_outcomes_per_profile": 320 * len(data["id"]),
              "conditional_nodes_per_profile": dict(zip(shadow.CONDITIONALS, [len(data["id"]) * k for k in (1, 10, 10, 100, 10, 10)])),
              "maximum_conditional_TV": dict(zip(shadow.CONDITIONALS, global_conditional.tolist())),
              "uniform_path_TV_bound": uniform_path_bound, "fixed_input_mixture_path_TV_bound": fixed_input_mixture_bound,
              "actual_input_path_TV": observed_input_path_tv, "maximum_per_input_path_TV": float(rows["path_tv"].max()),
              "maximum_pixel_Linf_error": float(rows["pixel_linf_error"].max()),
              "maximum_quality_error": float(rows["observed_quality_error"].max()),
              "maximum_quality_error_bound": maximum_quality_bound,
              "root_CE_F64": float(ce64), "root_CE_F32_shadow": float(ce32),
              "root_CE_F32_minus_F64": float(ce32 - ce64), "root_CE_bounds": ce_bounds,
              "maximum_F64_vs_archived_moment_error": archived_error,
              "maximum_raw_leaf_mass_error": {dtype: float(np.max(abs(rows["raw_leaf_mass_" + dtype] - 1)))
                                              for dtype in ("f64", "f32")},
              "sampling_normalization": normalization, "F32_dtype_ledger_last_batch": dtype_ledger,
              "wall_seconds": time.monotonic() - started}
    print(json.dumps({"seed": seed, "model": name, "root_CE_difference": float(ce32 - ce64),
                      "maximum_pixel_error": result["maximum_pixel_Linf_error"]}), flush=True)
    return result, rows


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--collections", type=Path, required=True)
    parser.add_argument("--train", type=Path, required=True)
    parser.add_argument("--numpy-model", type=Path, required=True)
    parser.add_argument("--phase", choices=("qualify", "all"), default="all")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=False)
    sources, phase, started = own_sources(), "input_identity", time.monotonic()
    try:
        if digest(args.train) != TRAIN_SHA or digest(args.numpy_model) != MODEL_SHA:
            raise ValueError("Pinned original training/model source identity changed")
        with np.load(args.train, allow_pickle=False) as archive:
            data = {key: archive[key].copy() for key in archive.files}
        if len(data["id"]) != 1078 or len(np.unique(data["id"])) != 1078:
            raise ValueError("Expected every original1078 training row exactly once")
        first_source = args.collections / "r3_seed1103/r3"
        for filename, expected in JOINT_PINS.items():
            if digest(first_source / filename) != expected:
                raise ValueError("Initial collected source identity changed")
        module_from_path("reverse_array", first_source / "reverse_array.py")
        joint = module_from_path("joint_model", first_source / "joint_model.py")
        model = module_from_path("pinned_shadow_numpy", args.numpy_model)
        phase = "initial_profile_qualification"
        qualification = qualify(args, data, joint, model)
        if args.phase == "all":
            records, all_rows = [], []
            for seed in SEEDS:
                for name in MODELS:
                    phase = str(seed) + "/" + name
                    result, rows = run_model(args, data, joint, model, seed, name)
                    records.append(result)
                    all_rows.append(rows)
                    write_json(args.output / ("shadow_" + str(seed) + "_" + name + ".json"), result)
            arrays = {key: np.stack([rows[key] for rows in all_rows]) for key in all_rows[0]}
            np.savez_compressed(args.output / "SHADOW_TRANSFER_ROWS.npz", ids=data["id"],
                                seeds=np.repeat(SEEDS, len(MODELS)), models=np.tile(MODELS, len(SEEDS)), **arrays)
            report = {"schema": "hepta.numeric-transfer.real-r3-shadow.v1", "completed_models": 9,
                      "training_rows_per_model": 1078, "total_profile_leaf_outcomes": 9 * 2 * 1078 * 320,
                      "records": records, "source_sha256": sources, "joint_source_sha256": JOINT_PINS,
                      "training_npz_sha256": TRAIN_SHA, "numpy_model_sha256": MODEL_SHA,
                      "training_array_identities": {key: array_identity(value) for key, value in data.items()},
                      "qualification_sha256": digest(args.output / "SHADOW_PROFILE_QUALIFICATION.json"),
                      "environment": {"python": platform.python_version(), "numpy": np.__version__,
                                      "platform": platform.platform(), "blas_threads": 1},
                      "wall_seconds": time.monotonic() - started,
                      "max_rss_platform_units": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                      "no_candidate_updates": True, "new_evaluation_data_read": False, "HIA_executed": False,
                      "scope": "All original1078 rows/all reachable conditional arrays, fixed batch32 F64 vs F32 shadow with F64 PMF normalization. Binary64 point diagnostics, not outward bounds, unseen-input certificates, or single-vector deployment."}
            write_json(args.output / "SHADOW_TRANSFER_SUMMARY.json", report)
        if own_sources() != sources:
            raise AssertionError("Diagnostic source changed during execution")
        for seed in (SEEDS if args.phase == "all" else (1103,)):
            for name in (MODELS if args.phase == "all" else ("initial_soft",)):
                load_case(args, data, seed, name)
        write_json(args.output / "FILE_MANIFEST.json", {path.name: {"bytes": path.stat().st_size, "sha256": digest(path)}
                   for path in sorted(args.output.iterdir()) if path.is_file()})
    except Exception as error:
        write_json(args.output / "FAILED_RUN.json", {"phase": phase, "error_type": type(error).__name__,
                   "error": str(error), "source_sha256": sources, "new_evaluation_data_read": False})
        raise


if __name__ == "__main__":
    main()
