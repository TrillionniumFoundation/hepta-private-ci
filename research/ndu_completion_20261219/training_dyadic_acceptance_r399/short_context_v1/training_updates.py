"""One full-law update and its fixed, charged six-proposal search."""
import sys
import torch
from training_models import Fence, parameters, tensor_identity
from training_data import flat_tensors, keys
from training_passes import forward_dataset, replay_gradient
from training_law import law, value, common_value
from training_update_utils import ARMS, checkpoint, direction, restore, retain_current
from training_dyadic_gate import compare_and_retain


def update(arm, step, predictors, dataset, meter, budget, trace, evidence, accepted_steps):
    architecture, beta = ARMS[arm]
    label = arm + ".update." + str(step)
    fence = Fence(predictors, flat_tensors(dataset), label)
    first = forward_dataset(predictors, dataset, "train", meter, evidence,
                            label + ".first", fence=fence)
    frozen, current = law(first["y"], beta, keys("train", dataset),
                         fence.generation, trace, evidence, label)
    initial_common = None
    if step == 0:
        _, initial_common = common_value(first["y"], beta, frozen.value, current,
                                        trace, evidence, label + ".initial_train")
    gradient_u = replay_gradient(predictors, dataset, "train", frozen, fence,
                                 meter, budget, evidence, label + ".replay")
    active = parameters(predictors, active_only=True)
    d, slope, groups = direction(active, gradient_u, current["denominator"])
    evidence.emit("optimizer.direction", dict(label=label, generation=fence.generation,
        slope=slope, groups=groups, denominator=current["denominator"]))
    point_name, gradient_name = "GRADIENT_POINT." + arm + ".pt", "GRADIENT." + arm + ".pt"
    point = evidence.tensors(point_name, dict(models=checkpoint(predictors), generation=fence.generation),
                            replace=point_name in evidence.private_files)
    grad = evidence.tensors(gradient_name, dict(gradient_u=gradient_u,
        denominator=torch.tensor(current["denominator"], dtype=torch.float64),
        continuation=frozen.continuation, weights=frozen.weights, generation=fence.generation),
        replace=gradient_name in evidence.private_files)
    result = dict(step=step, status="NO_ASCENT_DIRECTION", accepted=False,
        old_value=current, initial_common=initial_common, generation=fence.generation,
        gradient_point=point, gradient=grad, direction_groups=groups,
        slope=slope, trials=[], final_generation=fence.generation)
    if slope <= 0.:
        evidence.emit("optimizer.no_ascent_direction", result)
        return result, first, current
    original = {name: p.detach().clone() for name, p in active.items()}
    inactive = {name: tensor_identity(p) for name, p in parameters(predictors).items()
                if not p.requires_grad}
    committed = False
    latest, latest_value = first, current
    try:
        for j in range(6):
            evidence.guard()
            eta = 2. ** (-6 - j)
            proposals = {name: original[name] + eta * d[name] for name in active}
            if any(not bool(torch.isfinite(p).all()) for p in proposals.values()):
                raise ArithmeticError("nonfinite parameter proposal before neural work")
            with torch.no_grad():
                for name, parameter in active.items():
                    parameter.copy_(proposals[name])
            del proposals
            trial_label = label + ".trial." + str(j)
            candidate = forward_dataset(predictors, dataset, "train", meter, evidence, trial_label)
            candidate_u, candidate_value = value(candidate["y"], beta, trace, evidence, trial_label)
            gain = candidate_value["rhs"] - current["rhs"]
            required = 1e-4 * eta * slope + 8e-12
            legacy_accept = gain >= required
            dyadic, dyadic_witness = compare_and_retain(
                tuple(first["y"].detach().tolist()), tuple(candidate["y"].detach().tolist()),
                beta, evidence, trial_label, fence.generation, candidate["generation"])
            accept = legacy_accept and dyadic.accepted
            row = dict(trial=j, eta=eta, observed_F_gain=gain, required_F_gain=required,
                accepted=bool(accept), observed_U_gain=candidate_value["value"] - current["value"],
                actual_trial_value=candidate_value, generation=candidate["generation"],
                exact_observed_improvement=dyadic.accepted, dyadic_witness=dyadic_witness)
            result["trials"].append(row)
            evidence.emit("optimizer.trial_decision", dict(label=label, **row))
            if legacy_accept and candidate_value["value"] <= current["value"]:
                raise ArithmeticError("observed U disagrees with accepted F gain")
            if accept:
                saved = retain_current(evidence, arm, predictors, accepted_steps + 1,
                                       candidate["generation"])
                committed = True
                result.update(status="ACCEPTED", accepted=True, accepted_checkpoint=saved,
                              final_generation=candidate["generation"])
                latest, latest_value = candidate, candidate_value
                break
            restore(active, original)
            if any(tensor_identity(parameters(predictors)[name]) != pin for name, pin in inactive.items()):
                raise ValueError("inactive parameters changed")
        if not committed:
            result["status"] = "LINE_SEARCH_EXHAUSTED"
        result["final_value"] = latest_value
        evidence.emit("optimizer.update_complete", result, allow_late=True)
        return result, latest, latest_value
    finally:
        active_error = sys.exc_info()[0] is not None
        try:
            if not committed:
                restore(active, original)
            if any(tensor_identity(parameters(predictors)[name]) != pin for name, pin in inactive.items()):
                raise ValueError("inactive parameter preservation")
        except BaseException as error:
            evidence.record_retention_failure("parameter_preservation", error)
            if not active_error:
                raise
