"""Pin existing JSON descriptors only; never import NumPy or open model arrays."""
import hashlib
import json
import os
from pathlib import Path
import time

ROOT = Path(__file__).resolve().parent
REMOTE = "/home/qian-qi/hepta-cells-ca1a-clock-20261207-audit/v2"
COLLECTION_SHA = "b8b834338e8a9aeed528c448a3cfd366c3ef7d39c04760f267221a246954dbd6"
ROSTER = tuple((seed, f"{model}__{backend}")
    for seed in (930823, 930827) for model in (860201, 860203)
    for backend in ("hcsn", "ordinary_linear"))
PHASES = {
    "curvature": ("curvature_evidence_v1", "functional_K20_reduced_curvature_v1", "functional_K20_reduced_curvature_complete_v1"),
    "qr": ("qr_bound_evidence_v1", "functional_K20_QR_bound_components_v1", "functional_K20_QR_bound_components_complete_v1"),
    "gn": ("gn_bcd_evidence_v1", "functional_K20_GN_BCD_TRAIN_v1", "functional_K20_GN_BCD_TRAIN_complete_v1"),
}
ARRAYS = (
    ("Qa", "curvature", "a_QR_return_0", [994, 26]),
    ("r", "curvature", "r", [3976]),
    ("Fh", "qr", "F_T", [3976, 75]),
    ("Ch", "qr", "QaT_Fh_reshaped", [26, 300]),
    ("Dh", "qr", "Tt_D", [75, 104]),
    ("direction", "direction", "capped_direction", [75]),
    ("target_scale", "initial", "frozen_units__target_scale", [4]),
    ("output_scale", "initial", "frozen_units__output_scale", [4]),
)


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def create(path, raw):
    with path.open("xb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    if path.read_bytes() != raw:
        raise OSError("metadata write/readback differs")


def main():
    started, cpu = time.perf_counter(), time.process_time()
    reads, cache = [], {}

    def read(path):
        if path not in cache:
            raw = path.read_bytes()
            reads.append({"path": str(path.relative_to(ROOT)), "bytes": len(raw), "sha256": digest(raw)})
            cache[path] = (json.loads(raw), reads[-1])
        return cache[path]

    indices, index_pins = {}, {}
    for label, (folder, _, complete) in PHASES.items():
        index, pin = read(ROOT / folder / complete / "INDEX.json")
        indices[label] = {item["name"]: item for item in index["members"]}
        if len(indices[label]) != len(index["members"]):
            raise ValueError("duplicate original archive members")
        index_pins[label] = pin
    collection, collection_pin = read(ROOT / "GN_BCD_COLLECTION.json")
    if collection_pin["sha256"] != COLLECTION_SHA:
        raise ValueError("frozen complete endpoint collection differs")
    endpoints = {(item["seed"], item["model"]): item for item in collection["all_sixteen_endpoints"] if item["method"] == "GN"}
    if set(endpoints) != set(ROSTER):
        raise ValueError("all eight original GN endpoints required")

    def checkpoint(label, point, suffix=""):
        folder, run, _ = PHASES[label]
        relative = Path(run) / "results" / point / suffix
        base = ROOT / folder / relative
        loaded, pins = {}, {}
        for name in ("MANIFEST.json", "INTENT.json", "RECORD.json"):
            value, pin = read(base / name)
            original = indices[label][str(relative / name)]
            if (pin["bytes"], pin["sha256"]) != (original["size"], original["sha256"]):
                raise ValueError("original complete archive metadata pin differs")
            loaded[name], pins[name] = value, pin
        manifest = loaded["MANIFEST.json"]
        for name in ("INTENT.json", "RECORD.json"):
            if manifest["members"][name] != {"sha256": pins[name]["sha256"], "bytes": pins[name]["bytes"]}:
                raise ValueError("journal member differs from original manifest")
        if manifest["intent_sha256"] != pins["INTENT.json"]["sha256"]:
            raise ValueError("journal intent digest differs")
        npz = manifest["members"]["ARRAYS.npz"]
        original_npz = indices[label][str(relative / "ARRAYS.npz")]
        if (npz["bytes"], npz["sha256"]) != (original_npz["size"], original_npz["sha256"]):
            raise ValueError("NPZ metadata differs from complete archive")
        desc = loaded["RECORD.json"]["array_index"]
        by_key = {item["key"]: item for item in desc}
        if len(by_key) != len(desc):
            raise ValueError("duplicate original array keys")
        return {"phase": label, "remote_directory": f"{REMOTE}/{relative}",
            "metadata": pins, "original_intent": loaded["INTENT.json"], "npz": npz,
            "array_index": by_key, "record": loaded["RECORD.json"]["record"]}

    points = []
    for seed, model in ROSTER:
        point = f"{seed}__{model}"
        checks = {"curvature": checkpoint("curvature", point), "qr": checkpoint("qr", point),
            "initial": checkpoint("gn", point, "initial"), "direction": checkpoint("gn", point, "GN/direction")}
        curv, qr, initial, direction = (checks[key] for key in ("curvature", "qr", "initial", "direction"))
        if curv["original_intent"]["original_checkpoint_manifest"] != initial["original_intent"]["original_K20_manifest_sha256"]:
            raise ValueError("original K20 starting point differs")
        if qr["original_intent"]["original_checkpoint_manifest"] != curv["metadata"]["MANIFEST.json"]["sha256"]:
            raise ValueError("QR provenance differs from actual curvature point")
        for left, right in ((qr["array_index"]["fixed_T"], direction["array_index"]["fixed_horizontal_T"]),
            (curv["array_index"]["Qperp"], direction["array_index"]["original_Qperp"]),
            (curv["array_index"]["horizontal_gradient"], direction["array_index"]["original_horizontal_gradient"])):
            if any(left[key] != right[key] for key in ("shape", "dtype", "bytes", "raw_sha256")):
                raise ValueError("fixed original chart or gradient differs")
        selected = []
        for alias, source, key, shape in ARRAYS:
            desc = checks[source]["array_index"][key]
            size = 8
            for dimension in shape:
                size *= dimension
            if desc["shape"] != shape or desc["dtype"] != "float64" or desc["bytes"] != size:
                raise ValueError("frozen selected array schema differs")
            selected.append({"alias": alias, "checkpoint": source, **desc})
        endpoint = endpoints[seed, model]
        if direction["record"]["gradient_dot"] != endpoint["direction"]["gradient_dot"]:
            raise ValueError("original direction summary differs")
        points.append({"seed": seed, "model": model, "point": point,
            "checkpoints": {key: {name: value for name, value in item.items() if name not in ("array_index", "record")}
                for key, item in checks.items()}, "selected_arrays": selected,
            "original_direction": direction["record"], "original_initial": endpoint["initial"], "original_endpoint": endpoint["final"],
            "original_qr_conditional_estimates_NOT_CERTIFIED": qr["record"]["conditional_rho0_estimates"],
            "original_qr_uncertified_components": qr["record"]["uncertified_components"],
            "old_cost_context": {key: endpoint[key] for key in ("raw_cost", "branch_wall_seconds", "branch_CPU_seconds",
                "conditional_inclusive_all_listed_timed_components_seconds", "historical_per_point_curvature_cost",
                "historical_per_point_QR_cost", "new_per_point_initial_cost", "new_per_point_GN_cache_read_cost")}})
    raw_bytes = sum(item["bytes"] for point in points for item in point["selected_arrays"])
    npz_bytes = sum(item["npz"]["bytes"] for point in points for item in point["checkpoints"].values())
    output = {"schema": "hepta.original-GN-protection-direction-plan-inputs.v1", "status": "PLAN_ONLY_NO_ARRAY_EXECUTION",
        "original_numeric_source_commit": collection["numeric_source_commit"], "complete_collection": collection_pin,
        "original_archive_indices": index_pins, "points": points,
        "roster_points": 8, "selected_arrays": 64, "selected_raw_array_bytes": raw_bytes,
        "original_NPZ_files_to_verify_at_execution": 32, "original_NPZ_bytes_to_hash_at_execution": npz_bytes,
        "zero_new": ["fits", "directions", "candidates", "future", "teacher", "QR", "SVD", "linear_solve", "Hessian"],
        "interval_certificate": False, "authority": "UNANCHORED", "adoption": "HOLD", "retention": "NOT_ASSESSED",
        "metadata_reads": reads, "preparation_source_sha256": digest(Path(__file__).read_bytes())}
    if raw_bytes != 8 * 2749624:
        raise ValueError("fixed selected raw byte budget differs")
    raw = (json.dumps(output, ensure_ascii=False, indent=2, allow_nan=False) + "\n").encode()
    path = ROOT / "GN_DIRECTION_PROTECTION_INPUTS.json"
    create(path, raw)
    receipt = {"schema": "hepta.original-GN-protection-direction-plan-preparation.v1",
        "output": {"path": path.name, "bytes": len(raw), "sha256": digest(raw)}, "metadata_reads": len(reads),
        "metadata_bytes_read": sum(item["bytes"] for item in reads), "NPZ_files_opened": 0, "arrays_decoded": 0,
        "fits": 0, "new_directions": 0, "new_candidates": 0, "future": 0,
        "wall_seconds_before_receipt": time.perf_counter() - started, "CPU_seconds_before_receipt": time.process_time() - cpu}
    create(ROOT / "GN_DIRECTION_PROTECTION_PREPARATION.json", (json.dumps(receipt, indent=2) + "\n").encode())
    print(json.dumps(receipt))


if __name__ == "__main__":
    main()
