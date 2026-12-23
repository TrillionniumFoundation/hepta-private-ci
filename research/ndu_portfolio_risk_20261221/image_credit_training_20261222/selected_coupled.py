"""Selected-only coupled lanes and zero-extra-score-baseline OCE adapter."""
import time
import torch
from coupled_uniforms import uniform_table
from path_math import Work, score
from selected_paths import draft, rollout
from selected_risk import leaf_indices, oce_from_paths


def coupled_batch(model, inputs, target, label, samples, generator, scheme):
    sampled_at = time.perf_counter_ns()
    table = uniform_table(len(inputs), samples, generator, scheme)
    sampling_ns = time.perf_counter_ns() - sampled_at
    work = Work(model)
    shared = draft(model, inputs, work)
    choice_times = []
    rewards, log_probabilities, leaves, routes, costs = [], [], [], [], []
    for lane in range(samples):
        path = rollout(model, shared, work, uniforms=table["uniforms"][:, lane, :], choice_times=choice_times)
        rewards.append(score(path, target, label)["value"])
        log_probabilities.append(path["pi_logp"])
        leaves.append(leaf_indices(path))
        routes.append(path["route"])
        costs.append(path["inference_macs"])
    return dict(reward=torch.stack(rewards, -1), log_probability=torch.stack(log_probabilities, -1),
                leaf=torch.stack(leaves, -1), route=torch.stack(routes, -1),
                inference_macs=torch.stack(costs, -1), forward_macs=work.macs,
                calls=work.calls, full_tree_calls=0, sampling_ns=sampling_ns,
                sampling_cells=table["cells"], sampling_scheme=scheme,
                choice_times=choice_times, choice_ns=sum(row["elapsed_ns"] for row in choice_times))


def zero_baseline_oce(reward, log_probability, critic, risk_aversion=5.0):
    if reward.ndim != 2 or reward.shape != log_probability.shape or critic.shape != reward.shape[:1]:
        raise ValueError("Expected reward/logp [N,K] and critic [N]")
    samples = reward.shape[1]
    return oce_from_paths(reward.reshape(-1, 1), log_probability.reshape(-1, 1),
                          critic.repeat_interleave(samples), risk_aversion)

