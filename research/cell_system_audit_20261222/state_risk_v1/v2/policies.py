"""All policies share one causal observation stream and legal input contract.

The evaluator is separate: no event truth, family name, ideal memory or step
number is passed to a decision rule. Observer work is reused in this experiment
and reported explicitly; this is not a claim of equal deployed compute budgets.
"""
import time
import numpy as np

from belief_kernel import (Q, action_views, moment_step, moment_step_q24,
                           quantize_probability, risk_scores, risk_scores_q24)
from original.gate import scores_q24, scores_float_ordered
from original.observations import A, MU
from v2.joint_observer import new_state, observer_step

BASE_ARMS = ["affine_q24", "affine_margin_q24", "fixed_centroid", "always_hold",
             "iid_map", "joint_map", "joint_risk", "factorized_risk",
             "factorized_risk_q24", "erased_history_risk", "own_state_blind_risk"]


def margin_name(margin):
    return "joint_hold_margin_" + format(float(margin), ".3f")


def rollout(observation_q24, payload_code, affine_head, observer_model, margins):
    """Causal rollout: only legal current observation/payload reach each update."""
    wall, cpu = time.perf_counter(), time.process_time()
    obs, payload = np.asarray(observation_q24), np.asarray(payload_code)
    if obs.ndim != 3 or obs.shape[2] != 4 or payload.shape != obs.shape[:2]:
        raise ValueError("batched observation/payload sequence")
    batch, horizon = payload.shape
    if batch > 64 or horizon > 512:
        raise ValueError("declared comparison budget")
    arms = BASE_ARMS + [margin_name(m) for m in margins]
    count = len(arms)
    index = {name: j for j, name in enumerate(arms)}
    actions = np.zeros((batch, horizon, count), dtype=np.uint8)
    values, flags = np.zeros((batch, count, 2), dtype=np.int64), np.zeros((batch, count, 2), dtype=bool)
    projected_calls = np.zeros((batch, count), dtype=np.int64)
    joint = new_state(batch, len(observer_model["nuisance_grid"]))
    factorized = np.zeros((batch, 2, 3))
    factorized_q24 = np.zeros((batch, 2, 3), dtype=np.int64)
    zeros, false = np.zeros((batch, 2), dtype=np.int64), np.zeros((batch, 2), dtype=bool)
    centroid_weight = MU @ A.T
    centroid_bias = -.5 * np.sum(centroid_weight ** 2, axis=1)
    observer_cpu = 0.
    for t in range(horizon):
        current_obs, current_payload = obs[:, t], payload[:, t]
        sq = scores_q24(current_obs, affine_head["weight_q24"], affine_head["bias_q24"])
        chosen = actions[:, t]
        chosen[:, index["affine_q24"]] = sq.argmax(axis=1)
        ordered = np.sort(sq, axis=1)
        chosen[:, index["affine_margin_q24"]] = np.where(
            ordered[:, -1] - ordered[:, -2] <= Q // 8, 0, sq.argmax(axis=1))
        chosen[:, index["fixed_centroid"]] = scores_float_ordered(current_obs, centroid_weight, centroid_bias).argmax(axis=1)
        before = time.process_time()
        joint, output = observer_step(joint, current_obs, current_payload, observer_model)
        observer_cpu += time.process_time() - before
        probability, target = output["probability"], output["moment"]
        chosen[:, index["iid_map"]] = output["iid_probability"].argmax(axis=1)
        chosen[:, index["joint_map"]] = probability.argmax(axis=1)
        posterior_ordered = np.sort(probability, axis=1)
        gap = posterior_ordered[:, -1] - posterior_ordered[:, -2]
        for margin in margins:
            chosen[:, index[margin_name(margin)]] = np.where(gap <= margin, 0, probability.argmax(axis=1))
        factorized = moment_step(factorized, probability, current_payload)
        factorized_q24 = moment_step_q24(factorized_q24, quantize_probability(probability), current_payload)
        erased = moment_step(np.zeros_like(factorized), probability, current_payload)
        for name, moment in (("joint_risk", target), ("factorized_risk", factorized),
                             ("erased_history_risk", erased)):
            j = index[name]
            chosen[:, j] = risk_scores(moment, values[:, j], flags[:, j], current_payload).argmin(axis=1)
        j = index["factorized_risk_q24"]
        chosen[:, j] = risk_scores_q24(factorized_q24, values[:, j], flags[:, j], current_payload).argmin(axis=1)
        chosen[:, index["own_state_blind_risk"]] = risk_scores(target, zeros, false, current_payload).argmin(axis=1)
        candidates, valid, calls = action_views(values.reshape(-1, 2), flags.reshape(-1, 2),
                                               np.repeat(current_payload, count))
        rows, decisions = np.arange(batch * count), chosen.reshape(-1)
        values = candidates[rows, decisions].reshape(batch, count, 2)
        flags = valid[rows, decisions].reshape(batch, count, 2)
        projected_calls += calls[rows, decisions].reshape(batch, count)
    return {"arms": arms, "actions": actions, "projected_mem_calls": projected_calls,
            "profile": {"wall_seconds": time.perf_counter() - wall,
                        "cpu_seconds": time.process_time() - cpu,
                        "shared_observer_cpu_seconds": observer_cpu,
                        "joint_observer_state_bytes_per_episode": 7 * 8 * joint.log_weight.shape[1],
                        "joint_map_minimal_state_bytes_per_episode": 8 * joint.log_weight.shape[1],
                        "factorized_extra_state_bytes_per_episode": 48,
                        "actual_native_calls": 0, "shared_observer_calls": horizon,
                        "conditional_moment_updates": batch * horizon * joint.log_weight.shape[1]}}
