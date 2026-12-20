"""Verify recovered original cohort calls without reading reference targets."""
import argparse
import hashlib
import json
import math
from collections import Counter
from pathlib import Path


def read(path):
    return json.loads(path.read_text())


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def identity(path):
    raw = path.read_bytes()
    return {"bytes": len(raw), "sha256": sha(raw)}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--artifacts", type=Path, required=True)
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    root, source = args.artifacts, args.source
    manifest = read(root / "ORIGINAL_ARTIFACT_MANIFEST.json")
    for row in manifest["files"]:
        assert identity(root / row["name"]) == {k: row[k] for k in ("bytes", "sha256")}
    source_manifest = read(source / "SOURCE_MANIFEST.json")
    for row in source_manifest["files"]:
        assert identity(source / row["path"]) == {k: row[k] for k in ("bytes", "sha256")}
    inputs, plan = read(root / "INPUTS.json"), read(root / "PLAN.json")
    runtime, output = read(root / "RUN_MANIFEST.json"), read(root / "OUTPUTS.json")
    fixed = read(root / "PREDICTIONS_FIXED_BEFORE_SCORING.json")
    collection = read(root / "COLLECTION_RECEIPT.json")["result"]
    admission = read(root / "SOURCE_ADMISSION.json")
    assert collection["request_id"] == "ndu-independent-text-ec2b-20261219-v1"
    assert collection["intent"]["source_sha256"] == identity(source / "cloud_task.py")["sha256"] == admission["sha256"]
    assert runtime["source_sha256"] == identity(source / "run_cloud.py")["sha256"] == fixed["source_sha256"]
    assert identity(root / "PLAN.json") == identity(source / "PLAN.json")
    assert identity(root / "INPUTS.json") == identity(source / "INPUTS.json")
    assert fixed["outputs_sha256"] == identity(root / "OUTPUTS.json")["sha256"]
    assert collection["state"] == "COLLECTED" and collection["receipts"]["release"]["phase"] == "released"
    assert collection["effects"]["release"]["status"] == "confirmed"
    assert runtime["passed"] is True and output["complete"] is True and fixed["outputs_fixed"] is True
    assert inputs["target_content_included"] is False and output["target_content_received"] is False
    assert fixed["target_content_received"] is False and runtime["target_bytes_received"] == 0
    assert runtime["model_training_calls"] == 0 and runtime["uncertain_physical_call_count"] == 0
    assert len(inputs["packets"]) == runtime["input_count"] == 96
    packets = {p["packet_index"]: p for p in inputs["packets"]}
    assert set(packets) == set(range(96))
    assert Counter(p["experimental_split"] for p in packets.values()) == {"train": 32, "calibration": 32, "sealed_test": 32}
    records, attempts = output["records"], runtime["generation_attempts"]
    assert len(records) == len(attempts) == 192
    expected = {(i, action) for i in range(96) for action in ("initial", "refine")}
    record_map = {(r["packet_index"], r["action"]): r for r in records}
    attempt_map = {(r["packet_index"], r["action"]): r for r in attempts}
    assert set(record_map) == set(attempt_map) == expected
    assert len(record_map) == len(attempt_map) == 192
    for key, record in record_map.items():
        attempt, packet = attempt_map[key], packets[key[0]]
        assert record["experimental_split"] == attempt["experimental_split"] == packet["experimental_split"]
        seed_base = plan["generation"]["initial_seed_base" if key[1] == "initial" else "refinement_seed_base"]
        assert record["seed"] == attempt["seed"] == seed_base + key[0]
        assert record["raw_text_sha256"] == sha(record["raw_text"].encode())
        assert record["output_token_count"] == len(record["output_token_ids"])
        assert 0 <= record["output_token_count"] <= plan["generation"]["max_new_tokens"]
        assert isinstance(record["input_token_count"], int) and record["input_token_count"] > 0
        assert all(attempt[name] is True for name in ("dispatch_intent_recorded", "synchronized_completed", "output_retained"))
        assert record["cuda_event_span_milliseconds"] == attempt["cuda_event_span_milliseconds"]
        assert record["generation_call_wall_seconds"] >= attempt["wall_to_synchronization_seconds"] >= 0
        assert all(math.isfinite(record[name]) and record[name] >= 0 for name in ("generation_call_wall_seconds", "cuda_event_span_milliseconds"))
    counts = {name: sum(a[field] is True for a in attempts) for name, field in (
        ("dispatch_intents", "dispatch_intent_recorded"),
        ("synchronized_completed_calls", "synchronized_completed"),
        ("output_retained_calls", "output_retained"))}
    assert all(runtime[name] == value == 192 for name, value in counts.items())
    assert fixed["model_calls"] == 192 and plan["generation"]["maximum_calls"] == 192
    def costs(rows):
        return {"calls": len(rows), "input_tokens": sum(r["input_token_count"] for r in rows),
                "output_tokens": sum(r["output_token_count"] for r in rows),
                "generation_call_wall_seconds": math.fsum(r["generation_call_wall_seconds"] for r in rows),
                "cuda_event_span_milliseconds": math.fsum(r["cuda_event_span_milliseconds"] for r in rows)}
    result = {"schema": "hepta.ndu.cohort96-original-call-ledger-verification.v1", "passed": True,
              "source_commit": admission["source_commit"], "original_request_id": collection["request_id"],
              "original_adapter_job_id": collection["adapter_job_id"], "records_joined_to_attempts": 192,
              "duplicate_packet_action_pairs": 0, "missing_packet_action_pairs": 0,
              "raw_text_digests_verified": 192, "predeclared_seeds_verified": 192,
              "records_per_split": dict(Counter(r["experimental_split"] for r in records)),
              "attempt_counts": counts, "unknown_calls": runtime["uncertain_physical_call_count"],
              "actual_call_costs": costs(records),
              "by_split": {split: costs([r for r in records if r["experimental_split"] == split]) for split in ("train", "calibration", "sealed_test")},
              "by_action": {action: costs([r for r in records if r["action"] == action]) for action in ("initial", "refine")},
              "runtime_wall_seconds": runtime["wall_seconds"], "runtime_download_seconds": runtime["download_seconds"],
              "runtime_model_load_seconds": runtime["load_seconds"], "peak_cuda_allocated_bytes": runtime["peak_cuda_allocated_bytes"],
              "runtime_released": True, "release_submit_attempts": collection["receipts"]["release"]["release_submit_attempts"],
              "targets_read_by_this_verifier": False, "model_calls_performed_by_this_verifier": 0,
              "quality_metrics_computed": False, "outputs_identity": identity(root / "OUTPUTS.json"),
              "runtime_identity": identity(root / "RUN_MANIFEST.json"), "verifier_identity": identity(Path(__file__))}
    assert not args.out.exists()
    args.out.write_text(json.dumps(result, indent=2, allow_nan=False) + "\n")
    print(json.dumps({k: result[k] for k in ("passed", "records_joined_to_attempts", "unknown_calls", "actual_call_costs", "runtime_released")}))


if __name__ == "__main__":
    main()
