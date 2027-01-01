"""Proposed one-pass arithmetic mapping of the eight already saved nonlinear cases.

No upstream case is evaluated again. This function has not been run. The raw
RESULT and input contract are caller-owned bytes/data; external execution and
saved-result acceptance must precede its use. No file or process is opened.
"""
from fractions import Fraction as F
import hashlib
import json

from nonlinear_fee_gate import Context, fraction, require
from nonlinear_fee_gate_saved import consume_saved_result, integer, reject_number, unique_object
from exact_fee_gate_adapter import workload_json

EXPECTED = (
    ("135107988821114880", "0", "0"),
    ("0", "0", "0"),
    ("40459828920048544", "0", "0"),
    ("801702359132512359", "0", "0"),
    ("40459828920048544", "0", "0"),
    ("40459828920048544", "0", "288230376151711744"),
    ("0", "0", "4611686018427387904"),
    ("0", "0", "0"),
)
DECISIONS = (True, False, True, True, True, False, False, False)


def run_saved_fixed8(raw, accepted_join_raw, contract, journal):
    require(type(journal) is dict and not journal, "fresh saved8 journal required")
    journal.update(schema="hepta.nonlinear-fee-gate.saved-fixed8.v1", status="STARTED",
                   current_case=None, entered=0, returned=0, first_error=None, cases=[],
                   contract=contract, accepted_join=None, workload_utf8=None, summary=None)
    try:
        require(type(contract) is dict and contract.get("schema") ==
                "hepta.nonlinear-fee-gate.saved-fixed8-input.v1", "fixed saved8 contract")
        require(contract["operation_key"] == "ndu-nonlinear-history-fixed16-282018-r388-v2" and
                contract["result_pin"] == {"bytes": 1621089, "sha256":
                    "b50aa6efc1f0414f56e39394ee74c761aa1b10d1c0f1337d96fb2dc7a3cbdbd2"},
                "exact saved nonlinear actual identity")
        require(type(accepted_join_raw) is bytes and len(accepted_join_raw) == 12967 and
                hashlib.sha256(accepted_join_raw).hexdigest() ==
                "17e0b9308fa6df3b4d51e2db758592001793f6e42c246a108cffc1cb81921ec3",
                "exact independently accepted root saved join")
        accepted = json.loads(accepted_join_raw, parse_float=reject_number,
                              parse_constant=reject_number, parse_int=integer,
                              object_pairs_hook=unique_object)
        journal["accepted_join"] = accepted
        require(accepted["status"] == "PASS" and accepted["actual"] == contract["result_pin"] and
                accepted["operation_key"] == contract["operation_key"] and
                accepted["source_and_interpreter_before_after_equal"] is True and
                type(accepted["outer_and_child_exit"]) is int and accepted["outer_and_child_exit"] == 0 and
                accepted["complete_dual_streams"] is True and
                accepted["actual_generator_or_machine_FP_admission"] is False,
                "independently accepted mathematical execution only")
        require(type(contract["cases"]) is list and len(contract["cases"]) == 8,
                "all eight original normal cases required")
        scale = fraction(contract["scale"], "fixed scale")
        require(scale == F(1 << 61), "fixed exact dyadic scale")
        packets = []
        for index, item in enumerate(contract["cases"]):
            row = {"index": index, "id": item["id"], "status": "STARTED",
                   "consumer": {}, "entered": False, "returned": False, "output": None}
            journal["cases"].append(row)
            journal["current_case"] = item["id"]
            require(item["id"] == "N%02d" % (index+1) and
                    tuple(item["expected_words"]) == EXPECTED[index] and
                    item["expected_decision"] is DECISIONS[index], "independent saved8 expectation join")
            context = Context(**item["context"])
            row["entered"] = True
            journal["entered"] += 1
            packet, output = consume_saved_result(
                raw, contract["result_pin"], contract["source_pins"], contract["interpreter_pin"],
                contract["operation_key"], item["id"], context, scale, row["consumer"])
            row["returned"] = True
            journal["returned"] += 1
            row["output"] = output
            packets.append(packet)
            require(tuple(str(x) for x in packet.arguments) == EXPECTED[index] and
                    output["integer_gate_expected"] is DECISIONS[index], "saved8 paper-scaled words")
            require(packet.rounding_loss == 0 and all(x == 0 for x in packet.outward_errors),
                    "all saved8 scaled inputs are exact integers")
            require(output["physical_generator_admitted"] is False and
                    output["physical_cost_model_admitted"] is False and
                    output["native_execution_performed"] is False and
                    output["deployment_authorized"] is False, "saved8 preserves missing physical bridges")
            row["status"] = "MAPPED_DECLARED_MODEL_ONLY"
        journal["current_case"] = "WORKLOAD_SERIALIZATION"
        text = workload_json(tuple(packets))
        journal["workload_utf8"] = text
        encoded = text.encode("utf-8")
        journal["workload_pin"] = {"bytes": len(encoded), "sha256": hashlib.sha256(encoded).hexdigest()}
        journal.update(status="PASS", current_case=None, summary={
            "saved_consumer_calls_entered": 8, "saved_consumer_calls_returned": 8,
            "explicit_pack_calls": 8, "record_internal_pack_calls": 8,
            "workload_internal_pack_calls": 8, "total_pack_calls": 24,
            "integer_true": 4, "integer_false": 4, "rounding_loss_all_zero": True,
            "risk_calls": 0, "H_calls": 0, "isqrt_calls": 0, "model_calls": 0,
            "provider_calls": 0, "native_calls": 0, "old_qualification_calls": 0,
            "input_RESULT_not_regenerated": True, "physical_admission_established": False})
        return journal["summary"]
    except BaseException as error:
        try:
            journal.update(status="FAILED", first_error={"type": type(error).__name__, "message": str(error)})
        except BaseException as secondary:
            try:
                error.add_note("saved8 prefix also failed: " + type(secondary).__name__)
            except BaseException:
                pass
        raise
