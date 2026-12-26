"""Fixed saved-result comparison only. Never calls a JS/Python projection or an oracle."""
import json
import re
from byte_inputs import require

HEX64 = re.compile(r"^[0-9a-f]{16}$")
DEC = re.compile(r"^(0|[1-9][0-9]*)$")
CORE_BLOB = "7731c5f071d09e0790e736f38504d6e1ee09573b"
FIXTURE_SHA = "9dfd11fada3ae6a82262a954c7aa0e4d732704a4d657657b90f7518aa72bb266"
NATIVE_ERRORS = {"score_bound": "ScoreBound", "nonfinite_score": "NonFinite",
                 "work_budget": "WorkBudget"}
WORK_FIELDS = ("limb_visits", "limb_limit", "additions", "negations", "comparisons",
               "shifts", "small_divisions", "hamilton_increments", "decode_returns")


def decode(raw):
    def pairs(items):
        out = {}
        for key, value in items:
            require(key not in out, "duplicate_JSON_key")
            out[key] = value
        return out
    def constant(value):
        raise ValueError("nonfinite_JSON:" + value)
    return json.loads(raw, object_pairs_hook=pairs, parse_constant=constant)


def gate(record, ok, name):
    record["checks_attempted"] += 1
    require(ok, name)
    record["checks_passed"] += 1


def wire_words(value):
    if (type(value) is not list or len(value) != 4 or
            not all(type(x) is str and HEX64.fullmatch(x) for x in value)):
        raise ValueError("four_canonical_u64_words")
    return [int(x, 16) for x in value]


def render_cases(cases):
    rows = []
    for case in cases:
        inp = case["input"]
        data = []
        for word in inp["words"]:
            raw = bytes.fromhex(word)[::-1]
            data.append("[" + ", ".join("0x%02x" % b for b in raw) + "]")
        error = case["expected"]["error"]
        rust_error = "None" if error is None else "Some(Reject::%s)" % NATIVE_ERRORS[error]
        limit = 0 if case["id"] == "C26_budget_prefix" else 8192
        rows.append('    Case { id: "%s", source_case: %d, bytes: [%s], words: [%s], '
                    'limb_limit: %d, expected_error: %s },' % (
            case["id"], int(case["id"][1:3]), ", ".join(data),
            ", ".join('"' + w + '"' for w in inp["words"]), limit, rust_error))
    return ("// Exact frozen C01..C23,C26 inputs; C24/C25 are outer-only, not representable here.\n"
            "// Source bit words are serialized as eight original little-endian bytes without F64 conversion.\n"
            "const CASES: [Case; 24] = [\n" + "\n".join(rows) + "\n];\n").encode()


def prepare(fixtures, original_input, saved, case_source, record):
    record.update(schema="hepta.q52-native.adapter-admission.v1", complete=False,
                  checks_attempted=0, checks_passed=0, typed=[], wire_rejected=[],
                  native_calls=0, JS_calls=0, reference_calls=0, first_error=None)
    try:
        gate(record, fixtures["schema"] == "hepta.exact-f64-simplex-q52.fixtures.v1"
             and fixtures["case_count"] == len(fixtures["cases"]) == 26, "original_26_fixture_table")
        gate(record, original_input["fixtures"] == fixtures and
             original_input["binding"]["Rust_blob"] == CORE_BLOB and
             original_input["binding"]["fixtures_sha256"] == FIXTURE_SHA and
             saved["binding"] == original_input["binding"], "original_execution_input_join")
        gate(record, saved["passed"] is True and saved["first_error"] is None
             and saved["candidate_started"] == saved["candidate_returned"] == 26
             and saved["checks"] == 275 and len(saved["records"]) == 26,
             "accepted_original_single_JS_result_only_read")
        typed = []
        for case, old in zip(fixtures["cases"], saved["records"]):
            gate(record, case["id"] == old["id"], "fixed_case_order")
            words = case["input"]["words"]
            try:
                wire_words(words)
            except ValueError as exc:
                gate(record, case["id"] in ("C24_shape", "C25_word_format")
                     and str(exc) == "four_canonical_u64_words"
                     and case["expected"]["error"] == old["candidate"]["first_error"]["message"]
                     == "four_canonical_u64_words", "two_outer_wire_rejections")
                record["wire_rejected"].append({"id": case["id"], "input": case["input"],
                    "first_error": str(exc), "native_attempts": 0, "native_returns": 0})
                continue
            gate(record, case["id"] not in ("C24_shape", "C25_word_format")
                 and old["candidate"]["prefix"]["words"] == words, "typed_original_bit_words")
            gate(record, old["candidate"]["complete"] is case["expected"]["complete"]
                 and old["candidate"]["counts"] == case["expected"]["counts"]
                 and old["oracle"]["complete"] is case["expected"]["oracle_complete"],
                 "frozen_expected_matches_original_saved_result")
            if case["expected"]["complete"]:
                gate(record, old["oracle"]["counts"] == old["candidate"]["counts"]
                     and old["candidate"]["prefix"]["rho"] == case["expected"]["rho"],
                     "original_success_oracle_and_manual_counts")
            else:
                gate(record, old["candidate"]["first_error"]["message"] == case["expected"]["error"],
                     "original_expected_rejection")
            typed.append(case)
            record["typed"].append({"id": case["id"], "input_words": words,
                "input_le_hex": b"".join(bytes.fromhex(w)[::-1] for w in words).hex(),
                "JS_step_limit": case["input"]["step_limit"],
                "Rust_limb_limit": 0 if case["id"] == "C26_budget_prefix" else 8192,
                "expected_native_error": NATIVE_ERRORS.get(case["expected"]["error"])})
        gate(record, len(typed) == 24 and [x["id"] for x in record["wire_rejected"]] ==
             ["C24_shape", "C25_word_format"], "24_native_two_outer_no_extra_cases")
        gate(record, case_source == render_cases(typed), "exact_frozen_native_table_byte_render")
        record["complete"] = True
        return typed
    except BaseException as exc:
        record["first_error"] = {"type": type(exc).__name__, "message": str(exc)}
        raise


def signed_limbs(value):
    require(type(value) is list and len(value) == 18 and
            all(type(x) is str and HEX64.fullmatch(x) for x in value), "exact_18_hex_limbs")
    total = sum(int(word, 16) << (64 * index) for index, word in enumerate(value))
    return total - (1 << 1152) if int(value[-1], 16) >> 63 else total


def decimal(value):
    require(type(value) is str and len(value) <= 16 and DEC.fullmatch(value), "canonical_unsigned_decimal")
    return int(value)


def compare(raw, typed, saved, report):
    report.update(schema="hepta.q52-native.saved-comparison.v1", complete=False,
                  checks_attempted=0, checks_passed=0, parsed_lines=[], cases=[],
                  first_error=None, completed=0, expected_rejected=0)
    try:
        gate(report, len(raw) <= 512 << 10 and raw.endswith(b"\n"), "whole_bounded_native_stdout")
        lines = raw.splitlines()
        gate(report, len(lines) == 50 and all(0 < len(x) <= 16384 for x in lines),
             "24_attempt_return_pairs_and_two_markers")
        for line in lines:
            report["parsed_lines"].append(decode(line))
        all_rows = report["parsed_lines"]
        first = all_rows[0]
        gate(report, first == {"schema": "hepta.q52-native.start.v1", "typed_cases": 24,
             "wire_only_cases": 2, "endianness": "little", "core_float_operations": 0,
             "core_source": CORE_BLOB}, "native_start_exact")
        old_by_id = {x["id"]: x for x in saved["records"]}
        totals = {k: 0 for k in WORK_FIELDS}
        for index, case in enumerate(typed):
            attempt, returned = all_rows[1+2*index:3+2*index]
            old = old_by_id[case["id"]]
            candidate, oracle = old["candidate"], old["oracle"]
            limit = 0 if case["id"] == "C26_budget_prefix" else 8192
            word_list = case["input"]["words"]
            gate(report, attempt == {"schema": "hepta.q52-native.attempt.v1",
                "id": case["id"], "source_case": int(case["id"][1:3]),
                "input_words": word_list,
                "input_le_hex": b"".join(bytes.fromhex(w)[::-1] for w in word_list).hex(),
                "limb_limit": limit}, "exact_u64_and_little_endian_bytes")
            gate(report, set(returned) == {"schema", "id", "source_case", "receipt"} and
                 returned["schema"] == "hepta.q52-native.return.v1" and
                 returned["id"] == case["id"] and returned["source_case"] == int(case["id"][1:3]),
                 "matching_native_return")
            r = returned["receipt"]
            row = {"id": case["id"], "checked": False, "native": r,
                   "JS_logical_work_reference": candidate["work"]}
            report["cases"].append(row)
            gate(report, set(r) == {"input_words", "complete", "first_error", "phase",
                 "work", "prefix", "output"} and r["input_words"] == word_list
                 and r["complete"] is case["expected"]["complete"]
                 and r["first_error"] == NATIVE_ERRORS.get(case["expected"]["error"]),
                 "whole_native_status_and_input")
            w, p = r["work"], r["prefix"]
            gate(report, set(w) == set(WORK_FIELDS) and
                 all(type(w[k]) is int and 0 <= w[k] <= 8192 for k in WORK_FIELDS)
                 and w["limb_limit"] == limit and w["limb_visits"] <= limit,
                 "actual_Rust_work_units_bounded")
            gate(report, set(p) == {"decoded", "order", "active_tests", "rho",
                 "numerators", "floors", "remainders", "remainder_order"}, "complete_prefix_fields")
            if r["complete"]:
                gate(report, r["phase"] == "Complete" and type(r["output"]) is dict
                     and set(r["output"]) == {"counts", "rho", "active_mask"},
                     "complete_output_only_after_verification")
                result = r["output"]
                gate(report, result["counts"] == candidate["counts"] == oracle["counts"] ==
                     case["expected"]["counts"] and result["rho"] == p["rho"] ==
                     candidate["prefix"]["rho"] == case["expected"]["rho"]
                     and result["active_mask"] == sum(1 << i for i in oracle["active_set"]),
                     "original_saved_counts_rho_and_active_set")
                gate(report, sum(decimal(x) for x in result["counts"]) == 1 << 52,
                     "exact_Q52_mass")
                prior = candidate["prefix"]
                gate(report, p["order"] == prior["order"]
                     and p["active_tests"] == [a["active"] for a in prior["active"]]
                     and p["floors"] == prior["floors"]
                     and p["remainder_order"] == prior["remainder_order"],
                     "stable_active_and_Hamilton_prefix")
                for name in ("decoded", "numerators", "remainders"):
                    gate(report, type(p[name]) is list and len(p[name]) == 4
                         and [signed_limbs(x) for x in p[name]] == [int(x) for x in prior[name]],
                         "saved_signed_integer_prefix:" + name)
                increments = sum(decimal(x) for x in result["counts"]) - sum(decimal(x) for x in p["floors"])
                gate(report, w["decode_returns"] == w["small_divisions"] == 4
                     and w["shifts"] == 20 and w["additions"] == 38 + 5 * p["rho"]
                     and 16 <= w["negations"] <= 28 and 35 <= w["comparisons"] <= 41
                     and 0 < w["limb_visits"] <= 2390
                     and w["hamilton_increments"] == increments ==
                     candidate["work"]["hamilton_increments"] and 0 <= increments <= 3,
                     "source_derived_Rust_counters_not_JS_steps")
                report["completed"] += 1
            else:
                gate(report, r["output"] is None and p == {
                    "decoded": [None]*4, "order": None, "active_tests": [None]*4, "rho": 0,
                    "numerators": [None]*4, "floors": [None]*4, "remainders": [None]*4,
                    "remainder_order": None}, "empty_only_completed_prefix_on_fixed_reject")
                expected_work = {k: 0 for k in WORK_FIELDS}
                expected_work["limb_limit"] = limit
                if case["id"] == "C26_budget_prefix":
                    expected_work["shifts"] = 1
                    gate(report, r["phase"] == "Decode", "zero_limb_budget_decode_entry")
                else:
                    gate(report, r["phase"] == "Admission", "invalid_data_before_decode")
                gate(report, w == expected_work, "fixed_rejection_exact_Rust_work")
                report["expected_rejected"] += 1
            for k in WORK_FIELDS:
                totals[k] += w[k]
            row["checked"] = True
        gate(report, all_rows[-1] == {"schema": "hepta.q52-native.terminal.v1",
            "complete": True, "first_error": None, "started": 24, "returned": 24,
            "completed": 19, "expected_rejected": 5, "adapter_only_native_calls": 0,
            "qualification_verified_by_outer": False}, "complete_single_harness_no_retry")
        gate(report, report["completed"] == 19 and report["expected_rejected"] == 5,
             "full_frozen_24_verdicts")
        report["Rust_work_sum"] = totals
        report["JS_steps_are_not_Rust_limb_visits"] = True
        report["complete"] = True
    except BaseException as exc:
        report["first_error"] = {"type": type(exc).__name__, "message": str(exc)}
        raise
