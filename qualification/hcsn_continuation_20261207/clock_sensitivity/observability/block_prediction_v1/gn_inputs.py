"""Pinned K20 state, original TRAIN labels, and three paid curvature arrays."""
import io
import json
from pathlib import Path
import time

import numpy as np

import curvature_inputs as k20
import gn_direction
import gn_trial
import k20_inputs as original
import qr_bound_inputs as curvature

SPEC_SHA = "d6cd3afa73e7ac08dca91a25b6cef15ae735b45f3e8520b89ef8a66ff832b591"
CACHE_KEYS = ("Hh_reducedGN_unsymmetrized", "horizontal_gradient", "Qperp")
SOURCE_ONLY_KEYS = ("source_sha_bytes", "source_sha_files", "source_sha_seconds",
    "decoded_target_scalar_positions", "decoded_cache_label_derived_positions", "preparation_seconds",
    "preparation_process_seconds", "source_unit_conversion_seconds", "source_unit_conversion_positions",
    "parameter_identity_bytes")


def difference(after, before):
    return {key: after[key] - before[key] for key in after}


def new_cost():
    keys = set(k20.COST_KEYS + original.NUMERIC_COST_KEYS + original.SIDE_COST_KEYS + SOURCE_ONLY_KEYS
        + gn_direction.DIRECTION_COST_KEYS + gn_trial.TRIAL_COST_KEYS)
    return {key: 0 for key in sorted(keys)}


def local_metadata(cost, checks):
    here = Path(__file__).parent
    spec = json.loads(k20.verified(here / "GN_INPUTS.json", SPEC_SHA, cost, checks))
    tables = {name: json.loads(k20.verified(here / name, pin["sha256"], cost, checks, pin["bytes"]))
        for name, pin in spec["pins"].items()}
    roster = [(seed, model) for seed in (930823, 930827) for model in k20.MODELS]
    if [(r["seed"], r["model"]) for r in spec["roster"]] != roster \
            or tuple(spec["GN_selected_curvature_array_keys"]) != CACHE_KEYS \
            or spec["TRAIN_npz_sha256"] != k20.TRAIN_NPZ_SHA or spec["K20_results_sha256"] != k20.K20_SHA:
        raise ValueError("complete_fixed_GN_BCD_source_profile")
    return spec, tables


def load_cache(pins, cost, checks, reads):
    before = dict(cost)
    previous = json.loads(curvature.verified(curvature.ORIGINAL / "results/RESULTS.json", pins["previous_results"], cost, checks))
    complete_return = json.loads(curvature.verified(curvature.ORIGINAL / "stdout", pins["previous_stdout"], cost, checks))
    complete = json.loads(curvature.verified(curvature.COMPLETE, pins["previous_complete"], cost, checks))
    roster = [(seed, model) for seed in (930823, 930827) for model in k20.MODELS]
    if [(r["seed"], r["model"]) for r in pins["rows"]] != roster \
            or [(r["seed"], r["model"]) for r in previous["rows"]] != roster \
            or complete["full_derived_artifact"]["sha256"] != pins["previous_complete_archive_sha256"] \
            or previous["source_commit"] != pins["previous_source_commit"]:
        raise ValueError("complete_paid_curvature_identity")
    setup_cost = difference(cost, before)
    loaded, per_point = {}, {}
    for endpoint, old in zip(pins["rows"], previous["rows"], strict=True):
        point_before = dict(cost)
        name = f"{endpoint['seed']}__{endpoint['model']}"
        if endpoint["relative_directory"] != name:
            raise ValueError("fixed_curvature_directory")
        directory = curvature.ORIGINAL / "results" / name
        manifest = json.loads(curvature.verified(directory / "MANIFEST.json", endpoint["manifest"], cost, checks))
        if manifest["members"] != endpoint["members"] or old["checkpoint"]["manifest_sha256"] != endpoint["manifest"]["sha256"] \
                or set(endpoint["members"]) != {"INTENT.json", "RECORD.json", "ARRAYS.npz"}:
            raise ValueError("same_full_curvature_checkpoint")
        raw = {key: curvature.verified(directory / key, value, cost, checks) for key, value in endpoint["members"].items()}
        record = json.loads(raw["RECORD.json"])
        if record["array_index"] != endpoint["complete_array_index"] or len(record["array_index"]) != 43 \
                or record["record"]["status"] != "OBSERVED_FIXED_ENDPOINT":
            raise ValueError("complete_curvature_descriptors")
        descriptors = {item["key"]: item for item in record["array_index"]}
        arrays = {}
        with np.load(io.BytesIO(raw["ARRAYS.npz"]), allow_pickle=False) as data:
            if len(data.files) != 43 or set(data.files) != set(descriptors):
                raise ValueError("whole_curvature_NPZ_key_roster")
            for key in CACHE_KEYS:
                arrays[key] = k20.array(data, descriptors[key], "paid_curvature/" + name, cost, reads)
                if key != "Qperp":
                    cost["decoded_cache_label_derived_positions"] += arrays[key].size
        loaded[(endpoint["seed"], endpoint["model"])] = arrays
        per_point[name] = difference(cost, point_before)
    return loaded, previous, complete_return, {"shared_GN_cache_setup": setup_cost, "per_point_cache_read": per_point}


def load_all(cost, checks, reads):
    began, cpu = time.perf_counter(), time.process_time()
    if not k20.original_unknown_absent():
        raise RuntimeError("original_UNKNOWN_output_appeared_no_merge")
    before = dict(cost)
    spec, tables = local_metadata(cost, checks)
    metadata_cost = difference(cost, before)
    before = dict(cost)
    points, result, complete_return = k20.load_all(cost, checks, reads)
    labels = tables["GN_TRAIN_LABEL_ACCOUNTING.json"]
    if labels["source_sha256"] != k20.K20_SHA or labels["all_seed_original_coordinate_positions"] != 2048:
        raise ValueError("same_original_target_read_receipts")
    label_rows = [r["original_array_read_receipt"] for r in labels["records"]]
    if [r["key"] for r in label_rows] != ["930823__target_10", "930827__target_10"]:
        raise ValueError("exact_two_seed_target_roster")
    targets = {}
    with np.load(k20.TRAIN / "TRAIN.npz", allow_pickle=False) as data:
        for desc in label_rows:
            value = k20.array(data, desc, "original_TRAIN_target", cost, reads)
            if value.shape != (64, 4, 4):
                raise ValueError("original_target_shape_without_dt_axis")
            targets[int(desc["key"].split("__", 1)[0])] = value
            cost["decoded_target_scalar_positions"] += value.size
    common_read_cost = difference(cost, before)
    before = dict(cost)
    cache_began, cache_cpu = time.perf_counter(), time.process_time()
    caches, curvature_result, curvature_return, cache_breakdown = load_cache(tables["QR_BOUND_ENDPOINTS.json"], cost, checks, reads)
    cache_seconds, cache_process = time.perf_counter() - cache_began, time.process_time() - cache_cpu
    cache_read_cost = difference(cost, before)
    originals = {(r["seed"], r["model"]): r for r in result["rows"]}
    loaded = []
    for endpoint, native, values in points:
        identity = (endpoint["seed"], endpoint["model"])
        old = originals[identity]
        if old["status"] != "COMPLETED_FIXED_17_CYCLES" or old["final_checkpoint"]["manifest_sha256"] != endpoint["manifest_sha256"]:
            raise ValueError("same_completed_K20_final_point")
        loaded.append({"endpoint": endpoint, "native": native, "target": targets[identity[0]],
            "original_arrays": values, "cache": caches[identity], "original_result": old})
    cost["preparation_seconds"] += time.perf_counter() - began
    cost["preparation_process_seconds"] += time.process_time() - cpu
    return loaded, {"spec": spec, "source_metadata": tables, "K20_results": result,
        "K20_complete_return": complete_return, "curvature_results": curvature_result,
        "curvature_complete_return": curvature_return, "metadata_cost": metadata_cost,
        "common_read_cost": common_read_cost, "GN_only_cache_read_cost": cache_read_cost,
        "GN_only_cache_read_seconds": cache_seconds, "GN_only_cache_read_process_seconds": cache_process,
        "GN_only_cache_read_breakdown": cache_breakdown}
