"""Audit already-saved timestamps; this does not execute a training selector/model."""
from collections import defaultdict
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import time
from zoneinfo import ZoneInfo


ROOT = Path(__file__).resolve().parent
PROTOCOL_SHA = "2b684633d327f367776311cefee60883cc96dfe42850c9e7ea3c65541fafa31f"


def main():
    start = time.monotonic()
    cpu_start = time.process_time()
    raw_protocol = (ROOT / "PROTOCOL_FROZEN.json").read_bytes()
    assert hashlib.sha256(raw_protocol).hexdigest() == PROTOCOL_SHA
    protocol = json.loads(raw_protocol)
    inputs = {}
    for pin in protocol["inputs"]:
        raw = (ROOT / pin["path"]).read_bytes()
        assert len(raw) == pin["bytes"]
        assert hashlib.sha256(raw).hexdigest() == pin["sha256"]
        inputs[Path(pin["path"]).name] = raw
    parent = json.loads(inputs["parent_candidate.json"])
    assert parent["candidate_id"] == protocol["fixed_parent_candidate_id"]
    for name in ("train.py", "dataset.py"):
        assert hashlib.sha256(inputs[name]).hexdigest() == parent["source_sha256"][name]
    assert parent["job_window_eligible"] is False
    assert parent["future_window_not_yet_observed_at_completion"] is False
    cutoff = parent["window"]["training_end_ms"]
    assert type(cutoff) is int and cutoff >= 0
    observed = json.loads(inputs["OBSERVED_SAMPLE_INDEX.json"])
    assert len(observed) == protocol["fixed_sample_count"]
    groups = defaultdict(list)
    records = []
    for row in observed:
        anchor, horizon = row["anchor_ms"], row["horizon_sec"]
        assert type(anchor) is int and anchor >= 0
        assert type(horizon) is int and horizon in (300, 900)
        assert anchor > cutoff
        assert anchor + horizon * 1000 > cutoff
        record = {
            "sample_id": row["sample_id"],
            "input_id": row["input_id"],
            "input_file_sha256": row["input_file_sha256"],
            "job_id": row["job_id"],
            "anchor_ms": anchor,
            "horizon_sec": horizon,
            "anchor_after_cutoff_ms": anchor - cutoff,
            "anchor_after_latest_any_parent_row_ms": anchor - (cutoff - 300000),
            "conditional_training_row_exclusion": True,
        }
        records.append(record)
        groups[row["job_id"]].append(anchor)
    assert len({r["sample_id"] for r in observed}) == len(observed)
    zone = ZoneInfo("America/New_York")

    def iso(ms):
        return datetime.fromtimestamp(ms / 1000, timezone.utc).astimezone(zone).isoformat()

    group_summary = [
        {"job_id": job, "rows": len(anchors), "first_anchor_ms": min(anchors),
         "last_anchor_ms": max(anchors), "first_anchor_new_york": iso(min(anchors)),
         "last_anchor_new_york": iso(max(anchors))}
        for job, anchors in sorted(groups.items())
    ]
    result = {
        "schema": "hepta.pocket-parent-temporal-scope.result.v1",
        "status": "CONDITIONAL_SOURCE_BOUND_ROW_EXCLUSION",
        "protocol_sha256": PROTOCOL_SHA,
        "source_byte_hashes_match_parent_manifest": True,
        "source_semantics_review": "STATIC_REVIEW_OF_EXACT_PINNED_SOURCES",
        "parent_candidate_id": parent["candidate_id"],
        "parent_dataset_id": parent["dataset_id"],
        "parent_dataset_id_is_not_asserted_raw_file_sha256": True,
        "parent_dataset_raw_bytes_recovered": False,
        "parent_training_cutoff_ms": cutoff,
        "parent_training_cutoff_new_york": iso(cutoff),
        "latest_possible_any_parent_row_anchor_ms": cutoff - 300000,
        "parent_created_at_new_york": iso(parent["created_at_ms"]),
        "parent_created_before_all_observed_anchors": parent["created_at_ms"] < min(r["anchor_ms"] for r in observed),
        "preserved_job_window_eligible": parent["job_window_eligible"],
        "preserved_future_window_not_yet_observed_at_completion": parent["future_window_not_yet_observed_at_completion"],
        "observed_rows": len(records),
        "all_conditional_training_row_exclusions_pass": True,
        "minimum_anchor_after_cutoff_ms": min(r["anchor_after_cutoff_ms"] for r in records),
        "minimum_anchor_after_latest_any_parent_row_ms": min(r["anchor_after_latest_any_parent_row_ms"] for r in records),
        "groups": group_summary,
        "rows": records,
        "assumptions": protocol["assumptions"],
        "not_established": [
            "original raw dataset recovery or full data lineage",
            "measured attestation of the original runtime execution",
            "nonoverlap with upstream pretrained data or model representations",
            "statistical independence among the 62 observations",
            "freshness to the analyst or any future-market improvement",
            "chronological independence from the later current child checkpoint",
        ],
        "counts": {"input_hash_checks": 4, "source_hash_bindings": 2,
                   "observed_timestamp_comparisons": 124, "new_Actor": 0,
                   "new_model_forward": 0, "new_backward": 0, "new_optimizer": 0,
                   "new_value_DP": 0, "new_weight_edit": 0, "new_samples": 0},
        "CPU_seconds": time.process_time() - cpu_start,
        "wall_seconds": time.monotonic() - start,
    }
    path = ROOT / "RESULT.json"
    raw = (json.dumps(result, sort_keys=True, ensure_ascii=False, indent=2) + "\n").encode()
    with path.open("xb") as stream:
        stream.write(raw)
    print(json.dumps({"result_bytes": len(raw), "result_sha256": hashlib.sha256(raw).hexdigest(),
                      "status": result["status"], "groups": group_summary,
                      "minimum_anchor_after_cutoff_ms": result["minimum_anchor_after_cutoff_ms"],
                      "CPU_seconds": result["CPU_seconds"], "wall_seconds": result["wall_seconds"]}))


if __name__ == "__main__":
    main()
