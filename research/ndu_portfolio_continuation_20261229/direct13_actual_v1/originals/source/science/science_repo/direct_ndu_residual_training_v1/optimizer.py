"""Bounded projected ascent and tangent-minorizer updates with streamed originals."""
import math
import traceback
import numpy as np
from .contract import RADIUS, DomainViolation, BudgetStop, require
from .objective import evaluate, state


def project_heads(heads):
    centered = tuple(a - a.mean(axis=1, keepdims=True) for a in heads)
    norm = math.sqrt(math.fsum(float(np.sum(a * a)) for a in centered))
    interior_radius = RADIUS * (1.0 - 2.0 ** -40)
    scale = 1.0 if norm <= interior_radius else interior_radius / norm
    return tuple(a * scale for a in centered)


def project_weights(weights, epsilon):
    k = len(weights)
    mass = 1.0 - k * epsilon
    require(mass >= 0, "binary64 simplex residual mass")
    if mass == 0:
        return np.full(k, epsilon, dtype=np.float64)
    shifted = weights - epsilon
    ordered = np.sort(shifted)[::-1]
    excess = np.cumsum(ordered) - mass
    valid = np.nonzero(ordered - excess / np.arange(1, k + 1) > 0)[0]
    require(len(valid) > 0, "simplex projection threshold")
    last = int(valid[-1]); threshold = excess[last] / (last + 1)
    projected = epsilon + np.maximum(shifted - threshold, 0)
    projected[int(np.argmax(projected))] += 1.0 - math.fsum(projected)
    require(bool((projected >= epsilon).all()), "projected simplex floor")
    return projected


def theta_dot(left, right):
    return math.fsum(float(np.sum(a * b)) for a, b in zip(left, right))


def linear_gap_proxy(theta, weights, evaluation, epsilon, train_weights):
    gradient = tuple(g - g.mean(axis=1, keepdims=True) for g in evaluation.theta_gradient)
    gap = RADIUS * math.sqrt(max(0.0, theta_dot(gradient, gradient)))
    gap -= theta_dot(evaluation.theta_gradient, theta)
    if train_weights:
        g = evaluation.weight_gradient
        gap += epsilon * math.fsum(g) + (1.0 - len(weights) * epsilon) * float(np.max(g))
        gap -= float(np.dot(g, weights))
    return dict(raw_binary64_gap=gap, outward_roundoff_bound=None,
                exact_global_gap_proved=False, objective_mode=evaluation.mode,
                constraint_relaxation="simplex times gauge ball; surrogate leaf constraints retained in feasibility")


def optimize(prepared, initial_theta, initial_weights, work, *, mode, steps, step_size, record):
    """record(event, payload) is mandatory; the owner must durably retain array originals."""
    require(mode in ("single_head", "joint_minorizer", "fixed_mixture_minorizer"), "declared mode required")
    require(type(steps) is int and 0 <= steps <= 64, "at most 64 outer updates")
    require(type(step_size) is float and math.isfinite(step_size) and 0 < step_size <= 4.0,
            "fixed positive binary64 step size <=4")
    require(callable(record), "original-retention callback required")
    if mode == "single_head":
        require(len(prepared.problem.model_ids) == 1, "true head concavity mode requires one bundle")
    theta, weights, _ = state(prepared, initial_theta, initial_weights)
    train_weights = mode == "joint_minorizer"
    event_number = 0

    def emit(event, payload):
        try:
            return record(event, payload)
        except BaseException as primary:
            primary.ndu_retention_failure = True
            raise

    def probe(label, heads, w, anchor):
        nonlocal event_number
        work.check()
        if work.attempts >= work.limit:
            raise BudgetStop("evaluation cap before next recorded call")
        index = event_number; event_number += 1
        emit("evaluation_intent", dict(index=index, label=label, theta=heads, weights=w,
            anchor=anchor, work=work.record(), problem_signature=prepared.signature))
        try:
            result = evaluate(prepared, heads, w, work, anchor=anchor)
        except BaseException as primary:
            try:
                emit("evaluation_failure", dict(index=index, exception_type=type(primary).__name__,
                    exception_message=str(primary),
                    exception_traceback="".join(traceback.format_exception(type(primary), primary, primary.__traceback__)),
                    evaluation_partial=getattr(primary, "ndu_partial", None),
                    work=work.record()))
            except BaseException as secondary:
                primary.ndu_retention_failure = True
                primary.ndu_retention_secondary = secondary
                primary.add_note("record secondary: " + type(secondary).__name__)
            raise
        emit("evaluation_return", dict(index=index, result=result))
        return result

    current = probe("initial_true", theta, weights, None)
    accepted, status = 0, "UPDATE_LIMIT"
    proxy = None
    try:
        for outer in range(steps):
            work.check()
            anchor = None if mode == "single_head" else current.anchor
            base = current if anchor is None else probe("surrogate_touch", theta, weights, anchor)
            require(abs(base.value - current.value) <= 2e-12, "binary64 tangent equality diagnostic")
            proxy = linear_gap_proxy(theta, weights, base, prepared.epsilon, train_weights)
            emit("iteration", dict(iteration=outer, true_value=current.value,
                surrogate_value=base.value, gap_proxy=proxy, work=work.record()))
            adopted = False
            for trial in range(12):
                work.check()
                scale = step_size * (0.5 ** trial)
                proposal = project_heads(tuple(a + scale * g for a, g in zip(theta, base.theta_gradient)))
                proposal_weights = (project_weights(weights + scale * base.weight_gradient, prepared.epsilon)
                                    if train_weights else weights.copy())
                direction = theta_dot(base.theta_gradient, tuple(a - b for a, b in zip(proposal, theta)))
                direction += float(np.dot(base.weight_gradient, proposal_weights - weights))
                if direction <= 0.0:
                    emit("no_ascent_direction", dict(iteration=outer, trial=trial,
                        direction=direction, work=work.record()))
                    break
                try:
                    lower = probe("candidate_surrogate" if anchor is not None else "candidate_true",
                                  proposal, proposal_weights, anchor)
                except DomainViolation as rejected:
                    if getattr(rejected, "ndu_retention_failure", False):
                        raise
                    emit("proposal_rejected", dict(iteration=outer, trial=trial,
                        reason="SURROGATE_DOMAIN", work=work.record()))
                    continue
                if lower.value < base.value + 1e-4 * direction:
                    emit("proposal_rejected", dict(iteration=outer, trial=trial,
                        reason="ARMIJO_DIAGNOSTIC", work=work.record()))
                    continue
                truth = lower if anchor is None else probe("candidate_true", proposal, proposal_weights, None)
                require(truth.value + 2e-12 >= lower.value, "binary64 minorization diagnostic")
                if truth.value < current.value:
                    emit("proposal_rejected", dict(iteration=outer, trial=trial,
                        reason="OBSERVED_TRUE_VALUE_DECREASE", old=current.value,
                        new=truth.value, work=work.record()))
                    continue
                emit("proposal_accepted", dict(iteration=outer, trial=trial,
                    old_value=current.value, new_value=truth.value, lower_value=lower.value,
                    theta=proposal, weights=proposal_weights, work=work.record()))
                theta, weights, current = proposal, proposal_weights, truth
                accepted += 1; adopted = True
                break
            if not adopted:
                status = "NO_ACCEPTED_PROJECTED_STEP"
                break
    except BudgetStop as stopped:
        if getattr(stopped, "ndu_retention_failure", False):
            raise
        status = "EVALUATION_LIMIT"
    result = dict(status=status, mode=mode, theta=theta, weights=weights,
        value=current.value, evaluation=current, accepted_updates=accepted,
        last_preupdate_gap_proxy=proxy, work=work.record(),
        fixed_modelled_true_values_nondecreasing_observed=True,
        exact_monotonicity_from_floating_point_proved=False,
        exact_global_gap=None, true_law_calibration=None,
        incremental_training_cost=None, net_utility_improvement=None,
        full_stem_updates=0, execution_permission="DENY_ALL")
    emit("optimization_return", result)
    work.check()
    return result
