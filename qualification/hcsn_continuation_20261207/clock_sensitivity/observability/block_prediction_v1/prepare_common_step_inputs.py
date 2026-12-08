"""Freeze exact previously sealed common directions using metadata only."""
import hashlib
import json
from pathlib import Path
import time

HERE = Path(__file__).resolve().parent
EVIDENCE = HERE / "common_protection_evidence_v1"
REMOTE = Path("/home/qian-qi/hepta-cells-ca1a-clock-20261207-audit/v2")
COMMON = "functional_K20_common_protection_v1/"
COMPLETE = "functional_K20_common_protection_complete_v1/"
KEYS = {"mapped_direction": [28, 3], "six_original_unit_directional_dots": [6], "raw_machine_dot_guards": [6]}


def main():
    began, cpu, reads = time.perf_counter(), time.process_time(), []

    def read(path, expected=None):
        raw = path.read_bytes()
        pin = {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}
        if expected is not None and pin["sha256"] != expected:
            raise ValueError("exact original metadata identity")
        reads.append({"path": str(path.relative_to(HERE)), **pin})
        return json.loads(raw), pin

    old, old_pin = read(HERE / "JOINT_STEP_INPUTS.json", "e47076116b667ca85c5d675cf7324ebd7ce2d9d8a41b8553fccba53bc2d032c5")
    index, index_pin = read(EVIDENCE / COMPLETE / "INDEX.json", "dcb72c5bfad121e2245579fcb8397eaa85414f263254c01d9e7806b592ec6930")
    members = {item["name"]: item for item in index["members"]}
    result, result_pin = read(EVIDENCE / COMMON / "results/RESULTS.json", members[COMMON + "results/RESULTS.json"]["sha256"])
    scalar_data, _ = read(EVIDENCE / COMPLETE / "SELECTED_ORIGINAL_SCALARS.json", members[COMPLETE + "SELECTED_ORIGINAL_SCALARS.json"]["sha256"])
    if [p["point"] for p in old["points"]] != [r["point"] for r in result["rows"]] or \
            result["source_commit"] != "bc019867839a0b7a8bba386a7160369a8f197312" or not result["original_UNKNOWN_output_absent_after"]:
        raise ValueError("same complete original eight points and unquarantined source")
    points = []
    for old_point, row, scalar in zip(old["points"], result["rows"], scalar_data["points"], strict=True):
        if scalar["point"] != row["point"] or row["status"] != "APPROXIMATE_COMMON_DESCENT_PROPOSAL" or \
                row["completed_support_masks"] != list(range(1, 64)):
            raise ValueError("all original supports completed before direction selection")
        relative = COMMON + "results/" + row["point"] + "/final_direction/"
        metadata, loaded = {}, {}
        for name in ("INTENT.json", "RECORD.json", "MANIFEST.json", "POST.json"):
            loaded[name], metadata[name] = read(EVIDENCE / relative / name, members[relative + name]["sha256"])
            if metadata[name]["bytes"] != members[relative + name]["size"]:
                raise ValueError("complete indexed original metadata size")
        record, manifest = loaded["RECORD.json"], loaded["MANIFEST.json"]
        descriptors = {item["key"]: item for item in record["array_index"]}
        selected = [descriptors[key] for key in KEYS]
        if any(item["shape"] != KEYS[item["key"]] or item["dtype"] != "float64" for item in selected):
            raise ValueError("fixed original mapped direction and scalar arrays")
        point = {"point": row["point"], "remote_directory": str(REMOTE / relative), "metadata": metadata,
            "npz": manifest["members"]["ARRAYS.npz"], "original_intent": loaded["INTENT.json"],
            "original_final_post": row["checkpoints"][-1], "selected_arrays": selected,
            "common_gradient_dot": scalar["original_small_arrays"]["final_direction"]["six_original_unit_directional_dots"]["original_values"][0],
            "old_GN_gradient_dot_historical_only": old_point["original_gradient_dot"],
            "selected_support_mask": record["record"]["selected_mask"]}
        if point["npz"] != {"bytes": members[relative + "ARRAYS.npz"]["size"], "sha256": members[relative + "ARRAYS.npz"]["sha256"]}:
            raise ValueError("full original NPZ archive identity")
        points.append(point)
    count = old["selected_array_count"] + sum(len(point["selected_arrays"]) for point in points)
    size = old["selected_raw_bytes"] + sum(item["bytes"] for point in points for item in point["selected_arrays"])
    npz_bytes = old["complete_npz_bytes"] + sum(point["npz"]["bytes"] for point in points)
    plan = {"schema": "hepta.sealed-common-direction-joint-finite-step-inputs.v1", "points": points,
        "old_exact_base_inputs": old_pin, "common_source_commit": result["source_commit"],
        "common_source_manifest_sha256": result["source_manifest_sha256"],
        "common_archive_index": {**index_pin, "remote_path": str(REMOTE / COMPLETE / "INDEX.json")},
        "common_results": {**result_pin, "remote_path": str(REMOTE / COMMON / "results/RESULTS.json")},
        "complete_npz_count": 25, "complete_npz_bytes": npz_bytes,
        "decoded_array_count": count, "decoded_raw_bytes": size,
        "original_GN_arrays_read_only_as_inherited_identity_control_not_trial_direction": True,
        "alphas": [0.5, 0.25, 0.125, 0.0625, 0.03125], "old_named_predictive_fits": 832,
        "old_block_fits": 424, "prior_common_KKT_solves": 504, "new_fit_limit": 40,
        "new_direction_gradient_curvature_future_science_N": 0}
    raw = (json.dumps(plan, indent=2, allow_nan=False) + "\n").encode()
    with (HERE / "COMMON_STEP_INPUTS.json").open("xb") as stream:
        stream.write(raw)
    receipt = {"schema": "hepta.common-step-metadata-only-freeze.v1", "source_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "output_bytes": len(raw), "output_sha256": hashlib.sha256(raw).hexdigest(), "metadata_reads": reads,
        "metadata_read_bytes": sum(item["bytes"] for item in reads), "new_NPZ_opened": 0, "new_arrays_decoded": 0,
        "new_fits_directions_future": 0, "complete_npz_bytes": npz_bytes, "decoded_arrays": count, "decoded_raw_bytes": size,
        "wall_seconds": time.perf_counter() - began, "CPU_seconds": time.process_time() - cpu}
    with (HERE / "COMMON_STEP_INPUTS_PREPARATION.json").open("x") as stream:
        json.dump(receipt, stream, indent=2)
        stream.write("\n")
    print(json.dumps({key: value for key, value in receipt.items() if key != "metadata_reads"}))


if __name__ == "__main__":
    main()
