"""Predeclared rejection cases; every attempted input and exception is retained."""
import copy
import numpy as np
from qualification_candidate import make, module_values, tensor_array
from qualification_records import arrays_identity, exception_record
from qualification_reference import actual_inputs, body_arrays

MODEL = (1103, "phase_trainable", 4)
KINDS = ("empty", "batch_129", "width_15", "nan", "infinity", "hidden_box",
         "integer", "mixed_dtype", "meta", "steps_negative", "steps_65",
         "steps_bool", "bias_0_box", "U_1_box", "bias_1_box",
         "engine_mismatch", "live_physics")


def rejected_case(context, hidden, body, dtype, kind, arrays):
    torch = context.torch
    module, h = make(context, hidden, body, dtype, 4)
    tdtype = getattr(torch, dtype)
    original_dt = context.candidate.network.dt
    changed_physics = False
    if kind in ("empty", "batch_129", "width_15"):
        shape = {"empty": (0, 16), "batch_129": (129, 16), "width_15": (4, 15)}[kind]
        h = torch.zeros(shape, dtype=tdtype, requires_grad=True)
    elif kind in ("nan", "infinity", "hidden_box"):
        values = np.array(hidden, copy=True)
        values.flat[0] = {"nan": np.nan, "infinity": np.inf, "hidden_box": 1.125}[kind]
        h = torch.tensor(values, dtype=tdtype, requires_grad=True)
    elif kind == "integer":
        h = torch.zeros((4, 16), dtype=torch.int64)
    elif kind == "mixed_dtype":
        other = torch.float32 if dtype == "float64" else torch.float64
        module.U_1 = torch.nn.Parameter(module.U_1.detach().to(dtype=other))
    elif kind == "meta":
        h = torch.empty((4, 16), device="meta", dtype=tdtype, requires_grad=True)
    elif kind in ("steps_negative", "steps_65", "steps_bool"):
        module.steps = {"steps_negative": -1, "steps_65": 65, "steps_bool": True}[kind]
    elif kind.endswith("_box"):
        field = kind[:-4]
        with torch.no_grad():
            getattr(module, field).flatten()[0] = (
                1.125 if field == "U_1" else -4.125 if field == "bias_1" else 4.125)
    elif kind == "engine_mismatch":
        # Distinct engine object, while the adjoint remains bound to the original.
        module.engine = copy.copy(context.candidate)
    elif kind == "live_physics":
        changed_physics = True
    else:
        raise ValueError("Unknown fixed invalid case")
    before = module_values(module)
    arrays.update({"actual_"+name: value for name, value in before.items()})
    if h.device.type == "cpu":
        arrays["actual_hidden"] = tensor_array(h)
    description = dict(shape=list(h.shape), dtype=str(h.dtype),
                       device=h.device.type, steps=module.steps)
    rejected, error = False, None
    try:
        if changed_physics:
            context.candidate.network.dt = np.nextafter(original_dt, np.inf).item()
        output = module(h)
        arrays["unexpected_output"] = tensor_array(output)
    except ValueError as caught:
        rejected, error = True, exception_record(caught)
    finally:
        if changed_physics:
            context.candidate.network.dt = original_dt
    unchanged = arrays_identity(before) == arrays_identity(module_values(module))
    return dict(passed=rejected and unchanged, rejected=rejected, error=error,
                actual_input=description, module_body_unchanged=unchanged,
                live_physics_restored=(context.candidate.network.dt == original_dt),
                rejection_scope="PhaseInitial forward validation")


def overflow(context, arrays):
    values = np.full(4, np.finfo(np.float64).max, np.float64)
    arrays["finite_binary64_input"] = values
    rejected, error = False, None
    try:
        unexpected = context.phase.tensor_copy(values, context.torch.float32)
        arrays["unexpected_float32"] = tensor_array(unexpected)
    except ArithmeticError as caught:
        rejected, error = True, exception_record(caught)
    return dict(passed=rejected, rejected=rejected, error=error,
                scope="tensor_copy cast guard; these values are outside the legal body box",
                finite_binary64_input=True, requested_output_dtype="float32")


def run(context, evidence):
    results = []
    for dtype in ("float64", "float32"):
        z, hidden, body = actual_inputs(context, MODEL, 4, dtype)
        for kind in KINDS:
            name = "invalid_"+dtype+"_"+kind
            arrays = dict(original_hidden=hidden, original_preactivation=z,
                          original_id=context.ids[:4], **body_arrays(body, "original_body"))
            item = dict(case=name, dtype=dtype, kind=kind, passed=False)
            try:
                item.update(rejected_case(context, hidden, body, dtype, kind, arrays))
            except Exception as error:
                item["unexpected_error"] = exception_record(error)
            evidence.add(name, arrays, item)
            results.append(item)
    arrays = {}
    item = dict(case="invalid_float32_cast_overflow", passed=False)
    try:
        item.update(overflow(context, arrays))
    except Exception as error:
        item["unexpected_error"] = exception_record(error)
    evidence.add(item["case"], arrays, item)
    results.append(item)
    return dict(passed=len(results) == 35 and all(item["passed"] for item in results),
                expected_cases=35, cases=len(results), results=results)
