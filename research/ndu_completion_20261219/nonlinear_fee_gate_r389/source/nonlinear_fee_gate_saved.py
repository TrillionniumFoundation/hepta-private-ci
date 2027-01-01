"""Read-only, H0 consumer of one separately accepted fixed16 RESULT byte string.

No file, network, provider, model, or subprocess operations occur here. A caller
must independently accept the original execution and supply its exact pins;
hash equality binds those bytes but is not a proof of the execution or premises.
"""
import hashlib
import json

from nonlinear_fee_gate import map_kernel_witness, require

RESULT_CAP = 64 << 20


def reject_number(text):
    raise ValueError("saved result requires exact integer/string numbers")


def integer(text):
    require(len(text) <= 2500, "saved integer text cap")
    value = int(text)
    require(abs(value).bit_length() <= 8192, "saved integer bit cap")
    return value


def unique_object(pairs):
    result = {}
    for key, value in pairs:
        require(key not in result, "duplicate saved JSON key")
        result[key] = value
    return result


def pin_shape(pin):
    require(type(pin) is dict and set(pin) == {"bytes", "sha256"} and
            type(pin["bytes"]) is int and pin["bytes"] >= 0 and
            type(pin["sha256"]) is str and len(pin["sha256"]) == 64 and
            all(c in "0123456789abcdef" for c in pin["sha256"]), "exact expected pin")


def consume_saved_result(raw, result_pin, source_pins, interpreter_pin, operation_key,
                         case_id, context, scale, journal):
    require(type(journal) is dict and not journal, "fresh saved-consumer journal required")
    journal.update(schema="hepta.nonlinear-fee-gate.saved-consumer.v1",
                   status="STARTED", stage="RAW_IDENTITY", first_error=None,
                   raw_pin=None, selected_case=None, mapping={}, result=None)
    try:
        require(type(raw) is bytes and 0 < len(raw) <= RESULT_CAP, "bounded original RESULT bytes")
        observed = {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}
        journal["raw_pin"] = observed
        pin_shape(result_pin)
        require(observed == result_pin, "original RESULT pin mismatch")
        require(type(source_pins) is dict and 1 <= len(source_pins) <= 24,
                "complete frozen source-pin map required")
        for name, pin in source_pins.items():
            require(type(name) is str and 0 < len(name) <= 256, "bounded source name")
            pin_shape(pin)
        pin_shape(interpreter_pin)
        require(type(operation_key) is str and 0 < len(operation_key) <= 160,
                "explicit independently accepted operation key")
        require(type(case_id) is str and case_id in tuple("N%02d" % i for i in range(1, 9)),
                "one successful fixed16 case required")
        journal["stage"] = "JSON_AND_OWNER_JOIN"
        root = json.loads(raw, parse_float=reject_number, parse_constant=reject_number,
                          parse_int=integer, object_pairs_hook=unique_object)
        require(type(root) is dict and root.get("schema") ==
                "hepta.nonlinear-history.fixed16.local-actual.v1" and
                root.get("operation_key") == operation_key and root.get("status") == "PASS" and
                root.get("first_error") is None and root.get("secondary_errors") == [],
                "complete accepted owner RESULT required")
        require(root["sources_before"] == root["sources_after"] == source_pins and
                root["interpreter_before"] == root["interpreter_after"] == interpreter_pin,
                "full source and interpreter identity join")
        require(root.get("actual_generator_admitted") is False and root.get("HIA_execution") is False
                and type(root.get("new_model_calls")) is int and root["new_model_calls"] == 0
                and type(root.get("provider_calls")) is int and root["provider_calls"] == 0,
                "saved mathematical scope must remain restricted")
        q = root["qualification"]
        require(type(q) is dict and q.get("schema") == "hepta.nonlinear-history.fixed16.v1" and
                q.get("status") == "PASS" and q.get("first_error") is None and
                q.get("final_retention_error") is None and q.get("current_case_index") is None,
                "completed fixed16 qualification required")
        cases = q["cases"]
        require(type(cases) is list and len(cases) == 16 and
                [c["id"] for c in cases] == ["N%02d" % i for i in range(1, 9)] +
                ["X%02d" % i for i in range(1, 9)], "complete original case order")
        index = int(case_id[1:])-1
        row = cases[index]
        journal["selected_case"] = {"id": case_id, "index": index}
        require(row["index"] == index and row["status"] == "CERTIFIED" and
                row["candidate_entered"] is True and row["candidate_returned"] is True and
                row["candidate_exception"] is None, "certified returned case required")
        require(row["input"]["id"] == case_id, "saved input case identity")
        journal["stage"] = "MAPPING"
        packet, output = map_kernel_witness(row["input"]["problem"], row["candidate_journal"],
                                           context, scale, journal["mapping"])
        journal.update(status="COMPLETE", stage="RETURN", result=output,
                       execution_acceptance_recomputed=False,
                       expected_pins_are_caller_trust_inputs=True,
                       physical_generator_admitted=False, native_execution_performed=False)
        return packet, output
    except BaseException as error:
        try:
            journal.update(status="FAILED", first_error={"type": type(error).__name__,
                                                        "message": str(error)})
        except BaseException as secondary:
            try:
                error.add_note("saved-consumer retention also failed: " + type(secondary).__name__)
            except BaseException:
                pass
        raise
