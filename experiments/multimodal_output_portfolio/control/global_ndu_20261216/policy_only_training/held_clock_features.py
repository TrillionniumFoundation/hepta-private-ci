"""Adapt the frozen held-clock actor to external four-feature scoring.

This is the original count/gap environment, not the new first-hit environment.
The four sigmoid outputs are feature coordinates here, not quality scores or
natural text/audio/image/video emissions. The old internal quality is discarded.
"""

import torch

from ..budgeted_action_reference import budgeted_four_neuron as actor
from .policy_only_step import PolicyBatch, _f64


ENVIRONMENT_ID = "hepta.held_clock.count_gap.39a098.v1"


def collect_held_clock_features(
        theta, prompts, profile, identity, *, action_uniform=None,
        normal=None, exponential=None, static_stop=False):
    """Collect actual original-law rollouts or the distinct static-STOP baseline.

    Bases are explicit caller-supplied fresh draws with the admitted law; this
    function introduces no RNG or replay. It must not see targets. Logical
    fees are recomputed from actual calls, not from the actor's internal reward.
    Real runtime costs and source/sampling provenance are separate records.
    """
    _f64(theta, "theta", (147,))
    _f64(prompts, "prompts", fixed=True)
    if prompts.ndim != 2 or prompts.shape[1] != 2 or prompts.shape[0] < 1:
        raise ValueError("prompts must have nonempty [P,2] shape")
    if not isinstance(profile, actor.BudgetProfile) or type(static_stop) is not bool:
        raise TypeError("frozen BudgetProfile and boolean static_stop are required")
    if not isinstance(identity, dict) or identity.get("environment_id") != ENVIRONMENT_ID:
        raise ValueError("the explicit held-clock environment identity is required")
    if static_stop:
        if any(x is not None for x in (action_uniform, normal, exponential)):
            raise ValueError("static STOP does not consume supplied stochastic bases")
        replicas = 1
    else:
        for name, value in zip(("action uniform", "normal", "exponential"),
                               (action_uniform, normal, exponential)):
            _f64(value, name, fixed=True)
        if (action_uniform.ndim != 3 or action_uniform.shape[0] != prompts.shape[0]
                or action_uniform.shape[1] < 1 or action_uniform.shape[2] != profile.horizon
                or normal.shape != action_uniform.shape
                or exponential.shape != action_uniform.shape):
            raise ValueError("bases must share [P,M,H] shape for this profile")
        replicas = action_uniform.shape[1]
    outputs, logs, discounts, costs, calls, histories = [], [], [], [], [], []
    actual_calls = []
    for p, prompt in enumerate(prompts):
        result = actor.static_stop(theta, prompt, profile) if static_stop else actor.rollout(
            theta, prompt, action_uniform[p], normal[p], exponential[p], profile)
        rows, row_logs, row_discounts, row_costs, row_calls, records = [], [], [], [], [], []
        fee = result["fee_schedule"]
        for path in result["trajectories"]:
            trace = path["trace"]
            log = theta.new_zeros(())
            for event in trace:
                log = log + event["selected_policy_log_density"]
            cost = fee["init"] + path["terminal_discount"] * fee["decoder"]
            cost += sum(event["discount"] * (event["policy_fee"] + event["refine_fee"])
                        for event in trace)
            rows.append(path["heads"].detach())
            row_logs.append(log)
            row_discounts.append(path["terminal_discount"])
            row_costs.append(cost)
            row_calls.append(len(trace))
            records.append(actor.detached_trace({
                "events": trace,
                "state": {"gap": path["terminal_gap"], "count": path["terminal_last_count"],
                          "encoded": result["encoded"], "barriers": result["barriers"]},
                "budget": profile.budget, "control_time": path["physical_time"],
                "ledger": path["ledger_final"], "terminal_reason": path["terminal_reason"],
                "terminal_step": path["terminal_step"], "cost": cost,
                "logical_work_is_not_measured_latency": True}))
        if len(rows) != replicas:
            raise RuntimeError("the frozen actor returned the wrong replica count")
        outputs.append(torch.stack(rows))
        logs.append(torch.stack(row_logs))
        discounts.append(row_discounts)
        costs.append(row_costs)
        calls.append(row_calls)
        histories.append(records)
        actual_calls.append(result["actual_reference_calls"])
    provenance = dict(identity)
    provenance["original_actor_mode"] = "static_stop" if static_stop else "sample_from_supplied_bases"
    provenance["actual_reference_calls_by_prompt"] = actual_calls
    provenance["feature_readout"] = "four_frozen_sigmoid_coordinates_not_external_quality"
    return PolicyBatch(
        torch.stack(outputs), torch.stack(logs),
        torch.tensor(discounts, dtype=torch.float64), torch.tensor(costs, dtype=torch.float64),
        torch.tensor(calls, dtype=torch.int64), theta.detach().clone(), histories, provenance)


def squared_feature_alignment(outputs, targets):
    """External fixed-target quality, with no access to policy state or logits."""
    _f64(outputs, "four-feature outputs", fixed=True)
    if outputs.ndim != 3 or outputs.shape[-1] != 4:
        raise ValueError("outputs must have shape [P,M,4]")
    _f64(targets, "external targets", (outputs.shape[0], 4), fixed=True)
    if bool(((outputs < 0) | (outputs > 1)).any()) or bool(((targets < 0) | (targets > 1)).any()):
        raise ValueError("output and target coordinates must lie in [0,1]")
    return 1.0 - ((outputs - targets[:, None, :]) ** 2).mean(dim=-1)
