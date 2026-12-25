"""Verify and map already produced partial evidence; no model or solver calls."""

import argparse
import hashlib
import json
from pathlib import Path
import shutil
import tarfile


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def read(path):
    return json.loads(path.read_bytes())


def write(path, value):
    with path.open("xb") as out:
        out.write(json.dumps(value, sort_keys=True, indent=2, allow_nan=False).encode() + b"\n")


def main(root, destination):
    archive = root / "CLOUD_EVIDENCE.tar.xz"
    raw = archive.read_bytes()
    if len(raw) != 78808 or sha(raw) != "0eea66f83440f63f3838f5dc48521782b5c1022b062ea9ce3f78bf6a7212539d":
        raise ValueError("unexpected immutable original cloud evidence")
    evidence = root / "cloud_evidence"
    manifest = read(evidence / "EVIDENCE_MANIFEST.json")
    with tarfile.open(archive, "r:xz") as tf:
        members = tf.getmembers()
        if len({item.name for item in members}) != len(members):
            raise ValueError("duplicate archive member")
        expected = {item["path"] for item in manifest["files"]} | {"EVIDENCE_MANIFEST.json"}
        if expected != {item.name for item in members} or not all(item.isfile() for item in members):
            raise ValueError("unexpected archive members")
        for item in manifest["files"]:
            content = tf.extractfile(item["path"]).read()
            if len(content) != item["bytes"] or sha(content) != item["sha256"]:
                raise ValueError("archive hash mismatch: " + item["path"])
            if content != (evidence / item["path"]).read_bytes():
                raise ValueError("local extraction mismatch: " + item["path"])
    inputs = read(evidence / "INPUT_MANIFEST.json")
    for item in inputs["files"]:
        content = (root / "payload" / item["path"]).read_bytes()
        if sha(content) != item["sha256"] or len(content) != item["bytes"]:
            raise ValueError("original frozen input changed: " + item["path"])
        if content != (evidence / item["path"]).read_bytes():
            raise ValueError("remote input changed: " + item["path"])

    destination.mkdir(exist_ok=False)
    shutil.copyfile(archive, destination / "ORIGINAL_CLOUD_EVIDENCE.tar.xz")
    epoch = read(evidence / "outputs/EPOCH.json")
    process = read(evidence / "PROCESS_RESULT.json")
    cases = {name: read(evidence / "outputs" / name / "CASE.json") for name in ("episode-0", "episode-1")}
    baseline = read(evidence / "outputs/baseline/observe-0.json")
    rows = sorted([row for case in cases.values() for row in case["rows"]],
                  key=lambda row: (row["step"], row["episode_id"]))
    proposals = {name + "_local_propose": case["candidate"] for name, case in cases.items()}
    partial = {
        "schema": "hepta-streaming-ridge-fp64-cases-v1", "feature_names": epoch["feature_names"],
        "ridge_bits_hex": epoch["ridge_bits_hex"], "rows": rows, "proposals": proposals,
        "completion_status": "partial-original-producer-failed-before-merge",
        "common_reference": "four actual rows returned by the two independently reset partition processes",
        "candidate_scope": "each local proposal was fitted to its own two rows; neither is a complete-data optimizer",
        "missing_proposals": ["baseline_propose", "merged_normal_solve"],
        "original_epoch_digest": epoch["digest"], "unit_fixture_only": True,
        "source_authentication_claimed": False, "new_task_episodes": 0,
        "adaptation_model_calls": 0, "adaptation_solver_calls": 0,
    }
    write(destination / "FLOAT64_PARTIAL_CASES.json", partial)
    write(destination / "BASELINE_PARTIAL_OBSERVE0.json", baseline)
    asymmetry = []
    bits = baseline["gram"]["bits"]
    for i in range(8):
        for j in range(i + 1, 8):
            a, b = bits[i * 8 + j], bits[j * 8 + i]
            if a != b:
                asymmetry.append({"indices": [i, j], "ij_bits_hex": f"{a:016x}",
                                  "ji_bits_hex": f"{b:016x}", "same_sign": a >> 63 == b >> 63,
                                  "adjacent_representations": abs(a - b)})
    shared_rows = []
    partition = {row["row_id"]: row for row in rows}
    for row in baseline["rows"]:
        other = partition[row["row_id"]]
        shared_rows.append({"row_id": row["row_id"], "feature_bits_equal": row["features_bits_hex"] == other["features_bits_hex"],
                            "differing_feature_indices": [i for i, (a, b) in enumerate(zip(row["features_bits_hex"], other["features_bits_hex"], strict=True)) if a != b]})
    costs = {}
    for name in ("baseline", "episode-0", "episode-1"):
        journal = [json.loads(line) for line in (evidence / "outputs" / name / "cost.jsonl").read_text().splitlines()]
        reserves = [item for item in journal if item["kind"] == "reserve"]
        settles = [item for item in journal if item["kind"] == "settle"]
        if len(reserves) != len(settles) or any(item["status"] != "completed" for item in settles):
            raise ValueError("unexpected cost operation state")
        charge = {key: sum(item["charge"][key] for item in reserves) for key in reserves[0]["charge"]}
        costs[name] = {"charge": charge, "observe_calls": sum(item["name"] == "stream_observation" for item in reserves),
                       "propose_calls": sum(item["name"] == "closed_form_readout" for item in reserves),
                       "settled_operation_wall_seconds": settles[-1]["cumulative_wall_seconds"],
                       "process": read(evidence / "outputs" / (name + ".process.json")),
                       "snapshot_failure_is_after_settled_observe": name == "baseline"}
    receipt = {
        "schema": "hepta.original-hcsn-failure-review.v1", "scientific_experiment_passed": False,
        "experiment_exit_code": process["experiment_exit_code"], "transport_success_is_not_experiment_success": True,
        "original_source_unchanged": True, "verified_archive": {"bytes": len(raw), "sha256": sha(raw)},
        "verified_archive_logical_files": len(manifest["files"]), "verified_frozen_input_files": len(inputs["files"]),
        "runtime": epoch["runtime"], "epoch_digest": epoch["digest"],
        "failure_stage": "baseline snapshot after first batch2 observe",
        "failure_message": "invalid ridge sufficient-statistic matrix", "gram_asymmetry": asymmetry,
        "baseline_partial_vs_partition_features": shared_rows, "costs": costs,
        "actual_forward_examples": sum(case["charge"]["forward_examples"] for case in costs.values()),
        "actual_observe_calls": sum(case["observe_calls"] for case in costs.values()),
        "actual_propose_calls": sum(case["propose_calls"] for case in costs.values()),
        "actual_merge_solves": 0, "actual_duplicate_rejection_attempts": 0, "actual_epoch_rejection_attempts": 0,
        "original_unique_unit_rows": 4, "new_task_episodes": 0, "new_backward_calls": 0,
        "cloud_inner_elapsed_seconds": process["elapsed_seconds"],
        "earlier_desktop_import_attempt": {"job_id": "1a25e89ce7c-10ced-14fd", "exit_code": 1,
                                           "observe_calls": 0, "propose_calls": 0, "reason": "torch unavailable before modules loaded"},
        "source_authentication_qualified": False, "partition_aggregation_qualified": False,
    }
    write(destination / "FAILURE_REVIEW.json", receipt)
    mapping = {"schema": "hepta.original-hcsn-partial-bits-map.v1",
               "source_archive_sha256": sha(raw), "rows": [{"row_id": row["row_id"],
                 "source": "outputs/episode-" + row["episode_id"].rsplit("-", 1)[-1] + "/CASE.json", "source_field": "rows"} for row in rows],
               "proposals": {name + "_local_propose": {"source": "outputs/" + name + "/CASE.json", "source_field": "candidate"} for name in cases},
               "derived_files": [{"path": path.name, "bytes": path.stat().st_size, "sha256": sha(path.read_bytes())}
                                 for path in sorted(destination.iterdir()) if path.is_file() and path.suffix == ".json"],
               "model_calls": 0, "solver_calls": 0, "missing_candidates_not_reconstructed": True}
    write(destination / "PARTIAL_BITS_MAP.json", mapping)
    print(json.dumps({"destination": str(destination), "files": mapping["derived_files"],
                      "forward_examples": receipt["actual_forward_examples"], "observe_calls": receipt["actual_observe_calls"],
                      "propose_calls": receipt["actual_propose_calls"], "asymmetry": asymmetry}, sort_keys=True))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", required=True, type=Path)
    parser.add_argument("--destination", required=True, type=Path)
    args = parser.parse_args()
    main(args.root, args.destination)
