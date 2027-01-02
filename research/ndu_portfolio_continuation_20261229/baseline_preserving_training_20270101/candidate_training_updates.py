"""Full-law ascent, frozen train/validation constraints and charged rollback."""
import sys
import torch
from training_models import Fence, parameters, tensor_identity, value_identity
from training_data import flat_tensors, keys
from training_passes import forward_dataset, replay_gradient
from training_law import law, value, common_value
from training_update_utils import ARMS, checkpoint, direction, restore, retain_current
from retention_gate import training_gate, validation_gate, initial_training_preservation


def update(arm, step, predictors, dataset, validation, meter, budget, trace,
           evidence, accepted_steps, retention_floor, validation_state, initial_cache):
    architecture, beta = ARMS[arm]
    label = arm + ".update." + str(step)
    if value_identity(predictors) != validation_state["current_parameter_identities"]:
        raise ValueError("validation reference must bind the current parameter values")
    fence = Fence(predictors, flat_tensors(dataset), label)
    first = forward_dataset(predictors, dataset, "train", meter, evidence,
                            label + ".first", fence=fence)
    preserved = (initial_training_preservation(arm, first["y"].tolist(), initial_cache)
                 if step == 0 else None)
    current_mse = {kind: float(loss.mean()) for kind, loss in first["losses"].items()}
    if not retention_floor:
        retention_floor.update(current_mse)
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
        initial_train_continuation_preservation=preserved,
        initial_train_floor=dict(retention_floor), current_train_mse=current_mse,
        initial_validation_floor=dict(validation_state["initial"]),
        current_validation_mse=dict(validation_state["current"]),
        optimizer=dict(kind="stateless_group_normalized_full_law_ascent",
            persistent_optimizer_tensors=0, accepted_steps_before=accepted_steps,
            accepted_steps_after=accepted_steps),
        gradient_point=point, gradient=grad, direction_groups=groups,
        slope=slope, trials=[], final_generation=fence.generation)
    if slope <= 0.:
        evidence.emit("optimizer.no_ascent_direction", result)
        return result, first, current
    original = {name: p.detach().clone() for name, p in active.items()}
    original_values = value_identity(predictors)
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
            candidate_mse = {kind: float(loss.mean()) for kind, loss in candidate["losses"].items()}
            retention = training_gate(candidate_mse, current_mse, retention_floor)
            preliminary = gain >= required and retention["passed"]
            validation_retention = dict(passed=False, attempted=False,
                reason="train_gain_or_retention_gate_rejected")
            candidate_validation_mse = None
            if preliminary:
                validation_result = forward_dataset(predictors, validation, "validation", meter,
                    evidence, trial_label + ".validation")
                candidate["fence"].check(content=True)
                candidate_validation_mse = {
                    kind: float(loss.mean()) for kind, loss in validation_result["losses"].items()}
                validation_retention = validation_gate(candidate_validation_mse,
                    validation_state["current"], validation_state["initial"])
                validation_retention.update(attempted=True,
                    measured_generation=validation_result["generation"],
                    same_parameter_values_as_training_candidate=True,
                    validation_used_for_step_selection=True, test_used_for_step_selection=False)
            accept = preliminary and validation_retention["passed"]
            row = dict(trial=j, eta=eta, observed_F_gain=gain, required_F_gain=required,
                accepted=bool(accept), observed_U_gain=candidate_value["value"] - current["value"],
                actual_trial_value=candidate_value, generation=candidate["generation"],
                per_modality_train_retention=retention,
                per_modality_validation_retention=validation_retention)
            result["trials"].append(row)
            evidence.emit("optimizer.trial_decision", dict(label=label, **row))
            if accept:
                if candidate_value["value"] <= current["value"]:
                    raise ArithmeticError("observed U disagrees with accepted F gain")
                saved = retain_current(evidence, arm, predictors, accepted_steps + 1,
                                       candidate["generation"])
                committed = True
                validation_state["current"] = dict(candidate_validation_mse)
                validation_state["current_parameter_identities"] = value_identity(predictors)
                result.update(status="ACCEPTED", accepted=True, accepted_checkpoint=saved,
                              final_generation=candidate["generation"])
                result["optimizer"]["accepted_steps_after"] = accepted_steps + 1
                latest, latest_value = candidate, candidate_value
                break
            restore(active, original)
            if value_identity(predictors) != original_values:
                raise ValueError("rejected trial must restore all parameter and buffer values")
            row["rollback_verified"] = True
            evidence.emit("optimizer.trial_rollback", dict(label=label, trial=j,
                all_parameter_and_buffer_values_restored=True,
                accepted_steps_unchanged=True, all_attempt_work_retained=True))
        if not committed:
            result.update(status="LINE_SEARCH_EXHAUSTED", rollback_verified=True,
                no_acceptable_update=True, all_attempt_work_retained=True)
        result["final_value"] = latest_value
        completion = {key: value for key, value in result.items() if key != "trials"}
        completion.update(trial_count=len(result["trials"]), trial_decisions=dict(
            event="optimizer.trial_decision", label=label,
            indices=[row["trial"] for row in result["trials"]],
            complete_rows_also_retained_in_arm_and_result=True))
        evidence.emit("optimizer.update_complete", completion, allow_late=True)
        return result, latest, latest_value
    finally:
        active_error = sys.exc_info()[0] is not None
        try:
            if not committed:
                restore(active, original)
                if value_identity(predictors) != original_values:
                    raise ValueError("uncommitted update must restore model and buffers")
            if any(tensor_identity(parameters(predictors)[name]) != pin for name, pin in inactive.items()):
                raise ValueError("inactive parameter preservation")
        except BaseException as error:
            evidence.record_retention_failure("parameter_preservation", error)
            if not active_error:
                raise
