"""Fixed future qualification inputs. Definitions only; no execution on import.
The original 16-case file is parsed by Python integers, never JavaScript Number.
"""
import copy
import hashlib
import json
import struct
from independent_reference import (InputRejected, INPUT_MAGIC, OUTPUT_BYTES,
    REQUEST_SCHEMA, TARGET, encode_request, reference_case, expected_workload_case, need)

ORIGINAL_CASES_SHA256 = "f68bbd965c5b46f27f1e6c426e1f1d0aef309dc0be58557570722053f5db1979"
U = 18446744073709551615
HALF_U = 9223372036854775807
ENCODER_REJECT_IDS = frozenset(("05_zero_kappa", "10_zero_delta", "11_negative_beta",
    "12_zero_denominator", "13_boolean_is_not_integer", "14_u64_overflow_input",
    "15_float_not_integer"))
EXPECTED_COUNTS = {
    "source_requests": 22, "encoder_returns": 15, "encoder_rejections": 7,
    "explicit_binary_malformed_cases": 14, "workload_cases": 29,
    "core_status_0": 11, "core_status_1": 14, "core_status_2": 4,
    "reference_cases": 29, "arithmetic_reference_cases": 15,
    "reference_roles": 2, "VM_case_calls": 58, "native_case_calls": 58,
    "warmup_calls": 0, "repetitions": 1,
}


def ratio(n, d):
    return {"n": n, "d": d}


def extreme_requests():
    common = {"schema": REQUEST_SCHEMA, "mode": "global",
              "beta": ratio(U, U), "delta": ratio(U, U),
              "kappa_upper": ratio(U, HALF_U), "reported_gain": ratio(U, U),
              "epsilon_parent": ratio(U, U), "epsilon_child": ratio(U, U),
              "eta_parent": ratio(U, U), "eta_child": ratio(U, U),
              "required_margin": ratio(U, U)}
    a = copy.deepcopy(common)
    b = copy.deepcopy(common)
    b["mode"] = "common_variance_cap"
    b["variance_cap"] = ratio(U, U)
    b["reported_gain"] = ratio(-U, U)
    c = copy.deepcopy(common)
    c["beta"] = ratio(0, U)
    c["kappa_upper"] = ratio(U, U)
    for name in ("epsilon_parent", "epsilon_child", "eta_parent", "eta_child"):
        c[name] = ratio(0, U)
    d = copy.deepcopy(c)
    d["mode"] = "common_variance_cap"
    d["variance_cap"] = ratio(0, U)
    d["beta"] = ratio(U, 1)
    d["delta"] = ratio(U, 1)
    d["reported_gain"] = ratio(0, U)
    d["required_margin"] = ratio(0, U)
    e = copy.deepcopy(common)
    e["kappa_upper"] = ratio(U, U)
    f = copy.deepcopy(e)
    f["mode"] = "common_variance_cap"
    f["variance_cap"] = ratio(U, U)
    return [
        ("17_max_global_products", a, 0, False),
        ("18_max_local_negative_gain", b, 0, False),
        ("19_max_denominator_margin_equality", c, 0, False),
        ("20_large_beta_zero_variance", d, 0, False),
        ("21_max_global_kappa_rejection", e, 2, None),
        ("22_max_local_kappa_rejection", f, 2, None),
    ]


def replace_word(packet, index, value):
    raw = bytearray(packet)
    struct.pack_into("<Q", raw, 8 * index, value)
    return bytes(raw)


def malformed_packets(base):
    # Wire header words 0..3, then the 21 fixed component words.
    return [
        ("M01_short_input", base[:-1], 704),
        ("M02_long_input", base + b"\x00", 704),
        ("M03_short_output", base, 703),
        ("M04_wrong_magic", replace_word(base, 0, 0), 704),
        ("M05_wrong_version", replace_word(base, 1, 2), 704),
        ("M06_unknown_mode", replace_word(base, 2, 2), 704),
        ("M07_nonzero_reserved", replace_word(base, 3, 1), 704),
        ("M08_bad_gain_sign", replace_word(base, 10, 2), 704),
        ("M09_negative_zero", replace_word(replace_word(base, 10, 1), 11, 0), 704),
        ("M10_zero_beta_denominator", replace_word(base, 5, 0), 704),
        ("M11_zero_delta_numerator", replace_word(base, 6, 0), 704),
        ("M12_zero_kappa_numerator", replace_word(base, 8, 0), 704),
        ("M13_global_nonzero_variance", replace_word(base, 23, 1), 704),
        ("M14_global_variance_denominator_two", replace_word(base, 24, 2), 704),
    ]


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
    base = None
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
        if name == "01_beta_zero":
            base = packet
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
    for name, request, status, strict in extreme_requests():
        counts["encoder_attempts"] += 1
        packet = encode_request(request)
        counts["encoder_returns"] += 1
        counts["reference_attempts"] += 1
        ref = reference_case(packet)
        counts["reference_completed"] += 1
        need(ref["status"] == status, "EXTREME_MANUAL_STATUS")
        if strict is not None:
            need(ref["strict_margin_positive"] == strict, "EXTREME_MANUAL_STRICT_FLAG")
        record, workload = record_case(name, packet, ref)
        records.append(record); workloads.append(workload)
    need(base is not None, "FROZEN_MALFORMED_BASE")
    for name, packet, output_length in malformed_packets(base):
        counts["reference_attempts"] += 1
        ref = reference_case(packet, output_length)
        counts["reference_completed"] += 1
        need(ref["status"] == 1 and ref["output"] == b"\xa5" * output_length,
             "FORMAT_REJECTION_UNTOUCHED")
        record, workload = record_case(name, packet, ref)
        records.append(record); workloads.append(workload)
    counts["explicit_binary_malformed_cases"] = 14
    counts["arithmetic_reference_cases"] = sum(r["arithmetic_reference_used"] for r in records)
    counts["core_status_counts"] = {str(s): sum(r["status"] == s for r in records) for s in (0, 1, 2)}
    need(counts["encoder_attempts"] == 22 and counts["encoder_returns"] == 15 and
         counts["encoder_rejections"] == 7 and len(rejects) == 7, "EXACT_ENCODER_COUNTS")
    need(len(records) == len(workloads) == counts["reference_completed"] == 29 and
         counts["arithmetic_reference_cases"] == 15 and
         counts["core_status_counts"] == {"0": 11, "1": 14, "2": 4}, "EXACT_FIXED_WORKLOAD_COUNTS")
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
