"""One declared clipped primal update followed by one retained dual update."""

import math

import torch

from admission import require, sha, write
from risk_bridge import combined, next_multiplier
from rr_training_case import combined_head_check, derivative, evaluate, generate, release
from train_state import dual_state


def step(experiment, model, optimizer, declared, geometry, run, dual, p, rr_profile, directory, operations, context):
    experiment.validate_optimizer(model, optimizer, run["learning_rate"])
    require(declared["index"] == dual["completed_updates"] and dual == dual_state(run, declared["index"], dual["multiplier"], p),
            "Primal and dual states have different update prefixes")
    optimizer.zero_grad(set_to_none=True)
    before_frozen = experiment.frozen_identity(model)
    before_model = experiment.digest(model.state_dict())
    before_execution = experiment.validate(model)
    bundle = generate(experiment, model, declared, geometry, p, rr_profile, directory, operations, context)
    case = evaluate(experiment, bundle, declared, p, rr_profile, directory, operations, context)
    multiplier = dual["multiplier"]
    objective = combined(case["ndu"], case["bridge"], run["arm"], multiplier, p["risk_cap"])
    context["phase"] = "complete_combined_generator_derivative"
    values, gradient_receipt = derivative(experiment, model, objective, case["leaves"], directory, "RAW_COMBINED_GRADIENT", operations)
    text_error = combined_head_check(case, values, run["arm"], multiplier)
    require(experiment.digest(model.state_dict()) == before_model and experiment.validate(model) == before_execution
            and all(param.grad is None for param in model.parameters()), "Forward/derivative changed the actual model before Adam")
    named = experiment.parameters(model)
    previous = {name: param.detach().clone() for name, param in named}
    for (_, param), value in zip(named, values[:55], strict=True):
        param.grad = value.detach().clone()
    raw = experiment.digest({name: param.grad for name, param in named})
    require(raw == gradient_receipt["tensor_tree_sha256"], "Assigned gradient differs from its retained original")
    operations.record("gradient_clip", "attempt")
    norm = torch.nn.utils.clip_grad_norm_([param for _, param in named], 5.0, foreach=False, error_if_nonfinite=True)
    operations.record("gradient_clip", "returned")
    optimizer_before = experiment.digest(optimizer.state_dict())
    counts_before = experiment.optimizer_step_counts(model, optimizer)
    clipped = experiment.digest({name: param.grad for name, param in named})
    context["phase"] = "actual_Adam_update"
    operations.record("optimizer_step", "attempt")
    optimizer.step()
    operations.record("optimizer_step", "returned")
    require(all(bool(torch.isfinite(param).all()) for _, param in named), "Adam produced a nonfinite parameter")
    require(experiment.frozen_identity(model) == before_frozen, "Adam changed frozen actor/critic or buffers")
    experiment.validate_optimizer(model, optimizer, run["learning_rate"])
    counts_after = experiment.optimizer_step_counts(model, optimizer)
    require(all(counts_after[name] == counts_before[name] + 1 for name, _ in named), "A generator Adam counter missed or duplicated an update")
    next_value = next_multiplier(run["arm"], multiplier, case["bridge"]["joint"].risk, p)
    following = dual_state(run, declared["index"] + 1, next_value, p)
    moves = [{"parameter": name, "squared_displacement": float((param.detach() - previous[name]).square().sum())} for name, param in named]
    summary = {**case["summary"], "run": run, "model_before_sha256": before_model,
               "model_after_sha256": experiment.digest(model.state_dict()), "actual_optimizer_updates": 1,
               "actual_autograd_calls": 1, "raw_gradient_tensor_tree_sha256": raw, "clipped_gradient_tensor_tree_sha256": clipped,
               "raw_gradient_receipt_sha256": sha(directory / "RAW_COMBINED_GRADIENT.json"),
               "analytic_combined_text_max_error": text_error, "preclip_norm": float(norm), "clip_limit": 5.0,
               "clipping_is_biased_explicitly": True, "optimizer_before_sha256": optimizer_before,
               "optimizer_after_sha256": experiment.digest(optimizer.state_dict()),
               "optimizer_step_counts_before": counts_before, "optimizer_step_counts_after": counts_after,
               "dual_before": dual, "dual_after": following, "dual_uses_preupdate_full_Q_RB_joint_risk": True,
               "whole_squared_displacement": math.fsum(row["squared_displacement"] for row in moves), "parameter_displacements": moves,
               "feasibility_KKT_or_global_optimality_certificate": False}
    write(directory / "UPDATE.json", summary)
    optimizer.zero_grad(set_to_none=True)
    release(case, context)
    return summary, following
