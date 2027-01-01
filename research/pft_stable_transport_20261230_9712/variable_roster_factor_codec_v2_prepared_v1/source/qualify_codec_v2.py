"""Finite new-version qualification, SOURCE_ONLY; no model or old codec.
Invoke once after independent source review. All expected patches below are
literal hand-derived words; fixtures use independent struct-based wire packing.
"""
import base64
import hashlib
import json
import struct
import sys

from codec_v2 import (encode_container, decode_container, export_legacy12,
                      append_container_structure)
from codec_v2_gate import encode_gate_body
from codec_v2_contract import CodecError

CALL_CAP = 48
EXPECTED_CALLS = 46
EXPECTED_RETURNS = 12
EXPECTED_REJECTIONS = 34
AGGREGATE_MAJOR_CAP = 3000000
REPORT_CAP = 1048576
LEGACY_INPUT_BYTES = 11398
LEGACY_INPUT_SHA = "111cb64df028daebe66f806dd6ada6d8663d065dbbc216c14fee77aa716427d8"


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def cj(obj):
    return (json.dumps(obj, ensure_ascii=True, allow_nan=False,
                       sort_keys=True, separators=(",", ":")) + "\n").encode("ascii")


def domain(schema, raw):
    return sha(schema.encode("ascii") + bytes(1) + raw)


def context(parent):
    fixed = {
        "schema": "pft.cell-factor.common-context.v2",
        "feature_dim": 128, "vocab_size": 50304,
        "edited_row_ids": [0, 2502, 4797],
        "head_semantics": "untied_bias_free_full_vocab_f32",
        "gate_abi": "q16_cell_index_bounded_v2",
    }
    names = ("model", "body", "parent_full_head", "tokenizer",
             "preprocess_contract", "q16_quantizer_contract",
             "factor_semantics", "geometry_contract", "gate_source",
             "head_kernel_contract", "backend_contract", "software_lock",
             "algorithm_source_freeze")
    for name in names:
        fixed[name + "_sha256"] = sha(("TEST_ONLY_V2_" + name).encode("ascii"))
    fixed["parent_rows_sha256"] = sha(parent)
    return cj(fixed)


def record(h=None, delta=(0x3ff0000000000000, 0xc000000000000000, 0), radius=0):
    h = [0x3f800000] + [0] * 127 if h is None else h
    return struct.pack("<128I", *h) + struct.pack("<3Q", *delta) + struct.pack("<Q", radius)


def fixture(payload, parent=None, generation="7", ids=None, ctx=None):
    parent = bytes(1536) if parent is None else parent
    ctx = context(parent) if ctx is None else ctx
    n = len(payload) // 544
    ids = ["TEST_ONLY_CELL_" + str(i) for i in range(n)] if ids is None else ids
    ch = domain("pft.cell-factor.common-context.v2", ctx)
    roster = cj({
        "schema": "pft.cell-factor.roster.v2", "generation": generation,
        "n_cells": n, "common_context_sha256": ch,
        "records": [{"index": i, "cell_id": ids[i],
                     "record_sha256": sha(payload[544 * i:544 * (i + 1)])}
                    for i in range(n)],
    })
    rh = domain("pft.cell-factor.roster.v2", roster)
    header = bytearray(192)
    header[:8] = bytes.fromhex("5046544643563200")
    struct.pack_into("<HHIIIIIQIIIIQ", header, 8,
                     2, 192, 0, n, 544, 128, 3, int(generation),
                     0, 2502, 4797, 0, len(payload))
    header[64:] = bytes.fromhex(sha(parent) + ch + rh + sha(payload))
    container = bytes(header) + payload
    pins = {
        "container_sha256": sha(container), "parent_rows_sha256": sha(parent),
        "context_json_sha256": sha(ctx), "roster_json_sha256": sha(roster),
        "common_context_sha256": ch, "roster_sha256": rh, "generation": generation,
    }
    return [container, parent, ctx, roster, pins]


def changed(f, position, value):
    out = list(f)
    out[4] = dict(f[4])
    out[position] = value
    key = {0: "container_sha256", 1: "parent_rows_sha256",
           2: "context_json_sha256", 3: "roster_json_sha256"}[position]
    out[4][key] = sha(value)
    return out


def field(f, offset, width, value):
    raw = bytearray(f[0])
    raw[offset:offset + width] = value.to_bytes(width, "little")
    return changed(f, 0, bytes(raw))


def expected_patch():
    words = [0] * 384
    words[0], words[128] = 0x3f800000, 0xc0000000
    return struct.pack("<384I", *words)


def expected_body(n, radius=0, generation=7):
    head = bytes.fromhex("5046544749563200") + struct.pack("<IIQII", 2, n, generation, 128, 0)
    center = [65536 + (1 << 24)] + [1 << 24] * 127
    one = struct.pack("<128I", *center) + struct.pack("<Q", radius)
    return head + one * n


def view(value):
    if type(value) is bytes:
        return {"bytes": len(value), "sha256": sha(value),
                "base64": base64.b64encode(value).decode("ascii")}
    if type(value) in (list, tuple):
        return [view(x) for x in value]
    if type(value) is dict:
        return {key: view(val) for key, val in value.items()}
    return value


def require(ok, label):
    if not ok:
        raise AssertionError(label)


def run_qualification(legacy_json_bytes, report):
    require(type(report) is dict and not report, "EMPTY_REPORT")
    report.update(schema="pft.cell-factor.v2.qualification", status="entered",
                  public_calls_attempted=0, api_returned=0, expected_rejections=0,
                  validated_cases=0, aggregate_major_attempted=0, records=[],
                  model_calls=0, gate_queries=0, old_V1_calls=0,
                  production_authority=False)
    try:
        require(type(legacy_json_bytes) is bytes and
                len(legacy_json_bytes) == LEGACY_INPUT_BYTES and
                sha(legacy_json_bytes) == LEGACY_INPUT_SHA, "LEGACY_INPUT_IDENTITY")
        legacy = json.loads(legacy_json_bytes)
        old_payload = base64.b64decode(legacy["payload_base64"], validate=True)
        old_parent = base64.b64decode(legacy["parent_rows_base64"], validate=True)
        require(len(old_payload) == 6528 and
                sha(old_payload) == "031175e7f2cb9608df42d478b2ae83315d795667e815989b42f0f9117be0f48d",
                "LEGACY_PAYLOAD_IDENTITY")
        require(len(old_parent) == 1536 and
                sha(old_parent) == "c0fcabdea987c63fa53b1dff8e15dce557ce64e607e2990ab5b46c26324f30ab",
                "LEGACY_PARENT_IDENTITY")
        report["legacy_byte_only_source"] = {
            "input_sha256": LEGACY_INPUT_SHA,
            "payload_sha256": sha(old_payload), "payload_bytes": len(old_payload),
            "parent_rows_sha256": sha(old_parent), "numeric_decode": False,
        }

        def invoke(name, function, args, oracle=None, error=None, supplied_trace=None):
            require(report["public_calls_attempted"] < CALL_CAP, "PUBLIC_CALL_CAP")
            report["public_calls_attempted"] += 1
            before = cj(view(args))
            trace = {} if supplied_trace is None else supplied_trace
            trace_before = cj(trace)
            row = {"name": name, "input_bytes": len(before),
                   "input_sha256_before": sha(before), "expected_error": error}
            unexpected = None
            try:
                result = function(*args, trace)
                report["api_returned"] += 1
                row["result"] = result
                require(error is None, "EXPECTED_REJECTION_RETURNED")
                checks = oracle(result) if oracle else {}
                require(type(checks) is dict and all(type(v) is bool for v in checks.values()),
                        "ORACLE_CHECK_TYPES")
                row["oracle_checks"] = checks
                require(all(checks.values()), "INDEPENDENT_ORACLE")
                require(trace.get("status") == "completed" and
                        trace.get("returned") == 1 and trace.get("validated") == 1,
                        "SUCCESS_TRACE")
                row["status"] = "passed_return"
            except CodecError as caught:
                row["observed_error"] = caught.code
                if error is None or caught.code != error:
                    unexpected = caught
                    row["status"] = "unexpected_rejection"
                else:
                    report["expected_rejections"] += 1
                    if supplied_trace is None:
                        require(trace.get("status") == "rejected" and
                                trace.get("returned") == 0, "REJECTION_TRACE")
                    else:
                        require(cj(trace) == trace_before, "PREFLIGHT_TRACE_UNCHANGED")
                    row["status"] = "passed_rejection"
            except Exception as caught:
                unexpected = caught
                row["status"] = "unexpected_failure"
                row["observed_error_type"] = type(caught).__name__
            finally:
                after = cj(view(args))
                row["input_bytes_after"] = len(after)
                row["input_sha256_after"] = sha(after)
                row["input_unchanged"] = after == before
                row["trace"] = trace
                report["records"].append(row)
                report["aggregate_major_attempted"] += trace.get("major_attempted", 0)
            require(row["input_unchanged"], "INPUT_MUTATED")
            require(report["aggregate_major_attempted"] <= AGGREGATE_MAJOR_CAP,
                    "AGGREGATE_MAJOR_CAP")
            if unexpected is not None:
                raise unexpected
            report["validated_cases"] += 1
            return row.get("result")

        base = fixture(record())
        patch = expected_patch()
        one_center = [65536] + [0] * 127
        invoke("01_encode_n1_r0", encode_container,
               [record(), base[1], base[2], ["TEST_ONLY_CELL_0"], "7"],
               lambda r: {
                   "container_literal": base64.b64decode(r["container_b64"]) == base[0],
                   "roster_literal": r["roster_json_ascii"].encode("ascii") == base[3],
                   "scope_structure_only": r["scope"]["numeric_records_validated"] is False})
        invoke("02_decode_n1_r0", decode_container, base,
               lambda r: {"patch_literal": base64.b64decode(r["absolute_patches_f32_le_b64"]) == patch,
                          "center_literal": r["centers_q16"] == [one_center],
                          "radius_zero": r["radii_squared"] == ["0"],
                          "norm_literal": r["hidden_norm_units_2pow_minus298"] == [str(1 << 298)]})
        invoke("03_body_n1_r0", encode_gate_body, base,
               lambda r: {"body_literal": base64.b64decode(r["body_b64"]) == expected_body(1),
                          "bytes_552": r["body_bytes"] == 552,
                          "no_gate": r["scope"]["gate_implementation_present"] is False})
        sixtyfour = fixture(record() * 64)
        invoke("04_decode_n64_r0", decode_container, sixtyfour,
               lambda r: {"patch_literal": base64.b64decode(r["absolute_patches_f32_le_b64"]) == patch * 64,
                          "centers_literal": r["centers_q16"] == [one_center] * 64,
                          "words_24576": r["candidate_words"] == 24576,
                          "raw_bytes_98304": r["absolute_patch_bytes"] == 98304})
        invoke("05_body_n64_r0", encode_gate_body, sixtyfour,
               lambda r: {"body_literal": base64.b64decode(r["body_b64"]) == expected_body(64),
                          "bytes_33312": r["body_bytes"] == 33312})
        old = fixture(old_payload, parent=old_parent,
                      ids=["TEST_ONLY_LEGACY_" + str(i) for i in range(12)])
        invoke("06_original_v1_byte_wrap_only", encode_container,
               [old_payload, old_parent, old[2],
                ["TEST_ONLY_LEGACY_" + str(i) for i in range(12)], "7"],
               lambda r: {"entire_container_literal": base64.b64decode(r["container_b64"]) == old[0],
                          "old_6528_literal": base64.b64decode(r["container_b64"])[192:] == old_payload,
                          "new_total_6720": r["container_bytes"] == 6720,
                          "numeric_decode_false": r["scope"]["numeric_records_validated"] is False})
        appended_expected = fixture(old_payload + record(), parent=old_parent, generation="8",
                                    ids=["TEST_ONLY_LEGACY_" + str(i) for i in range(12)]
                                        + ["TEST_ONLY_NEW_12"])
        invoke("07_append_thirteenth_structure", append_container_structure,
               old + [record(), ["TEST_ONLY_NEW_12"]],
               lambda r: {"new_container_literal": base64.b64decode(r["container_b64"]) == appended_expected[0],
                          "old_prefix_literal": base64.b64decode(r["container_b64"])[192:6720] == old_payload,
                          "n13_generation8": r["n_cells"] == 13 and r["input_pins"]["generation"] == "8",
                          "no_geometry_or_CAS": r["scope"]["append_geometry_performed"] is False
                                               and r["scope"]["CAS_performed"] is False})

        tie_parent = [0] * 384
        tie_parent[0], tie_parent[128], tie_parent[127] = 0x3f800000, 0x3f800001, 0x80000000
        tie_delta = (0x3e70000000000000, 0x3e70000000000000, 0xb690000000000000)
        ties = fixture(record(delta=tie_delta), parent=struct.pack("<384I", *tie_parent))
        tie_words = [0] * 384
        tie_words[0], tie_words[128], tie_words[256] = 0x3f800000, 0x3f800002, 0x80000000
        tie_patch = struct.pack("<384I", *tie_words)
        invoke("08_ties_and_signed_zero", decode_container, ties,
               lambda r: {"complete_literal_words": base64.b64decode(r["absolute_patches_f32_le_b64"]) == tie_patch})
        sub = fixture(record(h=[1] + [0] * 127, delta=(0, 0, 0)))
        invoke("09_nonzero_subnormal_hidden_zero_center", decode_container, sub,
               lambda r: {"zero_patch": base64.b64decode(r["absolute_patches_f32_le_b64"]) == bytes(1536),
                          "zero_center": r["centers_q16"] == [[0] * 128],
                          "positive_norm_one": r["hidden_norm_units_2pow_minus298"] == ["1"]})
        legacy_synthetic = fixture(record(radius=1) * 12)
        invoke("10_synthetic_legacy12_export", export_legacy12, legacy_synthetic,
               lambda r: {"payload_literal": base64.b64decode(r["legacy_payload_b64"]) == record(radius=1) * 12,
                          "new_decode_patch_literal_hash": r["v2_decoded_patch_sha256"] == sha(patch * 12),
                          "old_V1_not_run": r["scope"]["old_V1_executed"] is False})
        huge_radius = fixture(record(radius=1 << 57))
        invoke("11_codec_radius_exact_cap", decode_container, huge_radius,
               lambda r: {"radius_2pow57": r["radii_squared"] == ["144115188075855872"],
                          "patch_unchanged": base64.b64decode(r["absolute_patches_f32_le_b64"]) == patch})
        gate_cap = fixture(record(radius=1 << 55))
        invoke("12_body_radius_exact_cap", encode_gate_body, gate_cap,
               lambda r: {"body_literal": base64.b64decode(r["body_b64"]) == expected_body(1, 1 << 55)})

        invoke("13_gate_radius_over_cap", encode_gate_body,
               fixture(record(radius=(1 << 55) + 1)), error="GATE_RADIUS_CAP")
        invoke("14_zero_radius_not_legacy_export", export_legacy12,
               fixture(record() * 12), error="LEGACY_REQUIRES_POSITIVE_RADIUS")
        invoke("15_encode_empty", encode_container,
               [b"", base[1], base[2], [], "7"], error="PAYLOAD_RECORD_COUNT")
        invoke("16_encode_n65", encode_container,
               [record() * 65, base[1], base[2],
                ["TEST_ONLY_CELL_" + str(i) for i in range(65)], "7"],
               error="PAYLOAD_CAP")
        invoke("17_short_header", decode_container,
               changed(base, 0, base[0][:191]), error="CONTAINER_HEADER_LENGTH")
        invoke("18_short_payload", decode_container,
               changed(base, 0, base[0][:-1]), error="CONTAINER_EXACT_LENGTH")
        invoke("19_trailing_byte", decode_container,
               changed(base, 0, base[0] + b"\0"), error="CONTAINER_EXACT_LENGTH")
        invoke("20_header_n65", decode_container, field(base, 16, 4, 65),
               error="N_CELLS")
        invoke("21_payload_length_u64_max", decode_container,
               field(base, 56, 8, (1 << 64) - 1), error="PAYLOAD_BYTES")
        invoke("22_unknown_flags", decode_container, field(base, 12, 4, 1),
               error="HEADER_FLAGS")
        duplicate_context = base[2][:-2] + b',"schema":"pft.cell-factor.common-context.v2"}\n'
        invoke("23_duplicate_context_key", decode_container,
               changed(base, 2, duplicate_context), error="JSON_DUPLICATE_KEY")
        bool_context = json.loads(base[2])
        bool_context["feature_dim"] = True
        invoke("24_bool_not_integer", decode_container,
               changed(base, 2, cj(bool_context)), error="CONTEXT_DIMENSION")
        extra_context = json.loads(base[2])
        extra_context["extra"] = "forbidden"
        invoke("25_extra_context_field", decode_container,
               changed(base, 2, cj(extra_context)), error="CONTEXT_FIELDS")
        invoke("26_depth_cap", decode_container,
               changed(base, 2, b"[[[[[[[0]]]]]]]\n"), error="JSON_DEPTH_CAP")

        wrong_parent_context = json.loads(base[2])
        wrong_parent_context["parent_rows_sha256"] = "0" * 64
        invoke("27_context_wrong_parent", decode_container,
               changed(base, 2, cj(wrong_parent_context)), error="CONTEXT_PARENT")
        two = fixture(record() * 2)
        duplicate_roster = json.loads(two[3])
        duplicate_roster["records"][1]["cell_id"] = duplicate_roster["records"][0]["cell_id"]
        invoke("28_roster_duplicate_id", decode_container,
               changed(two, 3, cj(duplicate_roster)), error="CELL_ID_DUPLICATE")
        bool_roster = json.loads(base[3])
        bool_roster["records"][0]["index"] = False
        invoke("29_roster_bool_index", decode_container,
               changed(base, 3, cj(bool_roster)), error="ROSTER_INDEX")
        extra_roster = json.loads(base[3])
        extra_roster["unknown"] = 0
        invoke("30_extra_roster_field", decode_container,
               changed(base, 3, cj(extra_roster)), error="ROSTER_FIELDS")
        generation_roster = json.loads(base[3])
        generation_roster["generation"] = "07"
        invoke("31_roster_generation_leading_zero", decode_container,
               changed(base, 3, cj(generation_roster)), error="ROSTER_GENERATION_TEXT")
        bad_expected = list(base)
        bad_expected[4] = dict(base[4], generation=7)
        invoke("32_expected_generation_not_string", decode_container,
               bad_expected, error="EXPECTED_GENERATION_TEXT")
        wrong_identity = list(base)
        wrong_identity[4] = dict(base[4], container_sha256="0" * 64)
        invoke("33_wrong_pinned_identity", decode_container,
               wrong_identity, error="INPUT_IDENTITY_container_sha256")
        nan_parent = struct.pack("<I", 0x7fc00000) + bytes(1532)
        invoke("34_parent_nan", decode_container,
               fixture(record(), parent=nan_parent), error="F32_NONFINITE")
        invoke("35_hidden_inf", decode_container,
               fixture(record(h=[0x7f800000] + [0] * 127)), error="HIDDEN_NONFINITE")
        invoke("36_delta_nan", decode_container,
               fixture(record(delta=(0x7ff8000000000000, 0, 0))), error="F64_NONFINITE")
        invoke("37_zero_hidden", decode_container,
               fixture(record(h=[0] * 128)), error="ZERO_PROTOTYPE")
        invoke("38_hidden_outside_domain", decode_container,
               fixture(record(h=[0x43800001] + [0] * 127)), error="HIDDEN_DOMAIN")
        invoke("39_codec_radius_over_cap", decode_container,
               fixture(record(radius=(1 << 57) + 1)), error="CODEC_RADIUS_RANGE")
        invoke("40_finite_delta_weight_overflow", decode_container,
               fixture(record(delta=(0x7fefffffffffffff, 0, 0))), error="F32_OVERFLOW")
        invoke("41_append_old_id", append_container_structure,
               base + [record(), ["TEST_ONLY_CELL_0"]], error="APPEND_OLD_ID")
        max_gen = fixture(record(), generation="18446744073709551615")
        invoke("42_append_generation_overflow", append_container_structure,
               max_gen + [record(), ["TEST_ONLY_NEW_1"]], error="GENERATION_OVERFLOW")
        invoke("43_append_n64_capacity", append_container_structure,
               sixtyfour + [record(), ["TEST_ONLY_NEW_64"]], error="APPEND_CELL_CAP")
        invoke("44_nonempty_trace_preflight", decode_container,
               base, error="TRACE_NOT_EMPTY_DICT", supplied_trace={"preexisting": 1})
        invoke("45_encode_u64_generation_overflow", encode_container,
               [record(), base[1], base[2], ["TEST_ONLY_CELL_0"], "18446744073709551616"],
               error="GENERATION_TEXT")
        invoke("46_context_raw_byte_cap", decode_container,
               changed(base, 2, b" " * 65537), error="CONTEXT_CAP")

        require(report["public_calls_attempted"] == EXPECTED_CALLS, "FINAL_CALL_COUNT")
        require(report["api_returned"] == EXPECTED_RETURNS, "FINAL_RETURN_COUNT")
        require(report["expected_rejections"] == EXPECTED_REJECTIONS, "FINAL_REJECTION_COUNT")
        require(report["validated_cases"] == EXPECTED_CALLS, "FINAL_VALIDATION_COUNT")
        report["status"] = "passed"
        report["scope"] = {
            "new_version_finite_qualification_only": True,
            "legacy_real_payload_byte_wrap_only": True,
            "legacy_real_patch_numeric_redecode": False,
            "old_V1_executed": False, "old_suite_executed": False,
            "native_or_model_verified": False, "gate_Core_implemented": False,
            "production_CAS_or_adoption": False,
        }
        return report
    except Exception as error:
        report["status"] = "failed"
        report["error_type"] = type(error).__name__
        report["error_code"] = error.code if isinstance(error, CodecError) else None
        raise


def main():
    report = {}
    exit_code = 1
    try:
        raw = sys.stdin.buffer.read(LEGACY_INPUT_BYTES + 1)
        run_qualification(raw, report)
        exit_code = 0
    except Exception as error:
        if not report:
            report = {"schema": "pft.cell-factor.v2.qualification",
                      "status": "failed_before_report",
                      "error_type": type(error).__name__}
    encoded = cj(report)
    if len(encoded) > REPORT_CAP:
        encoded = cj({
            "schema": "pft.cell-factor.v2.qualification",
            "status": "failed_report_cap",
            "full_result_retained": False, "observed_report_bytes": len(encoded),
            "public_calls_attempted": report.get("public_calls_attempted", 0),
            "original_status": report.get("status"),
        })
        exit_code = 1
    sys.stdout.buffer.write(encoded)
    sys.stdout.buffer.flush()
    return exit_code


if __name__ == "__main__":
    raise SystemExit(main())
