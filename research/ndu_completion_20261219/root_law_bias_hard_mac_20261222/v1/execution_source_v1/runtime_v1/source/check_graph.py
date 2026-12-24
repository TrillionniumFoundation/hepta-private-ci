"""One deterministic full-architecture fixture versus a separate five-route scalar derivative."""
import math
import traceback
import numpy as np
import torch
from model import JointLowCost, GENERATOR_SHAPES
from pinned_inputs import model_identity
from reference_graph import reference_row
from check_geometry import save

TOLERANCE = 1e-10
MISSING_CHAIN_MIN_GAP = 1e-8
NAMES = ("moment", "quality", "pixel_error")


def analytic(omit=None):
    # No model, autograd, terminal_mass, or proposal code is used by this reference.
    y = 1.0 / (1.0 + math.exp(-0.25))
    dy = y * (1.0 - y)
    u = 1.0 / (1.0 + math.exp(-0.75 * y))
    du = u * (1.0 - u) * 0.75 * dy
    z, z0 = math.tanh(0.5 * y), math.tanh(0.25)
    v, v0 = math.exp(z) / (9.0 + math.exp(z)), math.exp(z0) / (9.0 + math.exp(z0))
    dv = v * (1.0 - v) * (1.0 - z * z) * 0.5 * dy
    error, de = 8.0 * (y - 1.0) ** 2 / 323.0, 16.0 * (y - 1.0) * dy / 323.0
    base_error = 2.0 / 323.0
    if omit == "post_I_actor":
        du = 0.0
    elif omit == "IT_text":
        dv = 0.0
    elif omit == "direct_image":
        de = 0.0
    elif omit is not None:
        raise ValueError("unknown_omitted_chain")
    denominator = 2.0 + math.exp(0.375)
    s, t, image = 1.0 / denominator, math.exp(0.375) / denominator, 1.0 / denominator
    routes = (
        ("STOP", s, 0.0, 0.1, 0.0, base_error, 0.0, 6080),
        ("T", t / 2.0, 0.0, v0, 0.0, base_error, 0.0, 9568),
        ("TI", t / 2.0, 0.0, v0, 0.0, error, de, 14496),
        ("I", image * (1.0 - u), -image * du, 0.1, 0.0, error, de, 11296),
        ("IT", image * u, image * du, v, dv, error, de, 14496))
    totals, derivatives, rows = [0.0] * 3, [0.0] * 3, []
    for name, p, dp, correct, dc, pixel, derror, cost in routes:
        good, bad = math.exp(-5.0 * ((1.0 - pixel) - 5e-6 * cost)), math.exp(5.0 * 5e-6 * cost)
        mixture = correct * good + (1.0 - correct) * bad
        dmix = dc * (good - bad) + correct * good * 5.0 * derror
        values = (p * mixture, p * correct * (1.0 - pixel), p * pixel)
        grad = (dp * mixture + p * dmix,
                dp * correct * (1.0 - pixel) + p * dc * (1.0 - pixel) - p * correct * derror,
                dp * pixel + p * derror)
        totals = [a + b for a, b in zip(totals, values)]
        derivatives = [a + b for a, b in zip(derivatives, grad)]
        rows.append(dict(route=name, probability=p, probability_derivative=dp,
                         correct_probability=correct, correct_derivative=dc, pixel=pixel,
                         pixel_derivative=derror, cost=cost, values=values, derivatives=grad))
    return dict(values=dict(zip(NAMES, totals)), derivatives=dict(zip(NAMES, derivatives)), routes=rows)


def fixture():
    generator = {name: np.zeros(shape, dtype=np.float64) for name, shape in GENERATOR_SHAPES.items()}
    generator["image_refiner.2.bias"][0] = 0.25
    generator["text_refiner.0.weight"][0, 26] = 0.5
    generator["text_refiner.2.weight"][0, 0] = 1.0
    actor = dict(standard_weight=np.zeros((96, 3), dtype=np.float64),
                 standard_bias=np.zeros(3, dtype=np.float64), mean=np.zeros(96, dtype=np.float64),
                 scale=np.ones(96, dtype=np.float64))
    actor["standard_weight"][26, 1] = 0.75
    model = JointLowCost(generator, actor).requires_grad_(False).eval()
    inputs = torch.zeros((1, 128), dtype=torch.float64)
    target = torch.full((1, 64), 0.5, dtype=torch.float64)
    target[0, 0] = 1.0
    label = torch.zeros(1, dtype=torch.int64)
    return model, inputs, target, label


def run(records, checkpoint, evidence):
    model, inputs, target, label = fixture()
    original, record = model_identity(model), {}
    evidence["actual_graph"] = record
    bias = model.theta["image_refiner__2__bias"]
    primary, restored = None, False
    try:
        bias.requires_grad_(True)
        with torch.enable_grad():
            values, gradients, arrays = reference_row(model, inputs, target, label, bias, checkpoint,
                                                       dict(qualification="fixed_scalar_chain"), record)
        evidence["actual_arrays"] = arrays
    except BaseException as error:
        primary = error
        evidence["graph_failure"] = dict(type=type(error).__name__, message=str(error), traceback=traceback.format_exc())
    finally:
        try:
            bias.requires_grad_(False)
            restored = (model_identity(model) == original and not any(p.requires_grad or p.grad is not None
                         for p in model.parameters()) and record.get("observer_restored") is True)
        except BaseException as error:
            evidence["cleanup_failure"] = dict(type=type(error).__name__, message=str(error))
            if primary is None:
                primary = error
    if primary is not None:
        raise primary
    correct = analytic()
    missing = {k: analytic(k) for k in ("post_I_actor", "IT_text", "direct_image")}
    close = lambda a, b: abs(a - b) <= TOLERANCE * (1.0 + abs(b))
    gaps = {k: max(abs(correct["derivatives"][n] - v["derivatives"][n]) for n in NAMES)
            for k, v in missing.items()}
    checks = dict(actual_row_complete=record["completed"] and record["observer_restored"] is True,
        actual_dense_15=len(record["forward"]["calls"]) == 15
            and all(c["operation_returned"] and c["returned"] for c in record["forward"]["calls"]),
        actual_forward_MAC_646432=record["forward"]["attempted_macs"] == record["forward"]["returned_macs"] == 646432,
        actual_reverse_3=len(record["reverse_calls"]) == 3 and all(c["validated"] for c in record["reverse_calls"]),
        moment_value=close(values["moment"], correct["values"]["moment"]),
        quality_value=close(values["quality"], correct["values"]["quality"]),
        pixel_value=close(values["pixel_error"], correct["values"]["pixel_error"]),
        moment_gradient=close(gradients["moment"][0], correct["derivatives"]["moment"]),
        quality_gradient=close(gradients["quality"][0], correct["derivatives"]["quality"]),
        pixel_gradient=close(gradients["pixel_error"][0], correct["derivatives"]["pixel_error"]),
        other_coordinates_zero=all(v == 0.0 for n in NAMES for v in gradients[n][1:]),
        missing_actor_chain_detected=gaps["post_I_actor"] > MISSING_CHAIN_MIN_GAP,
        missing_IT_text_chain_detected=gaps["IT_text"] > MISSING_CHAIN_MIN_GAP,
        missing_image_chain_detected=gaps["direct_image"] > MISSING_CHAIN_MIN_GAP,
        model_and_flags_restored=restored)
    save(records, "full_graph_independent_scalar_chain", checks,
         dict(actual_values=values, actual_gradients=gradients, independent=correct,
              omitted_derivative_references=missing, omission_gaps=gaps,
              tolerance=TOLERANCE, omission_min_gap=MISSING_CHAIN_MIN_GAP,
              scope="One literal fixture. Functional wiring check only; no global true-gradient error bound."))
    return dict(cases=int(records[-1]["name"] == "full_graph_independent_scalar_chain"), checks=len(checks),
                full_architecture_trees=int(record["completed"]), forward_Dense_calls=len(record["forward"]["calls"]),
                forward_MAC=record["forward"]["returned_macs"], reverse_API_calls=len(record["reverse_calls"]), reverse_MAC=None,
                real_STEP600_reads=0, training_data_reads=0, actual_alias_or_codec_qualification=False)
