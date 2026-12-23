"""Independent saved-array checks; graph/device/exception behavior remains logged evidence."""
import math

from torch_audit_bindings import ACTIVE, BODY, body_for, check_base
from torch_audit_io import (array, compare, compare_record, dyadic, exact, prefixed,
                            require, sum_arrays)
from torch_audit_numerical import FIELDS, attempted, check_gradients

MODEL = (1103, "phase_trainable", 4)
KINDS = ("empty", "batch_129", "width_15", "nan", "infinity", "hidden_box", "integer",
    "mixed_dtype", "meta", "steps_negative", "steps_65", "steps_bool",
    "bias_0_box", "U_1_box", "bias_1_box", "engine_mismatch", "live_physics")
LABELS = ("row_isolation", "linearity", "frozen_body", "saved_version_hidden",
    "saved_version_bias_0", "saved_version_U_1", "saved_version_bias_1",
    "second_order_unsupported", "explicit_projection", "noncontiguous")


def logged(item, names):
    require(all(item.get(name) is True for name in names), "Recorded semantic predicate failed")
    return {name: "producer assertion, not replayed" for name in names}


def error_type(item, expected):
    require(item.get("error", {}).get("type") == expected, "Recorded exception class differs")


def structure_case(context, retained, item, label):
    values, recorded = retained.case(item["case"])
    require(recorded == item and tuple(item["model"]) == MODEL, "Structure section/index/model")
    dtype, storage = item["dtype"], "<f8" if item["dtype"] == "float64" else "<f4"
    check_base(context, values, MODEL, 4, dtype)
    normal_seed = dyadic((4, 16), dtype=storage)
    if label != "row_isolation":
        exact(values["cotangent"], normal_seed, "Fixed structural cotangent")
    latent_fields = (("latent_before_mutation",) if label.startswith("saved_version_")
                     else ("reference_latent", "candidate_latent") if label == "explicit_projection"
                     else ("latent",) if label in ("linearity", "second_order_unsupported") else ())
    for name in latent_fields:
        value = values[name]
        require(value.shape == (4, 16) and value.dtype == storage and value.finite,
                "Retained structural latent layout: "+name)
    claimed, arithmetic = {}, {}
    if label == "row_isolation":
        wanted = [0.0]*64
        wanted[16:32] = normal_seed.values[16:32]
        exact(values["cotangent"], array(storage, (4, 16), wanted), "Row-one-only cotangent")
        for role in ("reference_", "candidate_"):
            check_gradients(values, 4, dtype, role)
        arithmetic = compare(prefixed(values, "reference_", FIELDS),
                             prefixed(values, "candidate_", FIELDS), dtype)
        compare_record(arithmetic, item["comparison"])
        require(all(v == 0 for v in values["candidate_hidden_grad"].rows((0, 2, 3)).values)
                and item["exact_unseeded_hidden_zero"] is True and item["seeded_row"] == 1,
                "Exact unseeded hidden rows")
    elif label == "linearity":
        first, second = normal_seed, dyadic((4, 16), 7, storage)
        exact(values["cotangent_first"], first, "First linearity cotangent")
        exact(values["cotangent_second"], second, "Second linearity cotangent")
        exact(values["cotangent_sum"], sum_arrays(first, second), "Summed linearity cotangent")
        fields = FIELDS[1:]
        shapes = {"hidden_grad": (4, 16), "bias_0_grad": (4,),
                  "U_1_grad": (4, 4), "bias_1_grad": (4,)}
        for index in range(3):
            for name, shape in shapes.items():
                value = values[f"gradient_{index}_"+name]
                require(value.shape == shape and value.dtype == storage and value.finite,
                        "Linearity gradient layout")
        left = {name: sum_arrays(values["gradient_0_"+name], values["gradient_1_"+name]) for name in fields}
        right = prefixed(values, "gradient_2_", fields)
        arithmetic = compare(left, right, dtype)
        compare_record(arithmetic, item["comparison"])
        require(item["second_cotangent_offset"] == 7, "Fixed second seed")
        claimed = logged(item, ("same_retained_graph", "tensors_unchanged"))
    elif label == "frozen_body":
        exact(values["cotangent"], normal_seed, "Frozen-body cotangent")
        names = ("latent", "hidden_grad")
        require(all(values[role+name].shape == (4, 16) and values[role+name].dtype == storage
                    and values[role+name].finite for role in ("reference_", "candidate_") for name in names),
                "Frozen-body represented observables")
        arithmetic = compare(prefixed(values, "reference_", names), prefixed(values, "candidate_", names), dtype)
        compare_record(arithmetic, item["comparison"])
        require(any(v != 0 for v in values["candidate_hidden_grad"].values)
                and item["hidden_gradient_nonzero"] is True, "Nonzero frozen-body hidden derivative")
        claimed = logged(item, ("all_body_gradients_none", "body_unchanged"))
    elif label.startswith("saved_version_"):
        field = label.removeprefix("saved_version_")
        shape = (4, 16) if field == "hidden" else BODY[field]
        before, after = values["saved_before"], values["saved_after"]
        operand = values["hidden"] if field == "hidden" else values["body_"+field].cast(storage)
        exact(before, operand, "Version-test operand bound to actual baseline")
        require(before.shape == after.shape == shape and before.dtype == after.dtype == storage
                and before.finite and after.finite and before.values == after.values,
                "Numerically unchanged add_(0) operand")
        require(type(item["before_version"]) is int and type(item["after_version"]) is int
                and item["after_version"] > item["before_version"]
                and item["mutated_tensor"] == field, "Recorded version sequence")
        error_type(item, "RuntimeError")
        message = item["error"]["message"].lower()
        require("inplace" in message or "version" in message, "Recorded saved-version exception predicate")
        claimed = logged(item, ("saved_tensor_version_rejected",))
        arithmetic = dict(passed=True, saved_words_identical=before.raw == after.raw,
                          note="Actual version mutation/graph rejection is not replayed")
    elif label == "second_order_unsupported":
        value = values["first_hidden_gradient"]
        require(value.shape == (4, 16) and value.dtype == storage and value.finite
                and "unexpected_second_derivative" not in values, "Saved first derivative and missing second result")
        error_type(item, "RuntimeError")
        claimed = logged(item, ("first_order_completed", "first_order_finite", "second_derivative_rejected"))
        arithmetic = dict(passed=True, note="Only the finite saved first derivative is independently checked")
    elif label == "explicit_projection":
        for name in ACTIVE:
            before, after = values["before_projection_"+name], values["after_projection_"+name]
            bound = 1 if name == "U_1" else 4
            initial = 1.25 if name == "U_1" else -4.5 if name == "bias_1" else 4.5
            require(before.shape == BODY[name] and before.dtype == storage
                    and all(v == initial for v in before.values), "Fixed out-of-box projection input")
            wanted = array(storage, BODY[name], (min(bound, max(-bound, v)) for v in before.values))
            exact(after, wanted, "Exact explicit projection")
        arithmetic = compare({"latent": values["reference_latent"]}, {"latent": values["candidate_latent"]}, dtype)
        compare_record(arithmetic, item["comparison"])
        require(item["explicit_projection_exact"] is True, "Projection arithmetic verdict")
        require(item["rejection"]["type"] == "ValueError", "Recorded illegal-forward rejection")
        claimed = logged(item, ("illegal_forward_rejected", "forward_did_not_clip", "returns_same_module"))
    elif label == "noncontiguous":
        for role in ("contiguous_", "strided_"):
            check_gradients(values, 4, dtype, role)
        left, right = prefixed(values, "contiguous_", FIELDS), prefixed(values, "strided_", FIELDS)
        arithmetic = compare(left, right, dtype)
        compare_record(arithmetic, item["comparison"])
        identical = all(left[name].metadata == right[name].metadata for name in FIELDS)
        require(item["byte_equal"] == identical, "Contiguous/strided word-identity record")
        require(item["noncontiguous"]["hidden_contiguous"] is False
                and item["contiguous"]["hidden_contiguous"] is True, "Recorded input layout")
        claimed = {"actual Torch stride/layout": "producer assertion, not replayed"}
    else:
        raise ValueError("Unknown structural case")
    return dict(passed=bool(arithmetic["passed"] and item["passed"]), array_arithmetic=arithmetic,
                logged_only=claimed)


def structure(context, retained, section):
    require(section["expected_cases"] == section["cases"] == 20 and len(section["results"]) == 20,
            "Structure case coverage")
    lookup = {item["case"]: item for item in section["results"]}
    expected = {"structure_"+dtype+"_"+label: (dtype, label)
                for dtype in ("float64", "float32") for label in LABELS}
    require(set(lookup) == set(expected), "Exact structural case names")
    results = []
    for name, (dtype, label) in expected.items():
        item = lookup[name]
        require(item["dtype"] == dtype, "Structure dtype identity")
        results.append(attempted(name, lambda item=item, label=label:
                                 structure_case(context, retained, item, label)))
    return results


def invalid_case(context, retained, item, kind, dtype):
    values, recorded = retained.case(item["case"])
    require(recorded == item and item["kind"] == kind and item["dtype"] == dtype,
            "Invalid-case section/index identity")
    storage = "<f8" if dtype == "float64" else "<f4"
    require("unexpected_output" not in values, "Rejected forward must not retain a successful output")
    exact(values["original_id"], context.ids.prefix(4), "Invalid-case original IDs")
    body = body_for(context, MODEL, dtype)
    for name, expected in body.items():
        exact(values["original_body_"+name], expected, "Invalid-case legal baseline body")
    hidden, z = values["original_hidden"], values["original_preactivation"]
    require(hidden.shape == z.shape == (4, 16) and hidden.dtype == storage
            and z.dtype == "<f8" and hidden.finite and z.finite, "Invalid-case legal hidden baseline")
    wanted_hidden = array(storage, (4, 16), (math.tanh(v) for v in z.values))
    require(compare({"hidden": wanted_hidden}, {"hidden": hidden}, dtype)["passed"], "Original tanh relation")
    for name in ACTIVE:
        wanted = body[name].cast(storage)
        if kind == "mixed_dtype" and name == "U_1":
            wanted = wanted.cast("<f4" if storage == "<f8" else "<f8")
        if kind == name+"_box":
            changed = list(wanted.values)
            changed[0] = 1.125 if name == "U_1" else -4.125 if name == "bias_1" else 4.125
            wanted = array(wanted.dtype, wanted.shape, changed)
        exact(values["actual_"+name], wanted, "Actual invalid-test parameter words")
    if kind == "meta":
        require("actual_hidden" not in values and item["actual_input"]["device"] == "meta"
                and item["actual_input"]["shape"] == [4, 16],
                "Recorded unmaterialized meta input")
    else:
        actual = values["actual_hidden"]
        if kind in ("empty", "batch_129", "width_15", "integer"):
            shape = {"empty": (0, 16), "batch_129": (129, 16),
                     "width_15": (4, 15), "integer": (4, 16)}[kind]
            target_dtype = "<i8" if kind == "integer" else storage
            require(actual.shape == shape and actual.dtype == target_dtype
                    and all(v == 0 for v in actual.values), "Invalid shape/dtype zero operand")
        elif kind in ("nan", "infinity", "hidden_box"):
            width = len(hidden.raw)//64
            require(actual.shape == hidden.shape and actual.dtype == storage
                    and actual.raw[width:] == hidden.raw[width:], "Single changed invalid hidden coordinate")
            first = actual.values[0]
            require((kind == "nan" and math.isnan(first))
                    or (kind == "infinity" and first == math.inf)
                    or (kind == "hidden_box" and first == 1.125), "Invalid hidden precondition")
        else:
            exact(actual, hidden, "Unchanged valid hidden input for other rejection")
        require(item["actual_input"]["shape"] == list(actual.shape)
                and item["actual_input"]["device"] == "cpu", "Recorded actual input layout")
    wanted_dtype = "torch.int64" if kind == "integer" else "torch."+dtype
    require(item["actual_input"]["dtype"] == wanted_dtype, "Recorded actual input dtype")
    wanted_steps = {"steps_negative": -1, "steps_65": 65, "steps_bool": True}.get(kind, 4)
    require(item["actual_input"]["steps"] == wanted_steps
            and type(item["actual_input"]["steps"]) is type(wanted_steps), "Recorded invalid step argument")
    error_type(item, "ValueError")
    claimed = logged(item, ("rejected", "module_body_unchanged", "live_physics_restored"))
    return dict(passed=item["passed"] is True, array_preconditions_checked=True, logged_only=claimed)


def overflow_case(retained, item):
    values, recorded = retained.case(item["case"])
    require(recorded == item, "Overflow section/index identity")
    value = values["finite_binary64_input"]
    maximum = float.fromhex("0x1.fffffffffffffp+1023")
    require(value.dtype == "<f8" and value.shape == (4,) and value.finite
            and all(x == maximum for x in value.values) and "unexpected_float32" not in values,
            "Finite F64 overflow input retained")
    error_type(item, "ArithmeticError")
    require(item["rejected"] is True and item["finite_binary64_input"] is True
            and item["requested_output_dtype"] == "float32", "Logged overflow rejection")
    return dict(passed=item["passed"] is True, array_preconditions_checked=True,
                logged_only={"actual cast guard exception": "producer assertion, not replayed"})


def invalid(context, retained, section):
    require(section["expected_cases"] == section["cases"] == 35 and len(section["results"]) == 35,
            "Invalid-case coverage")
    lookup = {item["case"]: item for item in section["results"]}
    expected = {"invalid_"+dtype+"_"+kind: (kind, dtype)
                for dtype in ("float64", "float32") for kind in KINDS}
    require(set(lookup) == set(expected) | {"invalid_float32_cast_overflow"}, "Exact invalid-case names")
    results = []
    for name, (kind, dtype) in expected.items():
        results.append(attempted(name, lambda name=name, kind=kind, dtype=dtype:
                                 invalid_case(context, retained, lookup[name], kind, dtype)))
    name = "invalid_float32_cast_overflow"
    results.append(attempted(name, lambda: overflow_case(retained, lookup[name])))
    return results
