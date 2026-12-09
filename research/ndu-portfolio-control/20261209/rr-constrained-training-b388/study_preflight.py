"""Three forced extra-branch controls, original path/gradient parity, zero updates."""

import gzip
import json

import torch

from admission import require, sha, write
from bridge_parity import references
from risk_bridge import combined
from rr_training_case import combined_head_check, derivative, evaluate, generate, release


def difference(actual, expected):
    require(len(actual) == len(expected), "Gradient population differs")
    maximum, absolute = 0.0, 0.0
    for left, right in zip(actual, expected, strict=True):
        require(left is not None and right is not None and left.shape == right.shape, "Absent or different gradient coordinate")
        error = (left - right).abs()
        absolute = max(absolute, float(error.max()))
        maximum = max(maximum, float((error / (1 + left.abs() + right.abs())).max()))
    require(maximum <= 1e-9, "Complete generator derivative parity or linearity differs")
    return {"max_scaled_error": maximum, "max_absolute_error": absolute, "tolerance": 1e-9}


def run(experiment, model, declared, geometry, protocol, p, directory, operations, context):
    before = experiment.digest(model.state_dict())
    bundle = generate(experiment, model, declared, geometry, protocol, p, directory, operations, context)
    require(len(bundle["leaves"]) == 5 and sum(len(item["edge_scores"]) for item in bundle["items"]) == 15,
            "The forced control must include exactly one complete extra off-path branch")
    # Every candidate and every reference is complete before any full target access.
    reference = references(experiment, model, bundle, declared, directory, operations)
    case = evaluate(experiment, bundle, declared, protocol, p, directory, operations, context)
    operations.record("kernel_loss", "attempt", ("original_reference",))
    ref_forms, ref_receipt = experiment.forms(reference["observations"], reference["factors"], case["targets"], case["weights"], case["sampled"])
    operations.record("kernel_loss", "returned", ("original_reference",))
    ref_joint = ref_forms["joint", "target_text_rb"]
    ref_cv, ref_cv_receipt = experiment.build_cv(ref_joint, reference["factors"], reference["means"], reference["latents"], case["targets"], case["weights"])
    with gzip.open(directory / "REFERENCE_RISK_LOSS.json.gz", "xt") as handle:
        json.dump(ref_receipt, handle, sort_keys=True, allow_nan=False)
    write(directory / "REFERENCE_RISK_CV.json", ref_cv_receipt)
    require(ref_joint.risk.hex() == case["bridge"]["joint"].risk.hex()
            and float(ref_cv.detach()).hex() == float(case["bridge"]["cv_objective"].detach()).hex(),
            "The risk bridge changed the original finite primal")
    scalar_errors = []
    for actual, original in zip(case["bridge"]["factors"], reference["factors"], strict=True):
        for key in ("kernel_score", "media_score", "full_emission_score"):
            error = float((actual[key].detach() - original[key].detach()).abs())
            require(error <= 1e-10, "Selected complete-path score changed: " + key)
            scalar_errors.append({"field": key, "max_abs_error": error})
    ref_grad, _ = derivative(experiment, model, ref_cv, reference["leaves"], directory, "REFERENCE_RISK_GRADIENT", operations)
    actual_grad, _ = derivative(experiment, model, case["bridge"]["cv_objective"], case["leaves"], directory,
                                "SELECTED_RISK_GRADIENT", operations, retain=True, allow_absent_heads=True)
    parity = difference(actual_grad[:55], ref_grad[:55])
    selected_positions = {id(leaf): i for i, leaf in enumerate(case["bridge"]["selected"])}
    selected_heads, reference_heads, absent = [], [], []
    for index, leaf in enumerate(case["leaves"]):
        pair = actual_grad[55 + 2*index:55 + 2*index + 2]
        if id(leaf) in selected_positions:
            i = selected_positions[id(leaf)]
            selected_heads.extend(pair)
            reference_heads.extend(ref_grad[55 + 2*i:55 + 2*i + 2])
        else:
            require(all(value is None for value in pair), "An off-path terminal entered the proper-risk gradient")
            absent.append(index)
    require(len(absent) == 1, "Forced off-path control was lost")
    head_parity = difference(selected_heads, reference_heads)
    analytic_risk = experiment.head_check(tuple(reference_heads), ref_joint.logit_reference)
    raw_grad, _ = derivative(experiment, model, case["ndu"]["raw"], case["leaves"], directory, "NDU_RAW_GRADIENT", operations, retain=True)
    cv_grad, _ = derivative(experiment, model, case["ndu"]["whole_tree_gaussian_cv"], case["leaves"], directory,
                            "NDU_CV_GRADIENT", operations, retain=True)
    value = combined(case["ndu"], case["bridge"], "cv_fixed_risk", .5, protocol["risk_cap"])
    mixed, _ = derivative(experiment, model, value, case["leaves"], directory, "COMBINED_HALF_RISK_GRADIENT", operations)
    linear = difference(mixed[:55], [left + .5 * right for left, right in zip(cv_grad[:55], actual_grad[:55], strict=True)])
    text_checks = {"ndu_raw": combined_head_check(case, raw_grad, "raw_ndu", 0.0),
                   "ndu_cv": combined_head_check(case, cv_grad, "cv_ndu", 0.0),
                   "combined": combined_head_check(case, mixed, "cv_fixed_risk", .5)}
    require(experiment.digest(model.state_dict()) == before and all(param.grad is None for param in model.parameters()),
            "Bridge qualification changed model state or accumulated gradients")
    result = {**case["summary"], "status": "complete_original_path_and_proper_risk_gradient_bridge_control",
              "original_references": 4, "actual_outputs_including_references": 9, "actual_cores_including_references": 27,
              "actual_encoders": 5, "actual_autograd_calls": 5, "optimizer_updates": 0,
              "complete_path_parity": reference["parity"], "selected_score_errors": scalar_errors,
              "all55_risk_gradient_parity": parity, "selected_text_gradient_parity": head_parity,
              "off_path_heads_absent": absent, "analytic_risk_text": analytic_risk,
              "combined_full_gradient_linearity": linear, "combined_analytic_text_checks": text_checks,
              "not_in_any_training_FIT_or_confirmation_population": True}
    write(directory / "RESULTS.json", result)
    release(case, context)
    return result
