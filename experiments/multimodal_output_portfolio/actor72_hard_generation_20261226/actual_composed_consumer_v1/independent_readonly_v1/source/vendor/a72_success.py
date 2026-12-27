"""Independent stdlib success predicates over saved complete child artifacts."""
import json
from pathlib import Path
from actor72_io import read, record


def validate(science, role, source_sha, commit, source_files):
    science = Path(science)
    if role != "consume":
        raise ValueError("This profile has no generation entry")
    def take(name): return json.loads(read(science / name, 16 << 20))
    result, process, after, close = take("RESULT.json"), take("PROCESS.json"), take("SOURCE_AFTER.json"), take("CLOSE_RETURN.original.json")
    if (result.get("passed") is not True or result.get("role") != role
            or result.get("source_manifest_sha256") != source_sha or result.get("published_commit") != commit
            or process.get("status") != "PASSED" or process.get("error") is not None
            or process.get("finalization_errors") != []
            or after != {"files": source_files, "unchanged": True}
            or close.get("status") != "ACKNOWLEDGED_COMPLETE"):
        raise ValueError("Actual child return, finalized process and unchanged frozen source")
    composed = take("prior_generation/GENERATION_ADMISSION_READBACK.json")
    admission = take("prior_generation/ACTUAL_HARD_ADMISSION.json")
    if (result.get("schema") != "ndu.actor72.composed-consumer-result.v1"
            or result.get("evidence_is_composed") is not True or result.get("original_G_status") != "FAILED"
            or composed.get("schema") != "ndu.actor72.composed-generation-consumption-readback.v1"
            or composed.get("passed") is not True or composed.get("original_G_status") != "FAILED"
            or composed.get("original_G_exit_code") != 1 or composed.get("original_C_actual_calls") != 0
            or admission.get("schema") != "ndu.actor72.composed-hard-admission.v1"
            or admission.get("original_G_status") != "FAILED" or admission.get("original_G_exit_code") != 1
            or admission.get("readonly_complete_exit0") is not True
            or admission.get("readonly_job_id") == admission.get("normal_job_id")
            or admission.get("readonly_job_id") != composed.get("readonly_job_id")
            or admission.get("readonly_source_manifest_sha256") != composed.get("readonly_source_manifest_sha256")
            or admission.get("readonly_result_sha256") != composed["readonly_result"]["sha256"]
            or admission.get("readonly_archive_sha256") != composed["readonly_archive"]["archive_record"]["sha256"]
            or admission.get("archive_sha256") != composed["outer_archive"]["archive_record"]["sha256"]
            or "normal_complete_exit0" in admission):
        raise ValueError("Separate original failure and complete readonly success remain explicit")
    if (science / "FAILURE.json").exists() or (science / "records" / "STORAGE_FAILURE.json").exists():
        raise ValueError("A retained failure cannot become successful admission")
    frame = record(science / "records" / close["file"]["name"], 768 << 20)
    if frame != {k: close["file"][k] for k in ("bytes", "sha256")}:
        raise ValueError("Whole acknowledged original frame file identity")
    if role == "generate":
        kernel, readback, actual = take("KERNEL_RESULT.original.json"), take("GENERATION_COMPLETE_READBACK.json"), take("ACTUAL_COUNTS.json")
        counts = actual["counts"]
        if (kernel.get("status") != "PASSED" or readback.get("passed") is not True
                or any(counts[k] != 1342 for k in ("actual_returned_calls", "recorded_return_calls", "durable_return_calls"))
                or counts["pending_return_ids"] or counts["logging_errors"] or counts["open_call_ids"]
                or readback["captures_read"] != 2514 or readback["hard_payloads"] != 176
                or readback["hard_bundle_rows"] != 44 or readback["target_read_count"] != 8
                or readback["target_first_release_file_returns"] != 8
                or readback["target_integrity_recheck_file_returns"] != 8
                or readback["target_payload_physical_file_returns"] != 16
                or close["captures_durable"] != 2514 or close["events_durable"] != 322
                or close["frontier"]["durable_frames"] != 2836
                or kernel["cache_normal_admission_produced"] is not False
                or kernel["source_old_GM_decoded"] != 0):
            raise ValueError("Complete actual hard generation, no premature cache adoption")
        scope = {"actual_named_calls": 1342, "hard_bundles": 44, "hard_payloads": 176,
                 "target_first_release_file_returns": 8, "target_integrity_recheck_file_returns": 8,
                 "target_payload_physical_file_returns": 16, "typed_captures": 2514}
    elif role == "consume":
        kernel, readback = take("KERNEL_RESULT.original.json"), take("CONSUMER_COMPLETE_READBACK.json")
        if (kernel.get("passed") is not True or readback.get("passed") is not True
                or kernel["new_named_calls"] != 35 or kernel["same_as_producer_actor"] is not True
                or kernel["all_72_words_saved"] is not True or kernel["parameter_updates"] != 0
                or kernel["recursive_NDU_computed"] is not False
                or kernel["derivative_FD_qualification_performed"] is not False
                or readback["captures_read"] != 72 or close["captures_durable"] != 72
                or close["events_durable"] != 2 or close["frontier"]["durable_frames"] != 74):
            raise ValueError("Complete same-actor cached CE and 72 analytic bars")
        scope = {"actual_named_calls": 35, "typed_captures": 72, "parameter_bar_words": 72,
                 "new_model_codec_target_C0_FD": 0}
    else: raise ValueError("One explicit frozen stage")
    return {"passed": True, "role": role, "source_manifest_sha256": source_sha,
        "published_commit": commit, "result": record(science / "RESULT.json", 16 << 20),
        "process": record(science / "PROCESS.json", 16 << 20), "records": frame, **scope,
        "normal_complete_durable_exit0_and_outer_archive_separately_required": True,
        "new_scientific_calls_in_success_predicate": 0}
