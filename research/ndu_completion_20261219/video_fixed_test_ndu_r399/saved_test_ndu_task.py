"""Pinned saved-producer join and one empirical test-NDU evaluation.

No producer import, tensor load, filesystem mutation, model call or selection.
Normal-runtime receipt semantics remain an explicit external root-review gate.
"""
from fractions import Fraction
from hashlib import sha256
import json
import re

from evaluate_saved_test_ndu import OBJECTIVE, evaluate_saved, failure, rational, require

ROLES = ("producer_result", "producer_owner", "producer_freeze", "frozen_policy",
         "science_stdout", "science_stderr", "normal_provenance")
CAPS = {"producer_result": 2 << 20, "producer_owner": 256 << 10,
        "producer_freeze": 64 << 10, "frozen_policy": 64 << 10,
        "science_stdout": 4 << 20, "science_stderr": 4 << 20,
        "normal_provenance": 4 << 20}
POLICY = {"bytes": 2179, "sha256": "daf75be106c767501337e68022de8409059aa28373215e7ea19f04aa78da0e62"}
FREEZE = {"bytes": 2631, "sha256": "8f7f757e5d3043e18e8e5ba2f20ce55d6b75187727f55981a00c2505e620c6b7"}
PARENTS = {
    "final100": {"bytes": 12159, "sha256": "e7bf99021c81d002f0afeab0f29ea730056981a33bb72142189cd28b8f7e8fe1"},
    "original_result": {"bytes": 148892, "sha256": "a9dcacb9b482413627c49876c176b8974b7199621da25e7069ae6d8996cb3dba"},
    "data_manifest": {"bytes": 99552, "sha256": "3abe4c6121a1b641047ee147781bd21213d1ef06a1fe7e48f1d682c098ca8497"},
    "validation_decision": POLICY,
}
COUNTS = {
    "model_allocation_entered": 1, "model_allocation_returned": 1,
    "stem_entered": 20, "stem_site_tokens": 243712,
    "flow_head_entered": 20, "flow_head_sites": 139264,
    "decode_entered": 20, "decode_returned": 20, "decoded_frame_presentations": 136,
    "advance_entered": 15, "advance_returned": 15,
    "initialize_entered": 5, "initialize_returned": 5,
    "rollout_entered": 5, "rollout_returned": 5,
    "forward_entered": 5, "forward_returned": 5,
    "backward_entered": 0, "backward_returned": 0,
    "optimizer_step_entered": 0, "optimizer_step_returned": 0,
}


def pin(raw):
    return {"bytes": len(raw), "sha256": sha256(raw).hexdigest()}


def unique(pairs):
    result = {}
    for key, value in pairs:
        require(key not in result, "unique JSON object keys")
        result[key] = value
    return result


def parse(raw):
    def refuse(value):
        raise ValueError("nonfinite JSON constant: " + value)

    def integer(value):
        require(len(value) <= 256, "bounded JSON integer")
        return int(value)

    require(raw.isascii(), "producer JSON must preserve its ASCII canonical bytes")
    return json.loads(raw, object_pairs_hook=unique, parse_constant=refuse, parse_int=integer)


def valid_pin(value, cap):
    return (type(value) is dict and set(value) == {"bytes", "sha256"}
            and type(value["bytes"]) is int and 0 <= value["bytes"] <= cap
            and type(value["sha256"]) is str
            and re.fullmatch("[0-9a-f]{64}", value["sha256"]) is not None)


def byte_pin(value):
    return {key: value[key] for key in ("bytes", "sha256")}


def check_counts(value):
    require(type(value) is dict and set(value) == set(COUNTS)
            and all(type(value[k]) is int and value[k] == n for k, n in COUNTS.items()),
            "original complete fixed-test forward counts")


def join_producer(result, owner, freeze, policy, stdout, inputs, joined):
    require(result.get("schema") == "hepta.video-fixed-ndu-output-test.v1"
            and result.get("status") == "COMPLETE" and result.get("completed") is True
            and result.get("phase") == "COMPLETE"
            and result.get("first_error") is None and result.get("secondary_errors") == [],
            "complete producer science without retained error")
    require(owner.get("schema") == "hepta.video-fixed-ndu-test-owner-result.v1"
            and owner.get("passed") is True and owner.get("first_error") is None
            and owner.get("secondary_errors") == []
            and type(owner.get("scientific_launch_intents")) is int
            and owner["scientific_launch_intents"] == 1
            and type(owner.get("scientific_processes_launched")) is int
            and owner["scientific_processes_launched"] == 1,
            "one complete producer owner launch")
    inventory = owner.get("artifact_prefix", {}).get("files")
    require(type(inventory) is list and len(inventory) <= 47
            and all(type(x) is dict for x in inventory), "bounded original owner inventory")
    files = {x["path"]: byte_pin(x) for x in inventory}
    require(len(files) == len(inventory), "unique original owner artifact paths")
    for path, role in (("science/RESULT.json", "producer_result"),
                       ("science/VALIDATION_POLICY.original.json", "frozen_policy"),
                       ("SCIENCE.stdout", "science_stdout"), ("SCIENCE.stderr", "science_stderr")):
        require(files.get(path) == inputs[role], "owner census names original bytes: " + path)
    joined["normal_runtime_identity"] = owner.get("normal_runtime_identity")
    joined["source_before"] = owner.get("source_before")
    joined["source_after"] = owner.get("source_after")
    require(joined["source_before"] == joined["source_after"] == freeze["files"],
            "complete frozen producer source before and after")
    joined["supervision"] = owner.get("supervision")
    s = joined["supervision"]
    require(type(s) is dict and s.get("passed") is True
            and s.get("subreaper_readback") is True
            and s.get("complete_tree_quiescent") is True
            and s.get("scientific_timeout") is False
            and s.get("leader_left_descendants") is False
            and s.get("adopted_descendants") == []
            and s.get("error") is None and s.get("secondary_errors") == []
            and type(s.get("scientific_exit_code")) is int and s["scientific_exit_code"] == 0
            and type(s.get("cleanup")) is dict and s["cleanup"].get("complete") is True,
            "original scientific child exit zero and complete tree quiescence")
    require(owner.get("artifact_read_after_quiescence_or_known_no_launch") is True,
            "owner artifact read followed scientific quiescence")
    joined["owner_scientific_result"] = owner.get("scientific_result")
    require(byte_pin(joined["owner_scientific_result"]) == inputs["producer_result"]
            and joined["owner_scientific_result"]["status"] == "COMPLETE",
            "owner names the exact complete RESULT")
    require(stdout.get("status") == "COMPLETE" and stdout.get("first_error") is None
            and stdout.get("secondary_errors") == []
            and byte_pin(stdout["result"]) == inputs["producer_result"],
            "complete original science stdout names the same RESULT")
    joined["bound_inputs_before"] = result.get("bound_inputs_before")
    joined["bound_inputs_after"] = result.get("bound_inputs_after")
    bound = joined["bound_inputs_before"]
    require(type(bound) is list and len(bound) == 4
            and [x.get("role") for x in bound] == list(PARENTS),
            "four original parent/policy bindings")
    require(bound == joined["bound_inputs_after"] == owner.get("bound_inputs_before")
            == owner.get("bound_inputs_after"), "producer parent inputs unchanged")
    for row in bound:
        require(byte_pin(row) == PARENTS[row["role"]], "original bound input identity")
    joined["weight"] = result.get("weight")
    require(joined["weight"]["exact"] == policy["weight"]
            and result.get("objective") == policy["objective"]
            and result.get("mixing") == policy["mixing"]
            and byte_pin(result["frozen_decision"]) == POLICY
            and result.get("policy_received_before_test_tensor_creation") is True
            and result.get("frozen_policy_is_external_root_review") is True
            and result.get("new_test_selection") is False
            and type(result.get("training_updates")) is int and result["training_updates"] == 0
            and type(result.get("validation_forward_calls")) is int
            and result["validation_forward_calls"] == 0,
            "validation-frozen decision unchanged and no new test selection")
    weight = rational(joined["weight"]["exact"], "frozen weight")
    binary_weight = rational(joined["weight"]["binary64_exact"], "runtime binary64 weight")
    error = rational(joined["weight"]["conversion_error"], "runtime conversion error")
    require(weight == Fraction(263664964253, 2199023255552)
            and binary_weight - weight == error == 0,
            "this fixed dyadic weight is exactly representable")
    joined["generation_inputs"] = result.get("generation_inputs")
    g = joined["generation_inputs"]
    require(g["source_freeze_sha256"] == FREEZE["sha256"]
            and g["policy"] == POLICY and g["checkpoint"] == PARENTS["final100"]
            and g["subset"] == policy["subset"] and g["mixing"] == policy["mixing"]
            and g["weight_hex"] == joined["weight"]["binary64_hex"],
            "generation binds the exact frozen sources and mixing policy")
    generation_raw = (json.dumps(g, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()
    require(sha256(generation_raw).hexdigest() == result.get("new_output_policy_generation")
            == joined["owner_scientific_result"].get("new_output_policy_generation"),
            "original generation hash")
    joined["parameter_identities"] = result.get("restored_parameter_identities")
    require(type(joined["parameter_identities"]) is dict
            and 0 < len(joined["parameter_identities"]) <= 128
            and joined["parameter_identities"] == result.get("checkpoint_tensor_identities")
            == result.get("parameter_identities_after"),
            "producer saved restoration and unchanged full parameter identities")
    counts = result.get("count_contract")
    require(type(counts) is dict and set(counts) == {"expected", "actual"},
            "original count contract")
    check_counts(counts["expected"])
    check_counts(counts["actual"])
    joined["meter"] = result.get("meter")
    meter = joined["meter"]
    require(type(meter) is dict and meter == result.get("meter_final")
            and meter.get("limit_refusal") is None, "final producer meter unchanged")
    check_counts(meter["counts"])
    events = meter.get("events")
    require(type(events) is list and len(events) == 5, "five original returned inference batches")
    for i, event in enumerate(events):
        require(event.get("name") == "predict:normal"
                and event.get("phase") == "fixed_test_once"
                and type(event.get("index")) is int and event["index"] == i
                and event.get("entered") is True and event.get("returned") is True
                and type(event.get("start")) is int and event["start"] == 8 * i
                and type(event.get("batch")) is int and event["batch"] == min(8, 34 - 8 * i),
                "original five entered/returned test batches")
    require(result["evidence_prefix"]["failures"] == [], "no producer evidence write failure")
    require(joined["owner_scientific_result"]["weight"] == joined["weight"]
            and joined["owner_scientific_result"]["exact_delivered_gain"]
            == result["exact_delivered_gain"]["pooled"], "owner science summary agrees")
    joined["science_stderr_was_preserved_not_required_empty"] = inputs["science_stderr"]
    joined["normal_lifecycle_semantics_reaudited_here"] = False
    joined["normal_provenance_requirement"] = "root full normal-receipt review before binding"
    joined["status"] = "COMPLETE_SAVED_PRODUCER_JOIN"


def run_saved_test(raws, contract, report):
    """Seven exact byte inputs; caller retains originals and this error prefix.

    The SOURCE_ONLY template is intentionally rejected. A root-reviewed actual
    binding must pin all seven files, including complete normal originals.
    This function checks owner/child evidence, not the external H transport.
    """
    require(type(report) is dict and not report, "fresh caller-owned task report")
    report.update(schema="hepta.saved-test-ndu-task.v1", status="ENTERED",
                  objective=dict(OBJECTIVE), input_identity=[], current_input=None,
                  producer_join={}, arithmetic={}, first_error=None,
                  optimizer_calls=0, model_calls=0, test_selection_calls=0, h_calls=0,
                  new_test_forwards=0, tensor_loads=0, normal_receipts_semantics_external=True)
    try:
        require(type(contract) is dict and contract.get("schema") == "hepta.saved-test-ndu-input.v1"
                and contract.get("status") == "ROOT_REVIEWED_ACTUAL_BINDING"
                and contract.get("normal_provenance_review") == "ROOT_REVIEWED_COMPLETE_ORIGINALS"
                and contract.get("objective") == OBJECTIVE,
                "explicit reviewed actual input and objective binding")
        require(type(raws) is dict and set(raws) == set(ROLES)
                and type(contract.get("inputs")) is dict and set(contract["inputs"]) == set(ROLES),
                "exact seven saved-input roles")
        require(contract["inputs"]["frozen_policy"] == POLICY
                and contract["inputs"]["producer_freeze"] == FREEZE,
                "unchanged frozen policy and producer source closure")
        for role in ROLES:
            report["current_input"] = role
            raw, expected = raws[role], contract["inputs"][role]
            require(type(raw) is bytes and len(raw) <= CAPS[role]
                    and valid_pin(expected, CAPS[role])
                    and (role == "science_stderr" or len(raw) > 0), "bounded raw input and exact pin")
            row = {"role": role, "expected": expected, "actual": pin(raw)}
            report["input_identity"].append(row)
            require(row["actual"] == expected, "whole saved input identity: " + role)
        report["current_input"] = None
        report["normal_provenance_pin"] = contract["inputs"]["normal_provenance"]
        result, owner, freeze, policy, stdout = [
            parse(raws[role]) for role in
            ("producer_result", "producer_owner", "producer_freeze", "frozen_policy", "science_stdout")]
        require(all(type(x) is dict for x in (result, owner, freeze, policy, stdout)),
                "producer metadata objects")
        join_producer(result, owner, freeze, policy, stdout, contract["inputs"], report["producer_join"])
        evaluate_saved(result["exact_delivered_gain"], report["arithmetic"])
        report["difference"] = report["arithmetic"]["difference"]
        report["status"] = "COMPLETE"
        return report
    except BaseException as error:
        if report["first_error"] is None:
            report["first_error"] = failure(error)
        report["status"] = "FAILED"
        raise


def encode_report(report):
    """Exact fractions and lossless binary64 metadata; no decimal float scoring."""
    def plain(value):
        if isinstance(value, Fraction):
            return {"numerator_hex": hex(value.numerator), "denominator_hex": hex(value.denominator)}
        if value is None or type(value) in (bool, int, str):
            return value
        if type(value) is float:
            return {"producer_binary64_metadata_hex": value.hex()}
        if type(value) is list:
            return [plain(item) for item in value]
        if type(value) is dict and all(type(key) is str for key in value):
            return {key: plain(item) for key, item in value.items()}
        raise TypeError("unsupported saved-NDU evidence type: " + type(value).__name__)
    raw = (json.dumps(plain(report), sort_keys=True, separators=(",", ":"),
                      ensure_ascii=True, allow_nan=False) + "\n").encode("ascii")
    require(len(raw) <= 8 << 20, "complete saved-NDU output cap")
    return raw
