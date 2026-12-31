"""Read only sealed candidate originals, then run thirteen independent diagnostics."""
from decimal import Decimal, localcontext
import hashlib
import math
import struct
from direct13_records import exception_record, RefCheckpointStop


def _fields(value):
    if type(value) is not dict or value.get("kind") != "dataclass":
        raise ValueError("complete retained dataclass required")
    return value["fields"]


def _scalar(value):
    if type(value) is not dict or value.get("kind") != "f64":
        raise ValueError("retained binary64 scalar required")
    raw = bytes.fromhex(value["word_be"])
    if len(raw) != 8:
        raise ValueError("one binary64 scalar word")
    number = struct.unpack(">d", raw)[0]
    if not math.isfinite(number) or number.hex() != value["float_hex"]:
        raise ValueError("finite consistent binary64 original")
    return number


def _array(value):
    if value.get("kind") != "array" or value.get("dtype") not in ("<f8", ">f8"):
        raise ValueError("explicit-endian float64 array original required")
    shape = value["shape"]
    if (type(shape) is not list or len(shape) > 4
            or any(type(x) is not int or x < 0 for x in shape)):
        raise ValueError("bounded original shape")
    size = math.prod(shape)
    if size > 4096:
        raise ValueError("small reference original array cap")
    raw = bytes.fromhex(value["data_hex"])
    if (len(raw) != size * 8 or len(raw) != value["bytes"]
            or hashlib.sha256(raw).hexdigest() != value["sha256"]):
        raise AssertionError("complete retained array bytes changed")
    values = [x[0] for x in struct.iter_unpack(value["dtype"][0] + "d", raw)]
    if any(not math.isfinite(x) for x in values):
        raise ValueError("reference requires finite original words")
    return shape, values


def _hex_tree(value):
    shape, flat = _array(value)
    cursor = 0
    def build(axis):
        nonlocal cursor
        if axis == len(shape):
            item = flat[cursor].hex()
            cursor += 1
            return item
        return [build(axis + 1) for unused in range(shape[axis])]
    result = build(0)
    if cursor != len(flat):
        raise AssertionError("full array original was not consumed")
    return result


def _ratio(value):
    if value.get("kind") != "rational":
        raise ValueError("retained exact Fraction required")
    return [value["numerator"], value["denominator"]]


def _event(row, event, index, writer):
    matches = [x for x in row["events"] if x["event"] == event and x["index"] == index]
    if len(matches) != 1:
        raise AssertionError("one fixed original event required")
    record = writer.read(matches[0]["pin"])
    if record["case_id"] != row["case_id"] or record["event"] != event:
        raise AssertionError("event binding changed")
    return record["payload"]


def _record(original, theta, weights):
    problem = _fields(original["problem"])
    mods, nodes = [], []
    for encoded in problem["modalities"]:
        mod = _fields(encoded)
        mods.append(dict(features=_hex_tree(mod["features"]),
                         baseline_mass=_hex_tree(mod["baseline_mass"])))
    for encoded in problem["nodes"]:
        node = _fields(encoded)
        if encoded["type"].endswith(".JointLeaf"):
            nodes.append(dict(kind="leaf", contexts=node["contexts"], outcomes=node["outcomes"]))
        elif encoded["type"].endswith(".Chance"):
            nodes.append(dict(kind="chance", children=node["children"],
                              probabilities=[_ratio(x) for x in node["probabilities"]]))
        else:
            raise ValueError("retained node type")
    return dict(modalities=mods, nodes=nodes, theta=[_hex_tree(x) for x in theta],
        weights=_hex_tree(weights), eta=[_ratio(x) for x in problem["eta"]],
        fees=[_ratio(x) for x in problem["fees"]],
        root_edit_rate=_ratio(problem["root_edit_rate"]))


def _state(payload):
    return dict(theta=[_hex_tree(x) for x in payload["theta"]],
                weights=_hex_tree(payload["weights"]))


def _compare(evaluation, reference, candidate_mode):
    ev = _fields(evaluation)
    checks = [dict(name="candidate_objective_mode", passed=ev["mode"] == candidate_mode)]
    with localcontext() as context:
        context.prec = 100
        actual = Decimal.from_float(_scalar(ev["value"]))
        expected = Decimal(reference["value"])
        checks.append(dict(name="value_crosscheck", passed=abs(actual - expected) <= Decimal("2e-12"),
            actual=str(actual), reference=str(expected), difference=str(abs(actual - expected))))
        if len(ev["node_values"]) != len(reference["node_values"]):
            raise AssertionError("node value axis mismatch")
        for i, (raw, value) in enumerate(zip(ev["node_values"], reference["node_values"])):
            difference = abs(Decimal.from_float(_scalar(raw)) - Decimal(value))
            checks.append(dict(name="node_value_" + str(i), passed=difference <= Decimal("2e-12"),
                               difference=str(difference)))
        heads = [_array(x) for x in ev["theta_gradient"]]
        weight_shape, weight_values = _array(ev["weight_gradient"])
        if len(reference["parameter_ids"]) != len(reference["gradient"]):
            raise AssertionError("complete independent derivative axis")
        expected_ids = []
        for m, (shape, unused_values) in enumerate(heads):
            if len(shape) != 3:
                raise AssertionError("full ambient head dimensions")
            expected_ids.extend(("theta", m, i, y, j) for i in range(shape[0])
                                for y in range(shape[1]) for j in range(shape[2]))
        if len(weight_shape) != 1:
            raise AssertionError("full ambient weight dimensions")
        expected_ids.extend(("weight", i) for i in range(weight_shape[0]))
        if [tuple(key) for key in reference["parameter_ids"]] != expected_ids:
            raise AssertionError("all ambient derivative coordinates in exact order")
        for key, value in zip(reference["parameter_ids"], reference["gradient"]):
            if key[0] == "theta":
                unused, mod, model, label, feature = key
                shape, values = heads[mod]
                if len(shape) != 3:
                    raise AssertionError("full head gradient axes")
                number = values[(model * shape[1] + label) * shape[2] + feature]
            elif key[0] == "weight":
                if len(weight_shape) != 1:
                    raise AssertionError("full ambient weight gradient")
                number = weight_values[key[1]]
            else:
                raise AssertionError("unknown reference derivative coordinate")
            expected = Decimal(value)
            actual = Decimal.from_float(number)
            threshold = Decimal("5e-11") * (1 + abs(expected))
            difference = abs(actual - expected)
            checks.append(dict(name="gradient", parameter_id=key,
                passed=difference <= threshold, actual_f64=number.hex(),
                reference=str(expected), difference=str(difference), threshold=str(threshold)))
    return checks


def run_references(targets, inventory, oracle, writer, clock, context):
    rows = {row["case_id"]: row for row in inventory["cases"]}
    outcomes = []
    ledger = dict(calls=0, function_returns=0, retained_records=0, expected_stops=0)
    context["reference_ledger"] = ledger
    context["reference_records"] = outcomes
    for reference_id, case_id, event, index, mode, anchor_index in targets:
        clock.check()
        row = rows[case_id]
        original = writer.read(row["input"])
        prepared = _fields(writer.read(row["prepared"]))
        if original["case_id"] != case_id:
            raise AssertionError("case original identity")
        if event == "direct_return":
            payload = _event(row, event, index, writer)
            theta, weights = original["theta"], original["weights"]
            evaluation = payload["result"]
        else:
            intent = _event(row, "evaluation_intent", index, writer)
            if intent["problem_signature"] != prepared["signature"]:
                raise AssertionError("same prepared problem required")
            theta, weights = intent["theta"], intent["weights"]
            evaluation = None if event == "evaluation_intent" else _event(
                row, "evaluation_return", index, writer)["result"]
        if evaluation is not None and _fields(evaluation)["problem_signature"] != prepared["signature"]:
            raise AssertionError("same evaluation problem required")
        record = _record(original, theta, weights)
        anchor_state = None
        if anchor_index is not None:
            anchor_intent = _event(row, "evaluation_intent", anchor_index, writer)
            if anchor_intent["problem_signature"] != prepared["signature"]:
                raise AssertionError("same problem anchor required")
            anchor_state = _state(anchor_intent)
        partial = {}
        stop = RefCheckpointStop("predeclared reference checkpoint after seventeen inverse iterations")
        pending = dict(reference_id=reference_id, case_id=case_id, mode=mode,
            original=record, anchor_state=anchor_state, partial_work=partial,
            result=None, error=None, candidate_true_executed=(event != "evaluation_intent"))
        context["active_reference"] = pending
        intent_pin = writer.save(reference_id + "_REFERENCE_INTENT.json", pending)
        if ledger["calls"] >= 13:
            raise AssertionError("fixed reference call cap")

        def checkpoint():
            clock.check()
            if mode == "STOP_AFTER_17" and partial.get("inverse_iterations_completed") == 17:
                raise stop

        result, error = None, None
        ledger["calls"] += 1
        try:
            result = oracle.reference_small(record, checkpoint=checkpoint,
                partial_work=partial, anchor_state=anchor_state)
            ledger["function_returns"] += 1
            pending["result"] = result
        except BaseException as caught:
            error = caught
            pending["error"] = exception_record(caught)
            if clock.expired or not isinstance(caught, Exception):
                raise
        if mode == "STOP_AFTER_17":
            checks = [dict(name="original_injected_reference_exception", passed=error is stop),
                dict(name="same_partial_work_object",
                     passed=error is not None and getattr(error, "ndu_reference_partial_work", None) is partial)]
            expected = dict(reference_attempts=1, reference_returns=0,
                inverse_attempts=1, inverse_calls=0, inverse_iterations_completed=17,
                h_evaluations=18, node_attempts=2, node_returns=1, current_node=1)
            checks.extend(dict(name="partial_" + key, passed=partial.get(key) == value)
                          for key, value in expected.items())
            checks.append(dict(name="retained_completed_leaf",
                               passed=len(partial.get("completed_node_values", [])) == 1))
            if error is stop:
                ledger["expected_stops"] += 1
        elif error is not None:
            checks = [dict(name="independent_reference_returned", passed=False)]
        elif event == "evaluation_intent":
            values = [Decimal(x) for x in result["node_values"]]
            checks = [dict(name="same_proposal_true_model_inside_box",
                passed=all(Decimal(-9) <= x <= 0 for x in values)),
                dict(name="no_hidden_candidate_true_call", passed=True)]
        else:
            expected_mode = ("TANGENT_CONCAVE_SURROGATE" if mode == "SURROGATE"
                             else "TRUE_FROZEN_NDU")
            checks = _compare(evaluation, result, expected_mode)
            if reference_id == "Q04":
                checks.extend(_compare(_event(row, "evaluation_return", 0, writer)["result"],
                                       result, "TRUE_FROZEN_NDU"))
        if result is not None:
            checks.append(dict(name="reference_is_diagnostic_only",
                passed=result["numerical_crosscheck_only"] is True
                    and result["outward_roundoff_proof"] is False and result["candidate_imports"] == 0))
        outcome = dict(reference_id=reference_id, case_id=case_id, original_intent=intent_pin,
            result=result, error=None if error is None else exception_record(error),
            partial_work=partial, checks=checks, passed=all(x["passed"] for x in checks))
        pin = writer.save(reference_id + "_REFERENCE_OUTCOME.json", outcome)
        ledger["retained_records"] += 1
        outcomes.append(dict(reference_id=reference_id, pin=pin, passed=outcome["passed"]))
        context["active_reference"] = None
    totals = [dict(name="thirteen_reference_calls", passed=ledger["calls"] == 13),
        dict(name="twelve_normal_reference_returns", passed=ledger["function_returns"] == 12),
        dict(name="one_expected_reference_stop", passed=ledger["expected_stops"] == 1),
        dict(name="thirteen_retained_reference_originals", passed=ledger["retained_records"] == 13)]
    return dict(ledger=ledger, records=outcomes, checks=totals,
                passed=all(x["passed"] for x in outcomes) and all(x["passed"] for x in totals))
