"""Fixed future qualification inputs. Definitions only; no execution on import.
The original 16-case file is parsed by Python integers, never JavaScript Number.
"""
import hashlib
import json
from independent_reference import (InputRejected, INPUT_MAGIC, OUTPUT_BYTES,
    REQUEST_SCHEMA, TARGET, encode_request, reference_case, expected_workload_case, need)

ORIGINAL_CASES_SHA256 = "f68bbd965c5b46f27f1e6c426e1f1d0aef309dc0be58557570722053f5db1979"
ENCODER_REJECT_IDS = frozenset(("05_zero_kappa", "10_zero_delta", "11_negative_beta",
    "12_zero_denominator", "13_boolean_is_not_integer", "14_u64_overflow_input",
    "15_float_not_integer"))
EXPECTED_COUNTS = {
    "source_requests": 16, "encoder_returns": 9, "encoder_rejections": 7,
    "explicit_binary_malformed_cases": 0, "workload_cases": 9,
    "core_status_0": 7, "core_status_1": 0, "core_status_2": 2,
    "reference_cases": 9, "arithmetic_reference_cases": 9,
    "reference_roles": 2, "VM_case_calls": 18, "native_case_calls": 18,
    "warmup_calls": 0, "repetitions": 1,
}


def build_finite_workload(original_raw, counts):
    """A future once-only data/expected-output construction, not called here."""
    need(type(original_raw) is bytes, "ORIGINAL_CASES_RAW_BYTES")
    need(hashlib.sha256(original_raw).hexdigest() == ORIGINAL_CASES_SHA256, "ORIGINAL_CASES_IDENTITY")
    need(type(counts) is dict and not counts, "NEW_EMPTY_ATTEMPT_LEDGER")
    counts["construction_attempts"] = 1
    counts["encoder_attempts"] = counts["encoder_returns"] = counts["encoder_rejections"] = 0
    counts["reference_attempts"] = counts["reference_completed"] = 0
    source = json.loads(original_raw)
    need(source["planned_cases"] == 16 and len(source["cases"]) == 16, "ORIGINAL_FIXED_16")
    records, workloads, rejects = [], [], []
    for item in source["cases"]:
        name, request = item["id"], item["request"]
        counts["encoder_attempts"] += 1
        try:
            packet = encode_request(request)
        except InputRejected as error:
            counts["encoder_rejections"] += 1
            need(name in ENCODER_REJECT_IDS, "UNEXPECTED_ENCODER_REJECTION")
            rejects.append({"id": name, "expected_rejection": True, "observed_error": str(error)})
            continue
        counts["encoder_returns"] += 1
        need(name not in ENCODER_REJECT_IDS, "MISSING_ENCODER_REJECTION")
        counts["reference_attempts"] += 1
        ref = reference_case(packet)
        counts["reference_completed"] += 1
        status = 2 if item["expected"]["kind"] == "INPUT_REJECTED" else 0
        need(ref["status"] == status, "ORIGINAL_MANUAL_STATUS")
        if status == 0:
            need(ref["strict_margin_positive"] == item["expected"]["strict_margin_positive"],
                 "ORIGINAL_MANUAL_STRICT_FLAG")
            expected = item["expected"]["lower_bound"]
            actual = ref["conditional_lower"]
            need(int(actual["n_hex"], 16) * int(expected["d"]) ==
                 int(expected["n"]) * int(actual["d_hex"], 16), "ORIGINAL_MANUAL_LOWER")
        record, workload = record_case(name, packet, ref)
        records.append(record); workloads.append(workload)
    counts["explicit_binary_malformed_cases"] = 0
    counts["arithmetic_reference_cases"] = sum(r["arithmetic_reference_used"] for r in records)
    counts["core_status_counts"] = {str(s): sum(r["status"] == s for r in records) for s in (0, 1, 2)}
    need(counts["encoder_attempts"] == 16 and counts["encoder_returns"] == 9 and
         counts["encoder_rejections"] == 7 and len(rejects) == 7, "EXACT_ENCODER_COUNTS")
    need(len(records) == len(workloads) == counts["reference_completed"] == 9 and
         counts["arithmetic_reference_cases"] == 9 and
         counts["core_status_counts"] == {"0": 7, "1": 0, "2": 2}, "EXACT_FIXED_WORKLOAD_COUNTS")
    counts["construction_completed"] = 1
    return {"schema": "hepta.ndu-u512.finite-case-materialization.v1",
            "status": "FIXED_EXPECTATIONS_ONLY_NOT_NATIVE_RESULTS", "counts": dict(counts),
            "source_rejections": rejects, "case_records": records,
            "workload": {"schema": "hepta.hia.agent.workload.v2",
                         "foreign_buffer_exports": [{"function": TARGET, "max_buffer_bytes": 704}],
                         "cases": workloads, "warmup_iterations": 0, "repetitions": 1},
            "actual_task_covered": False, "production_adoption_admitted": False}


def record_case(name, packet, reference):
    workload = expected_workload_case(packet, reference)
    record = {k: v for k, v in reference.items() if k != "output"}
    record.update({"id": name, "input_hex": packet.hex(), "input_bytes": len(packet),
                   "expected_output_hex": reference["output"].hex(),
                   "expected_output_bytes": len(reference["output"]),
                   "expected_buffers": workload["expected"]["buffers"],
                   "provenance": "FUTURE_INDEPENDENT_EXPECTATION_NOT_OBSERVED_TARGET_OUTPUT"})
    return record, workload
