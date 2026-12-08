"""Seal existing JSON identities only; never import NumPy or open an NPZ."""
import hashlib
import json
from pathlib import Path
import time

HERE = Path(__file__).parent
REMOTE = Path("/home/qian-qi/hepta-cells-ca1a-clock-20261207-audit/v2")
ROSTER = tuple(f"{seed}__{model}__{backend}" for seed in (930823, 930827)
    for model in (860201, 860203) for backend in ("hcsn", "ordinary_linear"))
INITIAL_KEYS = ("original_model__basis", "original_model__heads", "original_model__slow",
    "frozen_units__channel", "frozen_units__full_scale", "frozen_units__target_scale",
    "frozen_units__output_scale", "initial__coefficients", "initial__slow_head",
    "initial__prediction_q", "initial__data_residual_q", "initial__mesh_prediction_q",
    "initial__penalty_parameters")
PINS = {
    "GN_DIRECTION_PROTECTION_INPUTS.json": "d17a35a109ba0846d2c2afddee20a3210061d426117533a2203d9d30ef20cc6d",
    "CURVATURE_ENDPOINTS.json": "f7c98da2540f4f6e915116b51e13743e355f8ab293886500910ffbcdfef165cc",
    "GN_TRAIN_LABEL_ACCOUNTING.json": "d97bb7ec36637c241380f86dc317a023004563db1683f6bf1b59d2d0cc9f5e70",
}


def main():
    began, cpu = time.perf_counter(), time.process_time()
    reads = []

    def read(path, expected=None):
        raw = path.read_bytes()
        sha = hashlib.sha256(raw).hexdigest()
        if expected is not None and sha != expected:
            raise ValueError("original JSON identity differs: " + str(path))
        pin = {"path": str(path.relative_to(HERE.parent)), "bytes": len(raw), "sha256": sha}
        reads.append(pin)
        return json.loads(raw), pin

    metadata = {name: read(HERE / name, sha)[0] for name, sha in PINS.items()}
    previous = metadata["GN_DIRECTION_PROTECTION_INPUTS.json"]
    if tuple(p["point"] for p in previous["points"]) != ROSTER:
        raise ValueError("fixed original eight-point roster")
    archive_pin = previous["original_archive_indices"]["gn"]
    archive, _ = read(HERE / archive_pin["path"], archive_pin["sha256"])
    members = {m["name"]: m for m in archive["members"]}
    if len(members) != len(archive["members"]):
        raise ValueError("duplicate original archive member")
    train_local = HERE.parent / "evidence_complete_v1/small/observability_train_controlled_v2/results"
    train_manifest, train_manifest_pin = read(train_local / "MANIFEST.json",
        "95588bed00dcd3b54ec8bb4a9832e85a068cc4e7a22c76bc3093023d51d1c37e")
    train_results, train_results_pin = read(train_local / "RESULTS.json", train_manifest["RESULTS.json"])
    old_results_rel = "functional_K20_GN_BCD_TRAIN_v1/results/RESULTS.json"
    old_results, old_results_pin = read(HERE / "gn_bcd_evidence_v1" / old_results_rel,
        members[old_results_rel]["sha256"])
    train_path = REMOTE / "observability_train_controlled_v2/results/TRAIN.npz"
    prior_train = [r for r in old_results["input_checks"] if r["path"] == str(train_path)]
    if not prior_train or any(r["sha256"] != train_manifest["TRAIN.npz"] for r in prior_train):
        raise ValueError("original TRAIN complete byte receipt")
    native = {f"{r['seed']}__{r['model']}": r["TRAIN_native_arrays"]
        for r in metadata["CURVATURE_ENDPOINTS.json"]["rows"]}
    targets = [r["original_array_read_receipt"] for r in metadata["GN_TRAIN_LABEL_ACCOUNTING.json"]["records"]]
    points = []
    for old in previous["points"]:
        point = {"point": old["point"], "seed": old["seed"], "model": old["model"],
            "checkpoints": {}, "selected_arrays": [], "native_arrays": native[old["point"]],
            "original_initial": old["original_initial"],
            "original_gradient_dot": old["original_direction"]["gradient_dot"],
            "original_alpha_one_historical_only": old["original_endpoint"],
            "original_K20_manifest_sha256": old["checkpoints"]["initial"]["original_intent"]["original_K20_manifest_sha256"]}
        for label, selected_keys in (("initial", INITIAL_KEYS), ("direction", ("mapped_direction",))):
            checkpoint = old["checkpoints"][label]
            loaded = {}
            for name, pin in checkpoint["metadata"].items():
                relative = str(Path(checkpoint["remote_directory"]).relative_to(REMOTE) / name)
                if (pin["bytes"], pin["sha256"]) != (members[relative]["size"], members[relative]["sha256"]):
                    raise ValueError("complete archive metadata binding")
                loaded[name], _ = read(HERE / pin["path"], pin["sha256"])
            manifest, record = loaded["MANIFEST.json"], loaded["RECORD.json"]
            if manifest["members"]["ARRAYS.npz"] != checkpoint["npz"] or \
                    manifest["intent_sha256"] != checkpoint["metadata"]["INTENT.json"]["sha256"]:
                raise ValueError("original journal chain")
            descriptors = {d["key"]: d for d in record["array_index"]}
            if len(descriptors) != len(record["array_index"]):
                raise ValueError("duplicate original array descriptor")
            for key in selected_keys:
                point["selected_arrays"].append({"checkpoint": label, **descriptors[key]})
            point["checkpoints"][label] = checkpoint
        points.append(point)
    selected = targets + [d for p in points for d in p["selected_arrays"] + p["native_arrays"]]
    if len(selected) != 130 or sum(d["bytes"] for d in selected) != 7899520:
        raise ValueError("fixed complete selected array count and raw byte budget")
    complete_npz_bytes = prior_train[0]["bytes"] + sum(
        c["npz"]["bytes"] for p in points for c in p["checkpoints"].values())
    plan = {"schema": "hepta.original-GN-joint-finite-step-inputs.v1",
        "status": "METADATA_ONLY_NO_NEW_NUMERICAL_EXECUTION", "points": points,
        "alphas": [0.5, 0.25, 0.125, 0.0625, 0.03125],
        "original_gn_archive_index": {**archive_pin, "remote_path": str(REMOTE / Path(archive_pin["path"]).parts[-2] / "INDEX.json")},
        "original_gn_results": {**old_results_pin, "remote_path": str(REMOTE / old_results_rel)},
        "train": {"remote_directory": str(train_path.parent),
            "metadata": {"MANIFEST.json": train_manifest_pin, "RESULTS.json": train_results_pin},
            "npz": {"bytes": prior_train[0]["bytes"], "sha256": train_manifest["TRAIN.npz"]},
            "complete_array_count": train_results["array_count"], "selected_targets": targets,
            "whole_zip_roster_binding": "Complete immutable NPZ SHA binds all names; record all 125 unique member names, decode only 18 selected arrays."},
        "selected_array_count": len(selected), "selected_raw_bytes": sum(d["bytes"] for d in selected),
        "complete_npz_count": 17, "complete_npz_bytes": complete_npz_bytes,
        "original_target_scalar_positions": 2048, "new_future_arrays": 0,
        "no_new_direction_or_fit_in_preparation": True, "metadata_reads": reads}
    raw = (json.dumps(plan, indent=2, allow_nan=False) + "\n").encode()
    with (HERE / "JOINT_STEP_INPUTS.json").open("xb") as stream:
        stream.write(raw)
    receipt = {"source": Path(__file__).name, "source_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "output_bytes": len(raw), "output_sha256": hashlib.sha256(raw).hexdigest(),
        "metadata_read_files": len(reads), "metadata_read_bytes": sum(r["bytes"] for r in reads),
        "selected_raw_bytes": plan["selected_raw_bytes"], "complete_npz_bytes": complete_npz_bytes,
        "new_NPZ_opened": 0, "new_numeric_arrays_decoded": 0, "new_fits": 0,
        "wall_seconds": time.perf_counter() - began, "CPU_seconds": time.process_time() - cpu}
    with (HERE / "JOINT_STEP_INPUTS_PREPARATION.json").open("x") as stream:
        json.dump(receipt, stream, indent=2, allow_nan=False)
        stream.write("\n")
    print(json.dumps(receipt, allow_nan=False))


if __name__ == "__main__":
    main()
