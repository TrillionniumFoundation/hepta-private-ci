"""Finite parameters in the unchanged original model; four explicit STOP runs."""
import math
import struct

import torch
from torch import nn

from experiments.multimodal_output_portfolio.initial_state_hcsn_20261228.model import InitialStatePortfolio
from public_cohort.binding import (model_binding, parameter_content_digest,
                                  public_inputs, rng_state, tensor_bytes)
from .config import (CONSTRUCTOR_SEED, CUES, DIMENSION, EMBEDDING_A, INITIALIZER_B,
                     OUTPUT_ATOL, PARAMETERS, PARAMETER_TENSORS, WIDTH)


def inspect(model, budget):
    budget.add("inspection_scalar_reserve", 6 * PARAMETERS)
    return model_binding(model, budget, empty_grad=True)


def capture_rng(budget):
    budget.add("rng_snapshots", 1)
    return rng_state()


def construct(predictions, budget, writer, state, objects):
    state.update(complete=False, phase="initialize", rng_before=capture_rng(budget),
                 initialization_attempts=0, returned_forwards=[], linear_attempts=[])
    if torch.get_default_dtype() is not torch.float32 or torch.get_default_device().type != "cpu":
        raise ValueError("original_constructor_default_profile")
    budget.add("initializations", 1)
    state["initialization_attempts"] = 1
    model = InitialStatePortfolio(DIMENSION, WIDTH, CONSTRUCTOR_SEED)
    objects["model"] = model
    model = model.to(device="cpu", dtype=torch.float64).eval()
    state["rng_after_initialization"] = capture_rng(budget)
    state["before"] = inspect(model, budget)
    state["phase"] = "finite_parameter_assignment"
    t = math.tanh(EMBEDDING_A)
    delta = 1.0 / (1.0 + math.exp(-INITIALIZER_B)) - 0.5
    if not math.isfinite(t) or not math.isfinite(delta) or min(t, delta) <= 0:
        raise ArithmeticError("fixed_construction_constants")
    state.update(tanh_a=t, sigmoid_b_minus_half=delta, zeroed_tensors=0,
                 assigned_words_complete=0, maximum_readout_coefficient=0.0)
    with torch.no_grad():
        budget.add("parameter_zero_words", PARAMETERS)
        for _, parameter in model.named_parameters():
            parameter.zero_()
            state["zeroed_tensors"] += 1
        for cue in range(CUES):
            budget.add("parameter_assign_words", 1)
            model.mode_embedding[cue, cue] = EMBEDDING_A
            state["assigned_words_complete"] += 1
        for mode in range(CUES):
            for cue in range(CUES):
                budget.add("parameter_assign_words", 1)
                model.initializer.weight[mode * 2 * WIDTH + cue, cue] = INITIALIZER_B / t
                state["assigned_words_complete"] += 1
        for mode, readout in enumerate(model.readouts):
            for coordinate in range(DIMENSION):
                coefficients = tuple(predictions[cue][mode][coordinate] / delta for cue in range(CUES))
                bias = -0.5 * math.fsum(coefficients)
                if not all(math.isfinite(x) and abs(x) <= 8 for x in coefficients + (bias,)):
                    raise ValueError("finite_constructed_parameter_domain")
                budget.add("parameter_assign_words", CUES + 1)
                for cue, value in enumerate(coefficients):
                    readout.weight[coordinate, cue] = value
                    state["assigned_words_complete"] += 1
                readout.bias[coordinate] = bias
                state["assigned_words_complete"] += 1
                state["maximum_readout_coefficient"] = max(
                    state["maximum_readout_coefficient"], *(abs(x) for x in coefficients + (bias,)))
        # This supports a greedy STOP too; only explicit path () is exercised.
        budget.add("parameter_assign_words", 1)
        model.actor.bias[0] = 1.0
        state["assigned_words_complete"] += 1
    state["constructed"] = inspect(model, budget)
    state["parameter_content_digest"] = parameter_content_digest(state["constructed"])
    features, observed, keys = public_inputs(budget)
    state["public_keys"] = keys
    state["phase"] = "four_original_stop_forwards"
    handles, primary, actual = [], None, []
    names = {id(module): name for name, module in model.named_modules()}

    def linear_before(module, arguments):
        if len(arguments) != 1 or not isinstance(arguments[0], torch.Tensor):
            raise ValueError("linear_input_shape")
        x = arguments[0]
        if x.numel() != module.in_features or x.shape[-1] != module.in_features:
            raise ValueError("batch_one_linear_only")
        row = {"name": names[id(module)], "weight_macs": module.in_features * module.out_features,
               "bias_adds": module.out_features, "entered": False}
        state["linear_attempts"].append(row)
        budget.add("model_linear_entries", 1)
        budget.add("model_weight_macs", row["weight_macs"])
        budget.add("model_bias_adds", row["bias_adds"])
        row["entered"] = True

    try:
        for module in model.modules():
            if type(module) is nn.Linear:
                handles.append(module.register_forward_pre_hook(linear_before))
        with torch.no_grad():
            for cue in range(CUES):
                row = {"cue": cue, "complete": False, "returned": False,
                       "path": [], "maximum_abs_output_error": None}
                state["returned_forwards"].append(row)
                budget.add("model_forwards", 1)
                value, path = model.run(features[cue:cue + 1], observed[cue:cue + 1], path=())
                objects["last_returned_output"] = value
                row["returned"] = True
                if path != () or tuple(value.shape) != (1, CUES, DIMENSION):
                    raise ValueError("original_explicit_stop_output")
                raw = tensor_bytes(value, budget)
                pin = writer.write(f"cue{cue}-actual-output.f64le", raw)
                flat = struct.unpack("<" + "d" * (CUES * DIMENSION), raw)
                if not all(math.isfinite(x) for x in flat):
                    raise ArithmeticError("nonfinite_actual_output")
                target = tuple(x for mode in predictions[cue] for x in mode)
                error = max(abs(a - b) for a, b in zip(flat, target, strict=True))
                row.update(output=pin, maximum_abs_output_error=error)
                if error > OUTPUT_ATOL:
                    raise ArithmeticError("finite_construction_output_mismatch")
                actual.append(tuple(tuple(flat[m * DIMENSION:(m + 1) * DIMENSION]) for m in range(CUES)))
                row["complete"] = True
    except BaseException as error:
        primary = error
        raise
    finally:
        removal_errors = []
        for handle in handles:
            try:
                handle.remove()
            except BaseException as error:
                row = {"phase": "remove_own_hook", "type": type(error).__name__, "message": str(error)[:1024]}
                budget.cleanup_errors.append(row)
                removal_errors.append(row)
        state["hooks_registered"] = len(handles)
        state["hook_removal_errors"] = removal_errors
        if primary is None and removal_errors:
            raise RuntimeError("own_hook_cleanup_failed")
    state["after_validation"] = inspect(model, budget)
    if state["after_validation"] != state["constructed"]:
        raise ValueError("parameter_or_object_changed_during_validation")
    state["rng_after_validation"] = capture_rng(budget)
    if state["rng_after_validation"] != state["rng_after_initialization"]:
        raise ValueError("unexpected_rng_consumption_after_constructor")
    state["phase"] = "save_all_parameters"
    pieces, descriptor, offset = [], [], 0
    for name, parameter in model.named_parameters():
        raw = tensor_bytes(parameter, budget)
        pieces.append(raw)
        descriptor.append({"name": name, "shape": list(parameter.shape), "dtype": str(parameter.dtype),
                           "offset": offset, "bytes": len(raw)})
        offset += len(raw)
    if len(descriptor) != PARAMETER_TENSORS or offset != 8 * PARAMETERS:
        raise ValueError("complete_parameter_serialization")
    state["weights"] = writer.write("constructed-weights.f64le", b"".join(pieces))
    state["weight_descriptor"] = writer.json("constructed-weights.json", descriptor)
    state.update(complete=True, phase="complete", rates_entries=0, actor_entries=0,
                 backward_entries=0, explicit_stop_not_finite_random_actor=True)
    return tuple(actual)


def failure_snapshot(objects, writer, budget, state):
    """Capture existing tensors only, from an independent finalization byte pool."""
    model = objects.get("model")
    if model is None:
        return
    pieces, rows, offset = [], [], 0
    for name, parameter in model.named_parameters():
        n = parameter.numel() * parameter.element_size()
        budget.reserve("failure_snapshot_bytes", n)
        raw = parameter.detach().contiguous().cpu().numpy().tobytes(order="C")
        if len(raw) != n:
            raise ValueError("failure_snapshot_tensor_size")
        rows.append({"name": name, "shape": list(parameter.shape), "dtype": str(parameter.dtype),
                     "bytes": len(raw), "offset": offset})
        offset += len(raw)
        pieces.append(raw)
    state["failure_weights"] = writer.write("failure-current-weights.bin", b"".join(pieces), failure=True)
    state["failure_weight_descriptor"] = writer.json("failure-current-weights.json", rows, failure=True)
    output = objects.get("last_returned_output")
    if output is not None:
        budget.reserve("failure_snapshot_bytes", output.numel() * output.element_size())
        raw = output.detach().contiguous().cpu().numpy().tobytes(order="C")
        state["failure_last_output"] = writer.write("failure-last-returned-output.bin", raw, failure=True)
