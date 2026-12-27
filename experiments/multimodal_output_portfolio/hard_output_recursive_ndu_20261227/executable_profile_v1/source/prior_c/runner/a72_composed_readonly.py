"""Admit one completed independent readonly audit, without running it again."""
import json
import re
from pathlib import Path
from actor72_io import read, write, identity, record, verify_archive, manifest
from a72_composed_original import (G_JOB, G_COMMIT, G_SOURCE, G_EXECUTOR, G_FRAMES,
                                  pinned, normal_originals)

AUDIT_ROOT = Path("/home/qian-qi/work/ndu-actor72-g-failure-readonly-29c21622-20261226-v1")
AUDIT_OUTPUT = AUDIT_ROOT / "first_readback_v1"
AUDIT_SOURCE = "f0b2ca76b57efd6c721b2b7c5df9abb5ceb80acaace75f07387deb016679e80e"
AUDIT_INPUT = "42516a482e63da5786f0e361d9382087eca0a0ee96f152d49cc0a407a56fd4a5"
AUDIT_SCHEMA = "ndu.actor72.independent-g-readonly.result.v1"
REPORT_NAMES = ("ADMISSION_RESULT.json", "CAPTURE_IDENTITIES.json", "ORIGINAL_EVENTS.json",
    "COMPLETE_SAVED_RETURN_READBACK.json", "ACTUAL_RETURN_LEDGER.json",
    "HARD_OUTPUT_AND_EXACT_FEE_REVIEW.json", "SAVED_PAYOFF_WORDS.json")


def verify_readonly_audit(binding, original, output):
    keys = {"root", "source_manifest_sha256", "job_id", "normal", "receipt", "archive", "result"}
    if (type(binding) is not dict or set(binding) != keys or binding["root"] != str(AUDIT_ROOT)
            or binding["source_manifest_sha256"] != AUDIT_SOURCE or binding["job_id"] == G_JOB):
        raise ValueError("Frozen independent readonly source and distinct actual job")
    normal = normal_originals(binding["normal"], output, "READONLY_NORMAL", binding["job_id"],
                              "succeeded", 0, under=AUDIT_ROOT)
    expected_request = {"host": "rog", "executable": "/usr/bin/python3.14", "cwd": str(AUDIT_ROOT),
        "args": ["-I", "-B", str(AUDIT_ROOT / "source/run_g_readonly.py"),
                 "--source-manifest", AUDIT_SOURCE, "--input", str(AUDIT_ROOT / "INPUT_BINDING.root.json"),
                 "--input-sha256", AUDIT_INPUT, "--output", str(AUDIT_OUTPUT)],
        "idempotency_key": "ndu-actor72-g-failure-readonly-first-29c21622-20261226-v1",
        "timeout_seconds": 660, "cpu_quota_percent": 100, "memory_max_bytes": 2 << 30, "nice": 15}
    if normal["request"] != expected_request:
        raise ValueError("Exact frozen standalone readonly normal command and resources")
    receipt_raw = pinned(binding["receipt"], output, "READONLY_RECEIPT.original.json", 4 << 20,
        exact_path=AUDIT_OUTPUT.with_name(AUDIT_OUTPUT.name + ".RECEIPT.json"))
    receipt = json.loads(receipt_raw)
    if (receipt.get("schema") != AUDIT_SCHEMA + ":receipt" or receipt.get("passed") is not True
            or receipt.get("error") is not None or receipt.get("finalization_errors") != []
            or receipt.get("original_G_status") != "FAILED" or receipt.get("C_authorized") is not False
            or receipt.get("normal_complete_exit0_still_required") is not True
            or json.loads(normal["streams"]["stdout"].decode("utf-8")) != receipt
            or normal["streams"]["stderr"] != b""):
        raise ValueError("Complete failure-free independent readonly receipt and normal streams")
    archive_pin = binding["archive"]
    archive_path = AUDIT_OUTPUT.with_name(AUDIT_OUTPUT.name + ".original.zip")
    if (type(archive_pin) is not dict or set(archive_pin) != {"path", "bytes", "sha256"}
            or archive_pin["path"] != str(archive_path)):
        raise ValueError("Only the actual single readonly output archive")
    archive = verify_archive(AUDIT_OUTPUT, archive_path,
        {k: archive_pin[k] for k in ("bytes", "sha256")}, 256 << 20)
    a = receipt["archive"]
    if (a["archive_record"] != archive["archive_record"] or a["preservation_passed"] is not True
            or a["full_member_sha_and_eof_crc_checked"] is not True
            or a["within_fixed_cap"] is not True or a["errors"] != []):
        raise ValueError("Complete independent readonly archive, members, CRC/EOF and SHA")
    source_files = manifest(AUDIT_ROOT / "source", "SOURCE_MANIFEST.json", AUDIT_SOURCE)
    if manifest(AUDIT_OUTPUT / "source", "SOURCE_MANIFEST.json", AUDIT_SOURCE) != source_files:
        raise ValueError("Actual readonly source copy differs from frozen source")
    result_raw = pinned(binding["result"], output, "READONLY_RESULT.original.json", 16 << 20,
                        exact_path=AUDIT_OUTPUT / "READBACK_RESULT.json")
    result = json.loads(result_raw)
    if (result.get("schema") != AUDIT_SCHEMA or result.get("passed") is not True
            or result.get("saved_returns_verified") is not True
            or result.get("original_G_status") != "FAILED" or result.get("original_G_normal_exit_code") != 1
            or result.get("original_G_job_id") != G_JOB or result.get("original_source_commit") != G_COMMIT
            or result.get("original_source_manifest_sha256") != G_SOURCE
            or result.get("original_executor_manifest_sha256") != G_EXECUTOR
            or result.get("source_manifest_sha256") != AUDIT_SOURCE or result.get("audit_input_sha256") != AUDIT_INPUT
            or result.get("audit_normal_job_id") != normal["job_id"]
            or result.get("original_scientific_study_returned") is not True
            or result.get("original_G_relabelled_success") is not False or result.get("C_authorized") is not False
            or result.get("C_named_calls_actual") != 0 or result.get("C_named_calls_planned_preserved") != 35
            or result.get("original_failure") != {"type": "KeyError", "message": "'manifest_sha256'"}
            or result.get("normal_and_archive_still_required") is not True):
        raise ValueError("Source-bound successful audit without producer relabel or C authorization")
    expected_claims = {"new_generation": 0, "new_target_source_reads": 0, "new_codec_calls": 0,
        "new_score_calls": 0, "new_C_or_optimizer_calls": 0, "new_exp_log_calls": 0,
        "quality_components_recomputed": False, "saved_scalar_and_raw_word_comparison": True,
        "future_composed_C_requires_separate_root_admission": True}
    if result.get("claims") != expected_claims:
        raise ValueError("Readonly exact scope")
    for key, expected in (("actual_returned_calls", 1342), ("recorded_return_calls", 1342),
            ("durable_return_calls", 1342), ("capture_count", 2514), ("event_count", 322), ("frame_count", 2836),
            ("hard_generated_bundles", 44), ("hard_generated_payloads", 176), ("hard_score_rows", 44),
            ("target_first_release_file_returns", 8), ("target_integrity_recheck_file_returns", 8),
            ("target_payload_physical_file_returns", 16)):
        if result.get(key) != expected: raise ValueError("Complete readonly actual count: " + key)
    if (result["original_archives"] != {"outer": original["outer_archive"], "science": original["science_archive"]}
            or result["original_frame_identity"] != G_FRAMES
            or result["capture_names"] != original["original"]["capture_names"]
            or result["capture_identities_file"] != "CAPTURE_IDENTITIES.json"):
        raise ValueError("Independent audit of the same complete originals, including all eight locators")
    for n in ("request", "start", "status", "logs"):
        pin = result["original_normal_identities"][n]
        if {k: pin[k] for k in ("bytes", "sha256")} != identity(original["normal"]["raws"][n]):
            raise ValueError("Original normal words differ between the two evidence layers")
    from a72g_contract import GENERATION_CALLS
    expected_ops = dict(GENERATION_CALLS, input_gate_admission=1, bank_postcheck=1)
    if result["actual_operations"] != expected_ops:
        raise ValueError("Every original actual return role")
    if type(result["reports"]) is not dict or set(result["reports"]) != set(REPORT_NAMES):
        raise ValueError("All seven full readonly reports")
    reports = {}
    for name in REPORT_NAMES:
        raw = read(AUDIT_OUTPUT / name, 16 << 20, result["reports"][name])
        write(output / ("READONLY_" + name), raw); reports[name] = json.loads(raw)
    def metadata(name):
        raw = read(AUDIT_OUTPUT / name, 16 << 20)
        write(output / ("READONLY_" + name), raw)
        return json.loads(raw)
    process, after, checks, environment = (metadata(n) for n in
        ("PROCESS.json", "SOURCE_AFTER.json", "CHECKS.json", "AUDIT_ENVIRONMENT.json"))
    if (process.get("status") != "PASSED" or process.get("error") is not None
            or process.get("finalization_errors") != [] or process.get("source_manifest_sha256") != AUDIT_SOURCE
            or process.get("result_returned") is not True or process.get("original_G_status") != "FAILED"
            or process.get("original_G_exit_code") != 1 or process.get("new_scientific_or_target_source_calls") != 0
            or process.get("C_authorized") is not False or after != {"files": source_files, "unchanged": True}
            or environment.get("runtime_job_id") != normal["job_id"]
            or (AUDIT_OUTPUT / "FAILURE.json").exists()):
        raise ValueError("Actual independent process completed and preserved its unchanged source")
    if (type(checks.get("checks")) is not list or not checks["checks"]
            or any(x.get("passed") is not True for x in checks["checks"])
            or checks["failed"] != 0 or checks["passed"] != len(checks["checks"])
            or result["checks_passed"] != len(checks["checks"])):
        raise ValueError("Every executed independent readonly check passed")
    manifests = reports["CAPTURE_IDENTITIES.json"]
    if (type(manifests) is not dict or set(manifests) != set(original["capture_locators"]["names"])
            or len(manifests) != 2514):
        raise ValueError("All and only original 2514 capture identities")
    for name, row in manifests.items():
        if (type(row) is not dict or set(row) != {"manifest_sha256", "frame_sha256", "frame_sequence", "capture_sequence", "status"}
                or row["status"] != "complete" or type(row["frame_sequence"]) is not int
                or not 1 <= row["frame_sequence"] <= 2836 or type(row["capture_sequence"]) is not int
                or not 1 <= row["capture_sequence"] <= 2514
                or any(type(row[k]) is not str or re.fullmatch("[0-9a-f]{64}", row[k]) is None
                       for k in ("manifest_sha256", "frame_sha256"))):
            raise ValueError("Complete explicit nested capture/frame identities: " + name)
    if (len({x["frame_sequence"] for x in manifests.values()}) != 2514
            or {x["capture_sequence"] for x in manifests.values()} != set(range(1, 2515))):
        raise ValueError("Distinct complete original capture/frame sequence")
    rb = reports["COMPLETE_SAVED_RETURN_READBACK.json"]
    if (rb.get("passed") is not True or rb["captures_read"] != 2514
            or rb["actual_returns_read"] != expected_ops or rb["target_read_count"] != 8
            or rb["target_first_release_file_returns"] != 8 or rb["target_integrity_recheck_file_returns"] != 8
            or rb["target_payload_physical_file_returns"] != 16 or rb["target_decode_return_count"] != 8
            or rb["input_read_count"] != 10 or rb["postcheck_original_count"] != 19
            or rb["hard_bundle_rows"] != 44 or rb["hard_payloads"] != 176
            or rb["all_source_files_bound"] is not True or rb["new_model_codec_scoring_calls_in_readback"] != 0
            or rb["capture_identities"] != {n: {k: v[k] for k in
                    ("manifest_sha256", "frame_sequence", "capture_sequence")} for n, v in manifests.items()}):
        raise ValueError("Complete original source/readback/target-release matrix")
    ledger = reports["ACTUAL_RETURN_LEDGER.json"]
    if (ledger["actual_operations"] != expected_ops or len(ledger["returned_ids"]) != 1342
            or len(set(ledger["returned_ids"])) != 1342 or ledger["original_C_named_calls"] != 0
            or ledger["original_planned_C_named_calls"] != 35):
        raise ValueError("Original actual versus planned calls")
    hard = reports["HARD_OUTPUT_AND_EXACT_FEE_REVIEW.json"]
    if (hard.get("passed") is not True or hard["owner_identity"] != original["original"]["owner_identity"]
            or hard["nonactor_identity"] != original["original"]["nonactor_identity"]
            or hard["bundle_rows"] != 44 or hard["new_codec_or_score_or_target_calls"] != 0
            or hard["exact_fee_arithmetic_and_original_primitive_operand_words_checked"] is not True):
        raise ValueError("Independent exact hard-score, fee, payload and primitive-word correspondence")
    return {"normal": normal, "result_identity": identity(result_raw), "archive": archive,
            "source_manifest_sha256": AUDIT_SOURCE, "capture_identities": manifests,
            "original_G_status": "FAILED", "C_authorized_by_auditor": False,
            "all_reports_verified": True}
