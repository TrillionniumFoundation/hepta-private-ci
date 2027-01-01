"""SOURCE_ONLY data export; no adapter, solver, file, process, or HIA calls.

Execution acceptance is supplied by a separately pinned caller record. Hashes
bind bytes; they do not establish a physical model, tariff, or execution.
"""
import hashlib
import json

OPERATION = "ndu-nonlinear-fee-gate-saved8-282018-r388-v1"
RESULT_PIN = {"bytes": 121167, "sha256":
              "80a29c4081e3c5c173f3a37154b0d394ce8a49bb9998c5a89db41e6f1a96cf2f"}
FREEZE_PIN = {"bytes": 3237, "sha256":
              "f7ae918df547418ba3ae90d55deed3e7d1640f791dc3728fbdc019b9b83cd847"}
INPUT_PIN = {"bytes": 12320, "sha256":
             "7870ca5a696f1a59dbf31a59d4d7c5bac61c574ec69a9552c3d8ee6615454137"}
WORKLOAD_PIN = {"bytes": 916, "sha256":
                "f8f5fab3d1d5fe96e1041a50587000e22db4323fb4046cbedaed8bd505e652ba"}
ROOT_JOIN_PIN = {"bytes": 3502, "sha256":
                 "5e4df331d7de4d2e99931051d6d0245647d47a7b435fa8b37523e0135f49849b"}
U64_MAX = (1 << 64) - 1
ZERO = {"numerator_hex": "0x0", "denominator_hex": "0x1"}
SCALE = {"numerator_hex": "0x2000000000000000", "denominator_hex": "0x1"}
WORDS = (
    ("135107988821114880", "0", "0"), ("0", "0", "0"),
    ("40459828920048544", "0", "0"), ("801702359132512359", "0", "0"),
    ("40459828920048544", "0", "0"),
    ("40459828920048544", "0", "288230376151711744"),
    ("0", "0", "4611686018427387904"), ("0", "0", "0"),
)
DECISIONS = (True, False, True, True, True, False, False, False)


def require(condition, message):
    if not condition:
        raise ValueError(message)


def pin_shape(value):
    require(type(value) is dict and set(value) == {"bytes", "sha256"} and
            type(value["bytes"]) is int and value["bytes"] >= 0 and
            type(value["sha256"]) is str and len(value["sha256"]) == 64 and
            all(c in "0123456789abcdef" for c in value["sha256"]), "exact byte pin required")


def observe(raw, expected, cap, label, journal):
    require(type(raw) is bytes and 0 < len(raw) <= cap, label + ": bounded original bytes")
    actual = {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}
    journal["input_pins"][label] = actual
    pin_shape(expected)
    require(actual == expected, label + ": complete byte identity mismatch")
    return actual


def reject_float(text):
    raise ValueError("floating or nonfinite JSON number is not an exact input")


def integer(text):
    require(len(text) <= 2500, "JSON integer text cap")
    value = int(text)
    require(abs(value).bit_length() <= 8192, "JSON integer bit cap")
    return value


def unique_object(pairs):
    result = {}
    for name, value in pairs:
        require(name not in result, "duplicate JSON key")
        result[name] = value
    return result


def parse(raw):
    value = json.loads(raw, parse_int=integer, parse_float=reject_float,
                       parse_constant=reject_float, object_pairs_hook=unique_object)
    stack, count = [(value, 0)], 0
    while stack:
        item, depth = stack.pop()
        count += 1
        require(count <= 250000 and depth <= 64, "bounded parsed JSON tree")
        if type(item) is dict:
            require(all(type(k) is str and len(k) <= 256 for k in item), "bounded JSON keys")
            stack.extend((v, depth + 1) for v in item.values())
        elif type(item) is list:
            stack.extend((v, depth + 1) for v in item)
        elif type(item) is str:
            require(len(item) <= 131072, "bounded JSON string")
        else:
            require(item is None or type(item) in (bool, int), "JSON primitive type")
    return value


def count_is(value, expected, label):
    require(type(value) is int and value == expected, label + ": exact count")


def check_case(row, workload_row, expected, index, prefix):
    ident = "N%02d" % (index + 1)
    count_is(row.get("index"), index, "case index")
    require(row.get("id") == expected["id"] == ident and
            row.get("entered") is True and row.get("returned") is True and
            row.get("status") == "MAPPED_DECLARED_MODEL_ONLY", "complete ordered saved case")
    output = row["output"]
    prefix["saved_output"] = output
    consumer, mapping = row["consumer"], row["consumer"]["mapping"]
    require(consumer["status"] == mapping["status"] == "COMPLETE" and
            consumer["first_error"] is None and mapping["first_error"] is None and
            consumer["result"] == mapping["result"] == output, "saved output/mapping identity")
    require(output["binding"] == mapping["context"] == expected["context"] and
            output["projection"] == mapping["projection"], "same saved model and pre-H projection")
    for name in ("physical_generator_admitted", "physical_cost_model_admitted",
                 "native_execution_performed", "native_identity_admitted",
                 "deployment_authorized", "global_optimum_claimed",
                 "kernel_numerical_acceptance_recomputed"):
        require(output.get(name) is False, "missing bridge must remain false: " + name)
    require(output.get("relative_zero_is_not_the_absolute_baseline_utility") is True and
            output.get("gate_false_does_not_prove_nonimprovement") is True, "relative-gain scope")
    packet = output["adapter"]
    require(packet.get("schema") == "hepta.ndu.exact-fee-gate-input.v1" and
            packet.get("native_execution_performed") is False and
            packet.get("actual_model_law_or_tariff_admitted") is False, "saved adapter scope")
    require(tuple(packet["arguments_decimal_strings"]) == tuple(expected["expected_words"]) ==
            WORDS[index] and packet["unit_id"] == expected["context"]["unit_id"] and
            packet["payment_phase"] == expected["context"]["payment_phase"], "saved exact words and units")
    require(packet["input"]["baseline_upper"] == packet["input"]["common_shift"] == ZERO and
            packet["input"]["scale"] == SCALE and packet["rounding_loss"] == ZERO and
            packet["outward_errors"] == [ZERO, ZERO, ZERO], "unchanged exact saved8 scaling")
    require(type(workload_row) is dict and set(workload_row) == {"function", "arguments", "expected"}
            and workload_row["function"] == "ndu_gate", "unchanged scalar HIA function")
    words = workload_row["arguments"]
    require(type(words) is list and len(words) == 3 and
            all(type(x) is int and 0 <= x <= U64_MAX for x in words), "three exact u64 arguments")
    prefix["observed_arguments_decimal_strings"] = [str(x) for x in words]
    require(tuple(str(x) for x in words) == WORDS[index], "workload words match saved packet")
    result = workload_row["expected"]
    require(type(result) is dict and set(result) == {"status", "values"} and
            result["status"] == "returned" and type(result["values"]) is list and
            len(result["values"]) == 1 and type(result["values"][0]) is bool,
            "one exact expected Boolean")
    decision = words[0] > words[1] + words[2]
    require(result["values"][0] is decision and expected["expected_decision"] is decision and
            packet["expected_integer_decision"] is decision and
            output["integer_gate_expected"] is decision and decision is DECISIONS[index],
            "saved integer predicate and expected output join")
    prefix.update(status="INTEGER_AND_SAVED_FIELDS_JOINED", expected_bool=decision, integer_predicate_checks=1,
                  adapter_calls=0, native_calls=0)
    return {"id": ident, "function": "ndu_gate", "arguments_decimal_strings": list(WORDS[index]),
            "expected_bool": decision, "binding": output["binding"], "projection": output["projection"]}


def check_owner(root_join, result, freeze, contract):
    require(root_join.get("schema") == "hepta.saved8-fee-gate.root-actual-join.v1" and
            root_join.get("status") == "PASS" and root_join["operation_key"] == OPERATION and
            root_join["actual"] == RESULT_PIN and root_join["freeze"] == FREEZE_PIN and
            root_join["workload"] == WORKLOAD_PIN, "independently accepted actual and freeze")
    count_is(root_join.get("outer_and_child_exit"), 0, "outer and child exit")
    for name in ("complete_source_before_after_equal", "complete_input_before_use_after_equal",
                 "interpreter_before_after_current_equal", "complete_dual_streams", "fixed_rounding_loss_zero"):
        require(root_join.get(name) is True, "accepted evidence missing: " + name)
    for name in ("actual_generator_or_physical_cost_admission", "native_execution",
                 "workload_has_explicit_repetition_settings"):
        require(root_join.get(name) is False, "root join scope: " + name)
    require(result.get("schema") == "hepta.nonlinear-fee-gate.saved8.local-actual.v1" and
            result.get("operation_key") == OPERATION and result.get("status") == "PASS" and
            result.get("first_error") is None and result.get("secondary_errors") == [],
            "complete saved8 owner result required")
    require(freeze.get("operation_key") == OPERATION, "frozen saved8 operation")
    require(result["sources_before"] == result["sources_after"] == freeze["files"] and
            result["inputs_before"] == result["inputs_used"] == result["inputs_after"] ==
            freeze["inputs"] and result["interpreter_before"] == result["interpreter_after"] ==
            freeze["interpreter"]["pin"], "complete saved8 source/input/interpreter join")
    require(root_join["original_nonlinear_result"] == contract["result_pin"] and
            root_join["original_saved_acceptance"] == contract["root_saved_join_pin"],
            "upstream actual and prior root acceptance identities")
    for name in ("new_model_calls", "provider_calls", "new_H_calls", "new_risk_calls",
                 "new_isqrt_calls", "old_qualification_calls"):
        count_is(result.get(name), 0, name)
    require(result.get("actual_generator_admitted") is False and
            result.get("HIA_execution") is False, "saved8 does not establish physical or HIA admission")


def export_saved8(result_raw, root_join_raw, run_freeze_raw, input_contract_raw, journal):
    """Caller retains every raw input before entry and this journal on failure."""
    require(type(journal) is dict and not journal, "fresh caller-owned exporter journal")
    journal.update(schema="hepta.saved8.hia.export-journal.v1", status="STARTED",
                   stage="BYTE_IDENTITIES", entered=1, returned=0, first_error=None,
                   input_pins={}, cases=[], current_case=None, result=None)
    try:
        observe(result_raw, RESULT_PIN, 2 << 20, "saved8_result", journal)
        observe(root_join_raw, ROOT_JOIN_PIN, 65536, "independent_root_join", journal)
        observe(run_freeze_raw, FREEZE_PIN, 65536, "saved8_run_freeze", journal)
        observe(input_contract_raw, INPUT_PIN, 65536, "saved8_input_contract", journal)
        journal["stage"] = "ACCEPTANCE_AND_OWNER_JOIN"
        result, root_join = parse(result_raw), parse(root_join_raw)
        freeze, contract = parse(run_freeze_raw), parse(input_contract_raw)
        require(all(type(x) is dict for x in (result, root_join, freeze, contract)), "four root objects")
        check_owner(root_join, result, freeze, contract)
        q = result["qualification"]
        require(q.get("schema") == "hepta.nonlinear-fee-gate.saved-fixed8.v1" and
                q.get("status") == "PASS" and q.get("first_error") is None and
                q.get("current_case") is None and q.get("contract") == contract,
                "complete exact saved8 qualification and input contract")
        count_is(q.get("entered"), 8, "saved8 entered")
        count_is(q.get("returned"), 8, "saved8 returned")
        require(all(type(x) is list and len(x) == 8 for x in
                    (q["cases"], contract["cases"], root_join["rows"])), "eight retained cases")
        summary = q["summary"]
        expected_counts = {"saved_consumer_calls_entered": 8, "saved_consumer_calls_returned": 8,
                           "explicit_pack_calls": 8, "record_internal_pack_calls": 8,
                           "workload_internal_pack_calls": 8, "total_pack_calls": 24,
                           "integer_true": 4, "integer_false": 4, "risk_calls": 0, "H_calls": 0,
                           "isqrt_calls": 0, "model_calls": 0, "provider_calls": 0,
                           "native_calls": 0, "old_qualification_calls": 0}
        for name, number in expected_counts.items():
            count_is(summary.get(name), number, name)
        require(summary.get("rounding_loss_all_zero") is True and
                summary.get("input_RESULT_not_regenerated") is True and
                summary.get("physical_admission_established") is False, "saved8 summary scope")
        original = q["workload_utf8"]
        require(type(original) is str, "saved workload string required")
        original_raw = original.encode("utf-8")
        original_pin = observe(original_raw, WORKLOAD_PIN, 65536, "saved_workload", journal)
        require(q["workload_pin"] == original_pin, "owner stored workload pin")
        workload = parse(original_raw)
        require(type(workload) is dict and set(workload) == {"schema", "cases"} and
                workload["schema"] == "hepta.hia.agent.workload.v1" and
                type(workload["cases"]) is list and len(workload["cases"]) == 8,
                "exact original workload shape; no implicit run-count assumption")
        journal["stage"] = "EIGHT_CASE_JOIN"
        call_rows = []
        for index, (row, wrow, expected, accepted) in enumerate(zip(
                q["cases"], workload["cases"], contract["cases"], root_join["rows"])):
            journal["current_case"] = index
            item = {"index": index, "id": "N%02d" % (index + 1), "status": "STARTED",
                    "saved_output": None, "observed_arguments_decimal_strings": None}
            journal["cases"].append(item)
            joined = check_case(row, wrow, expected, index, item)
            require(accepted["id"] == joined["id"] and accepted["decision"] is joined["expected_bool"]
                    and accepted["arguments_decimal_strings"] == joined["arguments_decimal_strings"],
                    "same independently accepted row")
            item["status"] = "JOINED"
            joined["root_accepted_signed_transported_lower"] = accepted["signed_transported_lower"]
            call_rows.append(joined)
        journal["stage"] = "EXPLICIT_RUN_COUNTS"
        normal = {"schema": workload["schema"], "cases": workload["cases"],
                  "warmup_iterations": 0, "repetitions": 1}
        text = json.dumps(normal, ensure_ascii=True, separators=(",", ":"), allow_nan=False) + "\n"
        encoded = text.encode("ascii")
        require(len(encoded) <= 65536, "normal workload byte cap")
        normal_pin = {"bytes": len(encoded), "sha256": hashlib.sha256(encoded).hexdigest()}
        out = {"schema": "hepta.saved8.hia.data-handoff.v1", "status": "READY_FOR_NORMAL_HIA_ADMISSION",
               "source_operation": OPERATION, "source_result_pin": RESULT_PIN,
               "independent_root_join_pin": ROOT_JOIN_PIN, "saved_workload_pin": original_pin,
               "saved_workload_utf8": original, "normal_workload_pin": normal_pin,
               "normal_workload_utf8": text, "call_rows": call_rows,
               "exact_case_values_preserved": True,
               "new_run_fields": {"warmup_iterations": 0, "repetitions": 1},
               "planned_case_count": 8, "planned_native_calls_for_two_arms": 16,
               "planned_vm_observations_for_two_arms": 16, "new_integer_predicate_checks": 8,
               "adapter_calls": 0, "risk_calls": 0, "H_calls": 0, "model_calls": 0,
               "provider_calls": 0, "native_calls": 0, "old_qualification_calls": 0,
               "old_context_reusable_for_new_workload": False,
               "new_normal_context_and_receipts_admitted": False,
               "physical_generator_admitted": False, "physical_cost_model_admitted": False,
               "deployment_authorized": False, "global_optimum_claimed": False}
        require(len(json.dumps(out, ensure_ascii=True, separators=(",", ":"), allow_nan=False).encode())
                <= 512 << 10, "complete handoff output cap")
        journal.update(status="COMPLETE", stage="RETURN", returned=1, current_case=None, result=out)
        return out
    except BaseException as error:
        try:
            journal.update(status="FAILED", first_error={"class": type(error).__name__,
                                                         "message": str(error)[:4096]})
        except BaseException as secondary:
            try:
                error.add_note("handoff prefix retention also failed: " + type(secondary).__name__)
            except BaseException:
                pass
        raise
