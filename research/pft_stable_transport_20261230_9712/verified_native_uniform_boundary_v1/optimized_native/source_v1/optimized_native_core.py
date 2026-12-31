"""Read-only native scorer replay of a sealed optimized candidate; no construction."""
import ast
import hashlib
import numpy as np

SHAPES = {"base_ln_weight": (768,), "base_ln_bias": (768,), "base_w1": (768, 768),
          "base_b1": (768,), "a1": (2, 768), "b1": (4, 2), "base_w3": (768,),
          "base_b3": (1,), "a3": (1, 768), "b3": (1, 1)}
EXTRA = {"left": ((768, 2), "float64"), "right": ((764, 2), "float64"),
         "selected_rows": ((764,), "int64"), "targets": ((6, 7), "float64"), "u": ((1,), "float64")}
OUTPUT_SHAPES = {"h1": (1, 7, 768), "z": (1, 7, 768), "h3": (1, 7, 768), "logits": (1, 7)}
TARGET_KEYS = {"h1": "h1", "z": "native_z", "h3": "captured_h3", "logits": "captured_logits"}


def new_trace():
    return {"status": "running", "phase": "binding", "work": {
        "parent_conversions_attempted": 0, "parent_conversions_completed": 0,
        "candidate_arrays_checked_attempted": 0, "candidate_arrays_checked_completed": 0,
        "field_checks_attempted": 0, "field_checks_completed": 0,
        "parameter_tensor_copies_attempted": 0, "parameter_tensor_copies_completed": 0,
        "baseline_scorer_forwards_started": 0, "baseline_scorer_forwards_returned": 0,
        "baseline_groups_verified": 0, "candidate_scorer_forwards_started": 0,
        "candidate_scorer_forwards_returned": 0, "candidate_groups_verified": 0}}


def increment(trace, key):
    trace["work"][key] = trace["work"].get(key, 0) + 1


def array_record(value):
    return {"shape": list(value.shape), "dtype": str(value.dtype),
            "sha256": hashlib.sha256(np.ascontiguousarray(value).tobytes()).hexdigest()}


def bits_equal(left, right):
    return left.shape == right.shape and left.dtype == right.dtype and left.tobytes(order="C") == right.tobytes(order="C")


def check_fields(values, expected, trace):
    if set(values) != set(SHAPES) or set(expected) != set(SHAPES):
        raise ValueError("complete_ten_field_roster_required")
    for key, shape in SHAPES.items():
        increment(trace, "field_checks_attempted")
        value = values[key]
        if value.shape != shape or value.dtype.str != "<f4" or not np.isfinite(value).all():
            raise ValueError("field_shape_dtype_or_finiteness_invalid:" + key)
        if array_record(value) != expected[key]:
            raise ValueError("field_bytes_not_expected:" + key)
        increment(trace, "field_checks_completed")


def bind_arrays(data, candidate, manifest, trace):
    if set(candidate) != set(SHAPES) | set(EXTRA) or set(manifest["candidate_arrays"]) != set(candidate):
        raise ValueError("candidate_fifteen_array_roster_changed")
    specifications = {key: (shape, "float32") for key, shape in SHAPES.items()}
    specifications.update(EXTRA)
    for key, (shape, dtype) in specifications.items():
        increment(trace, "candidate_arrays_checked_attempted")
        value = candidate[key]
        if value.shape != shape or value.dtype != np.dtype(dtype) or value.dtype.byteorder == ">" or not np.isfinite(value).all():
            raise ValueError("candidate_array_shape_dtype_or_finiteness_invalid:" + key)
        if array_record(value) != manifest["candidate_arrays"][key]:
            raise ValueError("candidate_array_bytes_changed:" + key)
        increment(trace, "candidate_arrays_checked_completed")
    rows = candidate["selected_rows"]
    if rows[0] < 4 or rows[-1] >= 768 or not (np.diff(rows) > 0).all():
        raise ValueError("selected_rows_not_unique_ascending_4_to_767")
    if not 0 < candidate["u"][0] <= 1:
        raise ValueError("frozen_scale_u_outside_domain")
    original = {}
    for key in SHAPES:
        increment(trace, "parent_conversions_attempted")
        original[key] = np.array(data[key], dtype=np.float32, order="C", copy=True)
        increment(trace, "parent_conversions_completed")
    final = {key: candidate[key].copy() for key in SHAPES}
    check_fields(original, manifest["original_fields"], trace)
    check_fields(final, manifest["final_fields"], trace)
    mask = np.ones(768, dtype=bool)
    mask[rows] = False
    if not bits_equal(original["base_w1"][mask], final["base_w1"][mask]):
        raise ValueError("nonselected_body_words_changed")
    if not bits_equal(original["base_w3"][mask], final["base_w3"][mask]):
        raise ValueError("nonselected_head_words_changed")
    if any(not bits_equal(original[key], final[key]) for key in SHAPES if key not in {"base_w1", "base_w3"}):
        raise ValueError("other_eight_fields_changed")
    if data["marker_m"].shape != (6, 7, 768) or not np.isfinite(data["marker_m"]).all():
        raise ValueError("original_marker_shape_or_finiteness_invalid")
    for key, target in TARGET_KEYS.items():
        expected = (6,) + OUTPUT_SHAPES[key][1:]
        if data[target].shape != expected or not np.isfinite(data[target]).all():
            raise ValueError("captured_baseline_shape_or_finiteness_invalid:" + key)
    slots = data["target_slots"]
    if slots.dtype != np.int64 or slots.shape != (6,) or not ((slots >= 0) & (slots < 7)).all():
        raise ValueError("target_slots_invalid")
    return original, final, rows


def frozen_native_function(source):
    tree = ast.parse(source)
    definitions = [node for node in tree.body if isinstance(node, ast.FunctionDef) and node.name == "native_forward"]
    if len(definitions) != 1:
        raise ValueError("unique_frozen_native_forward_required")
    node = definitions[0]
    if ([a.arg for a in node.args.args] != ["data", "parameters", "torch", "calls", "label"]
            or node.args.posonlyargs or node.args.kwonlyargs or node.args.vararg or node.args.kwarg
            or node.args.defaults or node.decorator_list or node.returns is not None):
        raise ValueError("frozen_native_forward_signature_changed")
    namespace = {"np": np}
    exec(compile(ast.Module(body=[node], type_ignores=[]), "sealed_original_native_forward.py", "exec"), namespace)
    return namespace["native_forward"]


class CallBudget(dict):
    def __init__(self, trace, checkpoint=None):
        super().__init__(baseline_scorer_forwards=0, candidate_scorer_forwards=0)
        self.trace = trace
        self.checkpoint = checkpoint

    def __setitem__(self, key, value):
        if key not in self or type(value) is not int or value != self[key] + 1 or value > 6:
            raise ValueError("native_forward_budget_or_counter_contract_violated")
        super().__setitem__(key, value)
        self.trace["work"][key + "_started"] = value
        if self.checkpoint is not None:
            self.checkpoint()


def readback(parameters):
    return {key: value.detach().cpu().contiguous().numpy().copy() for key, value in parameters.items()}


def allocate(values, torch, state, name, trace):
    parameters = {}
    state[name] = parameters
    for key in SHAPES:
        increment(trace, "parameter_tensor_copies_attempted")
        parameters[key] = torch.from_numpy(values[key].copy())
        increment(trace, "parameter_tensor_copies_completed")
    return parameters


def replay_groups(data, parameters, native_forward, torch, calls, phase, arrays, baseline, trace, checkpoint):
    label = phase + "_scorer_forwards"
    for index in range(6):
        trace.update(phase=phase, group_started=index)
        result = native_forward({"marker_m": data["marker_m"][index:index + 1]}, parameters, torch, calls, label)
        increment(trace, label + "_returned")
        if checkpoint is not None:
            checkpoint()
        if calls[label] != index + 1 or set(result) != set(OUTPUT_SHAPES):
            raise ValueError("native_function_return_or_counter_contract_changed")
        for key, shape in OUTPUT_SHAPES.items():
            value = result[key]
            if value.shape != shape or value.dtype.str != "<f4":
                raise ValueError("native_output_shape_or_dtype_changed:" + key)
            arrays.setdefault(phase + "_" + key, []).append(value.copy())
            if not np.isfinite(value).all():
                raise ValueError("native_output_nonfinite:" + key)
            if phase == "baseline":
                target = np.asarray(data[TARGET_KEYS[key]][index:index + 1], dtype=np.float32)
                if not bits_equal(value, target):
                    raise ValueError("baseline_not_bitwise_equal:" + key)
            elif key == "h1" and not bits_equal(value, baseline[index]):
                raise ValueError("candidate_LayerNorm_h1_changed")
        increment(trace, phase + "_groups_verified")
        if checkpoint is not None:
            checkpoint()


def combine_outputs(arrays):
    return {key: np.concatenate(values, axis=0) for key, values in arrays.items() if values}


def replay(data, original, final, manifest, native_forward, torch, trace, state, arrays, checkpoint=None):
    calls = CallBudget(trace, checkpoint)
    original_parameters = allocate(original, torch, state, "original_parameters", trace)
    check_fields(readback(original_parameters), manifest["original_fields"], trace)
    replay_groups(data, original_parameters, native_forward, torch, calls, "baseline", arrays, None, trace, checkpoint)
    check_fields(readback(original_parameters), manifest["original_fields"], trace)
    candidate_parameters = allocate(final, torch, state, "candidate_parameters", trace)
    check_fields(readback(candidate_parameters), manifest["final_fields"], trace)
    replay_groups(data, candidate_parameters, native_forward, torch, calls, "candidate", arrays, arrays["baseline_h1"], trace, checkpoint)
    check_fields(readback(original_parameters), manifest["original_fields"], trace)
    check_fields(readback(candidate_parameters), manifest["final_fields"], trace)
    if calls != {"baseline_scorer_forwards": 6, "candidate_scorer_forwards": 6}:
        raise ValueError("complete_twelve_forward_roster_required")
    return {"baseline_all_bitwise_equal": True, "captured_h1_bitwise_unchanged": True,
            "all_ten_applied_fields_match_expected": True, "original_parameter_buffers_unchanged": True,
            "nonselected_body_and_head_words_unchanged": True, "calls": dict(calls),
            "groups_concatenated_as_inputs": False, "scorer_includes_LayerNorm": True,
            "encoder_forwards": 0, "new_candidates_constructed": 0, "f64_reference_forwards": 0}


def metrics(logits, slots):
    values = logits.astype(np.float64)
    exp = np.exp(values - values.max(axis=1, keepdims=True))
    probabilities = exp / exp.sum(axis=1, keepdims=True)
    target = probabilities[np.arange(6), slots]
    desired = np.full((6, 7), 99 / 6000, dtype=np.float64)
    desired[np.arange(6), slots] = 901 / 1000
    return {"target_probabilities": target.tolist(), "minimum_target_probability": float(target.min()),
            "all_float64_probability_observations_ge_0_9": bool((target >= 0.9).all()),
            "argmax_slots": np.argmax(values, axis=1).tolist(),
            "correct_groups": int(np.sum(np.argmax(values, axis=1) == slots)),
            "probability_max_abs_residual": float(np.max(np.abs(probabilities - desired))),
            "strict_real_probability_bound_completed": False}
