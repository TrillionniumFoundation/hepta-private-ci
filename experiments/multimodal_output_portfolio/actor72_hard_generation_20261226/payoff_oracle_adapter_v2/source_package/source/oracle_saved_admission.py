"""Admit the completed readonly audit; never restore a Tree or call science.

The audit's exact complete source, normal controls, archive, reports and the
two original G archive hashes are rechecked.  Its already completed frame,
payload and target-order verification is inherited, not executed a second
time.  Both original G receipts and its normal termination remain FAILED.
"""
import json
from pathlib import Path
from actor72_io import read, write, save, identity, record, verify_archive, manifest
from original_normal_helpers import (normal_originals, G_PROFILE, G_OUTPUT, G_JOB,
    G_COMMIT, G_SOURCE, G_EXECUTOR, G_ARCHIVE, G_SCIENCE_ARCHIVE, G_FRAMES)

AUDIT_ROOT = Path("/home/qian-qi/work/ndu-actor72-g-failure-readonly-29c21622-20261226-v1")
AUDIT_OUT = AUDIT_ROOT / "first_readback_v1"
AUDIT_JOB = "1a2b574323e-d253-38b30"
AUDIT_SOURCE = "f0b2ca76b57efd6c721b2b7c5df9abb5ceb80acaace75f07387deb016679e80e"
PAYOFF_SHA = "5b4bdbf75125c53177e116f3e1a9ce8be07bd42d63b43354ced9ad970a77506b"


def admit_saved_export(pins, output, checkpoint):
    output = Path(output)
    if pins.get("schema") != "ndu.actor72.oracle-actual-pins.v1":
        raise ValueError("Frozen actual evidence map")
    g, a = pins["original_G"], pins["readonly_audit"]
    if (g["job_id"] != G_JOB or g["source_commit"] != G_COMMIT
            or g["source_manifest_sha256"] != G_SOURCE or g["executor_manifest_sha256"] != G_EXECUTOR
            or a["root"] != str(AUDIT_ROOT) or a["job_id"] != AUDIT_JOB
            or a["source_manifest_sha256"] != AUDIT_SOURCE):
        raise ValueError("One failed producer plus one distinct completed audit")
    checkpoint()
    gn = normal_originals(g["normal"], output, "ORIGINAL_G_NORMAL", G_JOB, "failed", 1,
                          under=AUDIT_ROOT / "inputs")
    an = normal_originals(a["normal"], output, "READONLY_NORMAL", AUDIT_JOB, "succeeded", 0,
                          under=AUDIT_ROOT)
    expected_request = {"host": "rog", "executable": "/usr/bin/python3.14", "cwd": str(AUDIT_ROOT),
        "args": ["-I", "-B", str(AUDIT_ROOT / "source/run_g_readonly.py"), "--source-manifest",
            AUDIT_SOURCE, "--input", str(AUDIT_ROOT / "INPUT_BINDING.root.json"), "--input-sha256",
            "42516a482e63da5786f0e361d9382087eca0a0ee96f152d49cc0a407a56fd4a5", "--output", str(AUDIT_OUT)],
        "idempotency_key": "ndu-actor72-g-failure-readonly-first-29c21622-20261226-v1",
        "timeout_seconds": 660, "cpu_quota_percent": 100, "memory_max_bytes": 2 << 30, "nice": 15}
    if an["request"] != expected_request:
        raise ValueError("Exact completed readonly normal request")

    def retain_json(path, pin, label, cap=16 << 20):
        raw = read(path, cap, {k: pin[k] for k in ("bytes", "sha256")})
        write(output / label, raw)
        return json.loads(raw), raw

    receipt, receipt_raw = retain_json(AUDIT_ROOT / "first_readback_v1.RECEIPT.json", a["receipt"],
                                      "READONLY_RECEIPT.original.json")
    if (receipt.get("passed") is not True or receipt.get("original_G_status") != "FAILED"
            or receipt.get("C_authorized") is not False or receipt.get("error") is not None
            or receipt.get("finalization_errors") != []
            or json.loads(an["streams"]["stdout"].decode()) != receipt or an["streams"]["stderr"] != b""):
        raise ValueError("Actual readonly receipt and complete normal streams")
    checkpoint()
    archive = verify_archive(AUDIT_OUT, AUDIT_ROOT / "first_readback_v1.original.zip",
        {k: a["archive"][k] for k in ("bytes", "sha256")}, 256 << 20)
    save(output / "READONLY_ARCHIVE_RETURN.json", archive)
    if (archive["members"] != 70 or receipt["archive"]["archive_record"] != archive["archive_record"]
            or receipt["archive"]["preservation_passed"] is not True
            or receipt["archive"]["full_member_sha_and_eof_crc_checked"] is not True):
        raise ValueError("Complete single audit archive and exact member set")
    sf = manifest(AUDIT_ROOT / "source", "SOURCE_MANIFEST.json", AUDIT_SOURCE)
    if manifest(AUDIT_OUT / "source", "SOURCE_MANIFEST.json", AUDIT_SOURCE) != sf:
        raise ValueError("Actual readonly source is the frozen source")
    result, raw = retain_json(AUDIT_OUT / "READBACK_RESULT.json", a["result"], "READBACK_RESULT.original.json")
    if (result.get("schema") != "ndu.actor72.independent-g-readonly.result.v1"
            or result.get("passed") is not True or result.get("saved_returns_verified") is not True
            or result.get("original_G_status") != "FAILED" or result.get("original_G_normal_exit_code") != 1
            or result.get("original_G_relabelled_success") is not False
            or result.get("original_G_job_id") != G_JOB or result.get("audit_normal_job_id") != AUDIT_JOB
            or result.get("source_manifest_sha256") != AUDIT_SOURCE
            or result.get("original_source_commit") != G_COMMIT
            or result.get("original_source_manifest_sha256") != G_SOURCE
            or result.get("original_executor_manifest_sha256") != G_EXECUTOR
            or result.get("original_frame_identity") != G_FRAMES
            or result.get("C_named_calls_actual") != 0 or result.get("C_named_calls_planned_preserved") != 35
            or result.get("C_authorized") is not False):
        raise ValueError("Readonly success does not relabel G or execute C")
    expected_counts = {"actual_returned_calls": 1342, "recorded_return_calls": 1342,
        "durable_return_calls": 1342, "capture_count": 2514, "event_count": 322, "frame_count": 2836,
        "hard_generated_bundles": 44, "hard_generated_payloads": 176, "hard_score_rows": 44,
        "target_first_release_file_returns": 8, "target_integrity_recheck_file_returns": 8,
        "target_payload_physical_file_returns": 16, "checks_passed": 19343}
    if any(result.get(k) != v for k, v in expected_counts.items()) or result["reports"] != pins["reports"]:
        raise ValueError("Exact complete saved-return, target and report matrix")
    if result["capture_names"] != pins["expected_captures"]:
        raise ValueError("All eight original typed locators")
    for label, path, expected in (("outer", G_OUTPUT.with_name(G_OUTPUT.name + ".original.zip"), G_ARCHIVE),
            ("science", G_OUTPUT / "science.original.zip", G_SCIENCE_ARCHIVE)):
        checkpoint()
        actual = record(path, 2 << 30)
        save(output / ("ORIGINAL_G_" + label.upper() + "_ARCHIVE_IDENTITY.json"), actual)
        audited = result["original_archives"][label]
        if (actual != expected or audited["archive_record"] != actual
                or audited["full_member_sha_and_eof_crc_checked"] is not True):
            raise ValueError("The same complete two producer archives already read through EOF/CRC by audit")
    process = json.loads(read(AUDIT_OUT / "PROCESS.json", 1 << 20))
    after = json.loads(read(AUDIT_OUT / "SOURCE_AFTER.json", 1 << 20))
    checks = json.loads(read(AUDIT_OUT / "CHECKS.json", 4 << 20))
    if (process.get("status") != "PASSED" or process.get("error") is not None
            or process.get("finalization_errors") != [] or process.get("result_returned") is not True
            or after != {"files": sf, "unchanged": True} or checks.get("failed") != 0
            or checks.get("passed") != 19343 or len(checks.get("checks", [])) != 19343
            or any(x.get("passed") is not True for x in checks["checks"])):
        raise ValueError("Complete audit process, unchanged source and all actual checks")
    manifests = json.loads(read(AUDIT_OUT / "CAPTURE_IDENTITIES.json", 2 << 20,
                                result["reports"]["CAPTURE_IDENTITIES.json"]))
    locators = {role: {"name": name, **manifests[name]} for role, name in result["capture_names"].items()}
    if len(manifests) != 2514 or any(v["status"] != "complete" for v in locators.values()):
        raise ValueError("Saved typed capture identities")
    payoff_raw = read(AUDIT_OUT / "SAVED_PAYOFF_WORDS.json", 262144,
                     result["reports"]["SAVED_PAYOFF_WORDS.json"])
    write(output / "SAVED_PAYOFF_WORDS.original.json", payoff_raw)
    if identity(payoff_raw)["sha256"] != PAYOFF_SHA:
        raise ValueError("Fixed original scalar/word export")
    provenance = {"original_G_job_id": G_JOB, "original_G_status": "FAILED", "original_G_exit_code": 1,
        "original_G_source_commit": G_COMMIT, "original_G_source_manifest_sha256": G_SOURCE,
        "readonly_job_id": AUDIT_JOB, "readonly_source_manifest_sha256": AUDIT_SOURCE,
        "readonly_result": identity(raw), "readonly_archive": archive,
        "original_archives": {"outer": G_ARCHIVE, "science": G_SCIENCE_ARCHIVE},
        "saved_payoff": identity(payoff_raw), "typed_locators": locators,
        "capture_reconstruction_replayed": False, "source_target_quality_recomputed": False,
        "new_encoder_physics_head_codec_C0_gradient_calls": 0,
        "original_C_actual_at_audit": 0, "C_execution_independent_of_this_oracle": True}
    return {"saved_export": json.loads(payoff_raw), "provenance": provenance}
