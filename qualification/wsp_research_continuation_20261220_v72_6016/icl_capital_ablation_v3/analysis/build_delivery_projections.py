"""Make small delivery projections from already audited V3 bytes; no model calls."""
from pathlib import Path
import csv
import hashlib
import io
import json
import os
import zipfile

ROOT = Path(__file__).resolve().parents[1]


def read(rel):
    return json.loads((ROOT / rel).read_bytes())


def pin(rel):
    body = (ROOT / rel).read_bytes()
    return {"path": rel, "bytes": len(body), "sha256": hashlib.sha256(body).hexdigest()}


def create(rel, value):
    raw = value if isinstance(value, bytes) else (json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False) + "\n").encode()
    dest = ROOT / rel
    dest.parent.mkdir(parents=True, exist_ok=True)
    with dest.open("xb") as f:
        f.write(raw)
        f.flush()
        os.fsync(f.fileno())
    return pin(rel)


def main():
    audit = read("actual_v3/analysis/review_v2/INDEPENDENT_REVIEW_RESULT.json")
    assert audit["passed"] is True
    assert all(audit[k] == 0 for k in ("new_model_forwards", "new_backward_calls", "new_optimizer_steps", "new_tokenizer_calls", "network_calls"))
    costs = read("actual_v3/artifacts/COSTS.json")
    train = [json.loads(x) for x in (ROOT / "actual_v3/artifacts/TRAINING.jsonl").read_bytes().splitlines()]
    arms = [f"subset_{i:03b}" for i in range(8)] + ["adam32_lr001"]
    formats = ["train", "qa", "arrow", "word_answer"]
    lookup = {(x["condition"], x["template"]): x for x in audit["generation_review"]["metrics"]}
    metrics = [lookup[a, f] for a in arms for f in formats]
    summary = {
        "schema": "icl-v3-saved-primary-and-strict-metric-projection-v1",
        "primary_unchanged": True, "secondary_descriptive_only": True,
        "primary_definition": "Pinned author normalize/is_correct, including first-line truncation and answer-alias plus space/comma prefix acceptance.",
        "strict_first_line_definition": "The full author-normalized first line equals an author-normalized answer alias; no prefix acceptance.",
        "strict_full_generation_definition": "NFKD, remove combining marks, trim/lower, same end punctuation/quote removal; do not truncate first line or collapse internal whitespace; exact answer alias.",
        "no_claim_prefix_acceptance_equals_reasoning_or_content_decomposition": True,
        "input": pin("actual_v3/analysis/review_v2/INDEPENDENT_REVIEW_RESULT.json"),
        "rows": metrics,
        "all_model_tokenizer_optimizer_network_calls": 0,
    }
    created = [create("analysis/STRICT_SCORING_SUMMARY.json", summary)]
    stream = io.StringIO(newline="")
    fields = ["condition", "template", "rows", "primary_correct", "strict_first_line_correct", "strict_full_generation_correct", "primary_prefix_only_correct"]
    writer = csv.DictWriter(stream, fieldnames=fields, extrasaction="ignore", lineterminator="\n")
    writer.writeheader(); writer.writerows(metrics)
    created.append(create("analysis/STRICT_SCORING_SUMMARY.csv", stream.getvalue().encode()))
    paired = []
    for f in formats:
        for a in arms:
            p = audit["generation_review"]["paired"][f][a]
            paired.append({"arm": a, "format": f, "rows": p["rows"], "correct": p["correct"],
                           "gains_vs_base": len(p["gain_vs_base_rows"]), "regressions_vs_base": len(p["regression_vs_base_rows"]),
                           "normalized_agreement_vs_base": p["normalized_output_agreement_with_base"]})
    created.append(create("analysis/PAIRED_COUNTS_PROJECTION.json", {"schema": "icl-v3-paired-counts-projection-v1", "input": summary["input"], "rows": paired}))

    def event_sum(name, field, predicate=lambda row: True):
        rows = [x for x in train if x["event"] == name and predicate(x)]
        assert len(rows) == 32
        return {"events": len(rows), "source_event": name, "source_field": field,
                "sum_seconds": sum(x[field] for x in rows), "is_gpu_kernel_time": False}

    timing = {
        "schema": "icl-v3-actual-host-timing-scope-projection-v1",
        "inputs": [pin("actual_v3/artifacts/COSTS.json"), pin("actual_v3/artifacts/TRAINING.jsonl"), pin("actual_v3/artifacts/CLOUD_PROCESS.json")],
        "all_values_are_recorded_host_wall_not_gpu_kernel_time": True,
        "nested_intervals_must_not_be_added": True,
        "whole_worker_wall_seconds": costs["worker_wall_seconds"],
        "whole_parent_wall_seconds": read("actual_v3/artifacts/CLOUD_PROCESS.json")["whole_wall_seconds"],
        "stages": costs["stages"],
        "summed_stages": {
            "nine_four_format_validation_seconds": sum(s["wall_seconds"] for s in costs["stages"] if s["name"].endswith("/four_fixed_formats")),
            "three_ppl_validation_seconds": sum(s["wall_seconds"] for s in costs["stages"] if s["name"].endswith("/wikitext24")),
            "nine_restore_identity_generation_rechecks_seconds": sum(s["wall_seconds"] for s in costs["stages"] if s["name"].endswith("/restore_original_words")),
        },
        "training_events": {
            "step_complete": event_sum("STEP_COMPLETE", "wall_seconds_synchronized_including_state_evidence"),
            "backward": event_sum("BACKWARD_RETURN", "wall_seconds_synchronized"),
            "optimizer": event_sum("OPTIMIZER_RETURN", "wall_seconds_synchronized"),
            "gradient_teacher_forward": event_sum("TEACHER_FORWARD_RETURN", "wall_seconds_synchronized", lambda x: x["gradient_enabled"]),
        },
        "new_target_calls": 0,
    }
    created.append(create("analysis/ACTUAL_TIMING_SCOPES.json", timing))

    transfer = read("actual_v3/export/TRANSFER_VERIFIED.json")
    collection = read("actual_v3/collect/COLLECTION_RELEASE_SUMMARY.json")
    assert transfer["passed"] is True and transfer["all_normal_collection_hashes_match"] is True
    assert collection["state"] == "COLLECTED" and collection["release_effect"]["status"] == "confirmed"
    assert collection["missing"] == [] and collection["controller_exit_code"] == 0
    private_inputs = [pin(x) for x in ("actual_v3/export/TRANSFER_VERIFIED.json", "actual_v3/collect/COLLECTION_RELEASE_SUMMARY.json",
                                      "actual_v3/collect/STDOUT.json", "actual_v3/collect/STATUS.json",
                                      "actual_v3/export/RESUMPTION_AFTER_INTERRUPTED_CELL.json")]
    delivery = {
        "schema": "icl-v3-public-delivery-evidence-projection-v1",
        "scope": "Projection of original retained normal collection and immutable archive readback. Account, endpoint, controller requests and home paths remain in complete private evidence. This is not a new provider observation.",
        "private_source_bindings": private_inputs,
        "normal_collection": {"state": collection["state"], "exit_code": collection["controller_exit_code"], "missing": [],
                              "artifacts": collection["files"], "logs": 2, "release_effect": "confirmed",
                              "runtime_submit_attempts": collection["release"]["runtime_submit_attempts"],
                              "kernel_submit_attempts": collection["release"]["kernel_submit_attempts"],
                              "release_submit_attempts": collection["release"]["release_submit_attempts"],
                              "resource_profile": collection["release"]["resource_contract"]["name"],
                              "resource_contract_sha256": collection["release"]["bound_resource_contract_sha256"]},
        "archive": {k: transfer[k] for k in ("archive_bytes", "archive_sha256", "acknowledged_chunks", "original_files_verified", "original_bytes", "archive_crc_passed", "archive_members", "all_normal_collection_hashes_match", "all_existing_small_artifacts_byte_equal", "release_confirmed_before_export", "stale_cell_unacknowledged_read_cost_not_measured")},
        "raw_scientific_files": [pin(str(q.relative_to(ROOT))) for folder in ("actual_v3/artifacts", "actual_v3/logs") for q in sorted((ROOT / folder).iterdir()) if q.is_file()],
        "new_model_calls_during_recovery_and_audit": 0,
        "git_publication_of_this_raw_increment": "Pending root publication and actual receipt; prior aggregate commit is not the raw-evidence publication.",
    }
    assert len(delivery["raw_scientific_files"]) == 34
    assert sum(x["bytes"] for x in delivery["raw_scientific_files"]) == transfer["original_bytes"]
    created.append(create("analysis/DELIVERY_EVIDENCE.json", delivery))

    with zipfile.ZipFile(ROOT / "actual_v3/artifacts/SOURCE_EVIDENCE.zip") as z:
        for name, target in (("author/LICENSE", "analysis/source_pins/AUTHOR_MIT_LICENSE"),
                             ("model/LICENSE", "analysis/source_pins/MODEL_APACHE_LICENSE")):
            created.append(create(target, z.read(name)))
        run = json.loads(z.read("author/runs/capital_fable_s2/run.json"))
    created.append(create("analysis/HISTORICAL_AUTHOR_DISCOVERY_COST.json", {
        "schema": "icl-v3-historical-author-record-projection-v1",
        "source_archive": pin("actual_v3/artifacts/SOURCE_EVIDENCE.zip"),
        "member": "author/runs/capital_fable_s2/run.json",
        "fields": {k: run[k] for k in ("run_id", "editor_model", "editor_provider", "passes_budget", "passes_used", "turns", "seconds", "usage", "cost_estimate_usd")},
        "replayed_in_v3": False, "total_discovery_cost_matched": False,
    }))
    created.append(create("figures/VISUAL_LAYOUT_REVIEW.json", {
        "schema": "icl-v3-static-figure-layout-review-v1", "method": "Visual inspection of the actual generated PNG with view_image; no re-rendering or scientific calls.",
        "figure": pin("figures/ICL_V3_Nine_Arm_Quality_Comparison.png"),
        "legible_axes_and_cell_counts": True, "no_observed_clipping_or_overlap": True,
        "zero_origin_ppl_axis": True, "original_metric_and_single_run_limit_in_caption": True,
        "data_binding": pin("figures/ICL_V3_Nine_Arm_Quality_Comparison_DATA.json"),
    }))
    print(json.dumps({"created": created, "new_target_calls": 0}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
