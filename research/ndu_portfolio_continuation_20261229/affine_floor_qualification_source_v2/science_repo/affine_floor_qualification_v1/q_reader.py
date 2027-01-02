"""Post-seal interpretation of original typed calls, never replaying candidates."""
from .q_adapter import check_adapter
from .q_contract import CASE_IDS, DIRECT_POSITIVE, POSITIVE_IDS
from .q_decode import decode
from .q_direct import check_direct
from .q_io import decoded, identity
from .q_work import check_work, expectation

def read_json(originals, name):
    data = originals.read(name)
    return data, decoded(data)

def reference_record(value):
    return {
        "N": value["N"], "Y": value["Y"], "quantum": str(value["Q"]),
        "a": [str(x) for x in value["a"]], "c": [str(x) for x in value["c"]],
        "s": [str(x) for x in value["s"]],
        "basic": [str(x) for x in value["basic"]],
        "improved": [str(x) for x in value["improved"]],
        "denominator_exponent": value["denominator_exponent"],
        "support": list(value["kinds"]),
        "exact_segment_minima": [{"numerator": str(x.numerator), "denominator": str(x.denominator)}
                                 for x in value["minima"]],
        "interpolation_nodes": [list(row) for row in value["nodes"]],
        "raw_interpolation_numerators": [[str(x) for x in row] for row in value["raw_samples"]],
    }

def check_one(case_id, originals, budget):
    index = CASE_IDS.index(case_id)
    prefix = "cases/" + case_id + "/"
    before_bytes, before = read_json(originals, prefix + "INPUT_BEFORE.json")
    after_bytes, after = read_json(originals, prefix + "INPUT_AFTER.json")
    entered_bytes, entered = read_json(originals, prefix + "ENTERED.json")
    outcome_bytes, outcome = read_json(originals, prefix + "OUTCOME.json")
    done_bytes, done = read_json(originals, prefix + "DONE.json")
    budget.require(before_bytes == after_bytes and before == after, "immutable typed input")
    budget.require(set(before) == {"schema", "case_id", "entry", "synthetic_bridge", "value", "kwargs"},
                   "typed input fields")
    entry = "floor" if case_id.startswith("F_") else "adapter"
    budget.require(before["schema"] == "floor35.typed-input.v1" and before["case_id"] == case_id
                   and before["entry"] == entry and before["synthetic_bridge"] is (entry == "adapter"),
                   "typed input header")
    supplied, kwargs = decode(before["value"], budget), decode(before["kwargs"], budget)
    budget.require(type(kwargs) is dict and set(kwargs) == {"deadline_ns", "operation_limit"},
                   "complete actual call kwargs")
    limit = 1 if case_id == "F_R15" else 0 if case_id == "F_R17" else 8192
    budget.require(type(kwargs["operation_limit"]) is int and kwargs["operation_limit"] == limit,
                   "fixed call operation limit")
    deadline = kwargs["deadline_ns"]
    if case_id == "F_R18":
        budget.require(deadline is True, "invalid deadline fixture")
    else:
        budget.require(type(deadline) is int and
                       (deadline == 0 if case_id == "F_R16" else deadline > 0), "deadline fixture")
    budget.require(entered == {
        "case_id": case_id, "ordinal": index, "entry": entry,
        "stage": "call_intent_durable", "input": identity(before_bytes),
    }, "durable call intent binding")
    budget.require(set(outcome) == {"schema", "case_id", "kind", "type", "value", "exception"}
                   and outcome["schema"] == "floor35.typed-outcome.v1"
                   and outcome["case_id"] == case_id, "outcome exact header")
    wanted_kind = "returned" if case_id in POSITIVE_IDS else "raised"
    budget.require(outcome["kind"] == wanted_kind, "fixed return or refusal")
    budget.require(set(done) == {
        "case_id", "ordinal", "entry", "kind", "type", "code", "started_ns", "ended_ns",
        "call_wall_ns", "work_attempts", "work_completed", "retained_without_failure", "outcome",
    }, "complete done fields")
    budget.require(done["case_id"] == case_id and done["ordinal"] == index and done["entry"] == entry
                   and done["kind"] == wanted_kind and done["type"] == outcome["type"]
                   and done["retained_without_failure"] is True
                   and done["outcome"] == identity(outcome_bytes), "done and original crosslink")
    budget.require(all(type(done[k]) is int and done[k] >= 0
                       for k in ("started_ns", "ended_ns", "call_wall_ns"))
                   and done["ended_ns"] >= done["started_ns"]
                   and done["ended_ns"] - done["started_ns"] == done["call_wall_ns"], "call clock")
    detail, work_value = {}, None
    if wanted_kind == "returned":
        expected_type = ("affine_observation_floor_v1.contract.FloorResult" if entry == "floor"
                         else "affine_observation_floor_v1.bridge.BoundFloorRequest")
        budget.require(outcome["type"] == expected_type and outcome["exception"] is None
                       and done["code"] is None, "nominal returned type")
        value = decode(outcome["value"], budget)
        if entry == "floor":
            detail = check_direct(case_id, supplied, value, originals.read(prefix + "SOURCE.json"),
                                  originals.read(prefix + "EVIDENCE.json"), budget)
        else:
            detail = check_adapter(case_id, supplied, value, budget)
        work_value = detail["work"]
    else:
        expected_type, expected_code, _, _ = expectation(case_id)
        error = outcome["exception"]
        budget.require(outcome["value"] is None and outcome["type"] == expected_type
                       and type(error) is dict
                       and set(error) == {"args", "code", "message", "work", "traceback"},
                       "retained original exception")
        actual_code = error["message"] if case_id in ("F_R17", "F_R18") else error["code"]
        budget.require(actual_code == expected_code and done["code"] == expected_code
                       and error["message"] == expected_code, "actual first refusal")
        budget.require(decode(error["args"], budget) == (expected_code,), "exception argument")
        budget.require(type(error["traceback"]) is str and 0 < len(error["traceback"]) <= 16384,
                       "original exception traceback retained")
        work_value = decode(error["work"], budget)
    work = check_work(case_id, work_value, kwargs, done, budget)
    output = {
        "schema": "floor35.independent-case.v1", "case_id": case_id, "passed": True,
        "kind": wanted_kind, "entry": entry, "actual_type": outcome["type"], "work": work,
        "input_before": identity(before_bytes), "input_after": identity(after_bytes),
        "outcome": identity(outcome_bytes), "entered": identity(entered_bytes), "done": identity(done_bytes),
        "synthetic_bridge": entry == "adapter", "actual_upstream_quantizer_run": False,
        "physical_calibration": None, "execution_authority": "DENY_ALL",
    }
    if detail:
        output["reference"] = reference_record(detail["reference"])
        if "wires" in detail:
            output["wires"] = detail["wires"]
        if entry == "adapter":
            output["upstream_authenticity_verified"] = False
    output["checker_steps"] = budget.steps
    output["checker_maximum_integer_bits"] = budget.maximum_integer_bits
    return output
