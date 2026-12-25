"""Offline all-coordinate initial-law diagnostic, never a selected training step."""

import json
from pathlib import Path
import time

import numpy as np
import torch

from gradient_moments import iid_mean_moments, optimal_stratified_allocation, stratified_mean_moments
from model import JointLowCost
from selected_train import load_inputs
from torch_objective import conditional_utility, log_mass, terminal_law


def flattened(gradients, parameters):
    return torch.cat([(gradient if gradient is not None else torch.zeros_like(parameter)).reshape(-1)
                      for gradient, parameter in zip(gradients, parameters)]).detach().numpy()


def per_outcome_gradients(model, inputs, target, label):
    parameters = tuple(model.parameters())
    mass, reward, _ = terminal_law(model, inputs, target, label)
    utility = conditional_utility(mass, reward, 5)
    exact = flattened(torch.autograd.grad(utility.sum(), parameters, retain_graph=True), parameters)
    exponent = -5 * (reward.detach() - utility.detach()[:, None])
    surrogate = exponent.exp() * reward - exponent.expm1() / 5 * log_mass(mass)
    vectors = np.empty((320, len(exact)), dtype=np.float64)
    for leaf in range(320):
        gradients = torch.autograd.grad(surrogate[0, leaf], parameters, retain_graph=leaf < 319,
                                        allow_unused=True)
        vectors[leaf] = flattened(gradients, parameters)
    return mass.detach().numpy()[0], vectors, exact


def run(root, output):
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    data, generator_arrays, actor_arrays = load_inputs(root)
    model = JointLowCost(generator_arrays, actor_arrays)
    model.set_arm("joint")
    output.mkdir(exist_ok=False)
    families = [np.arange(start, end) for start, end in ((0, 10), (10, 110), (110, 210), (210, 220), (220, 320))]
    offsets, cursor = {}, 0
    for name, parameter in model.named_parameters():
        offsets[name] = [cursor, cursor + parameter.numel()]
        cursor += parameter.numel()
    beta_index = offsets["beta"][0]
    result = dict(schema="hepta.ndu.full-parameter-moments.v1", completed=False, inputs=32,
                  parameters=cursor, parameter_arrays=len(offsets), offsets=offsets,
                  includes_critic_parameters=False, initialization="retained 1103_joint",
                  objective="conditional CE5 oracle, zero baseline", offline_full_enumeration=True,
                  training_performed=False, empirical_optimizer_convergence_claim=False, rows=[])
    records = {name: [] for name in ("mean", "iid5_variance", "family5_variance", "optimal10_variance")}
    started = time.perf_counter_ns()
    for position in range(32):
        probability, vectors, exact = per_outcome_gradients(
            model, data["x"][position:position + 1], data["target"][position:position + 1],
            data["label"][position:position + 1])
        iid5 = iid_mean_moments(probability, vectors, 5)
        family5 = stratified_mean_moments(probability, vectors, families, [1] * 5)
        allocation = optimal_stratified_allocation(probability, vectors, families, 10)
        optimal10 = stratified_mean_moments(probability, vectors, families, allocation)
        gradient_error = float(np.max(np.abs(iid5.mean - exact)))
        if gradient_error > 1e-10:
            raise AssertionError("All-parameter likelihood-ratio expectation differs from exact CE")
        direction = exact / np.linalg.norm(exact) if np.linalg.norm(exact) else np.zeros_like(exact)
        projected = (vectors @ direction)[:, None]
        iid_direction = iid_mean_moments(probability, projected, 5)
        family_direction = stratified_mean_moments(probability, projected, families, [1] * 5)
        row = dict(position=position, input_id=int(data["id"][position]), probability_mass=float(probability.sum()),
                   exact_gradient_max_error=gradient_error, gradient_norm=float(np.linalg.norm(exact)),
                   iid5_trace=iid5.covariance_trace, family5_trace=family5.covariance_trace,
                   iid10_trace=iid5.covariance_trace / 2, optimal10_trace=optimal10.covariance_trace,
                   optimal10_allocation=allocation.tolist(), iid5_direction_variance=iid_direction.covariance_trace,
                   family5_direction_variance=family_direction.covariance_trace,
                   iid5_beta0_variance=float(iid5.coordinate_variance[beta_index]),
                   family5_beta0_variance=float(family5.coordinate_variance[beta_index]))
        result["rows"].append(row)
        for name, value in (("mean", iid5.mean), ("iid5_variance", iid5.coordinate_variance),
                            ("family5_variance", family5.coordinate_variance),
                            ("optimal10_variance", optimal10.coordinate_variance)):
            records[name].append(value)
        print(json.dumps(row), flush=True)
        (output / "RESULT.json").write_text(json.dumps(result, indent=2) + "\n")
    scale = result["inputs"] ** 2
    result["batch_mean"] = {name: sum(row[name] for row in result["rows"]) / scale
                            for name in ("iid5_trace", "family5_trace", "iid10_trace", "optimal10_trace",
                                         "iid5_beta0_variance", "family5_beta0_variance")}
    result["batch_mean"]["family5_to_iid5_trace"] = result["batch_mean"]["family5_trace"] / result["batch_mean"]["iid5_trace"]
    result["batch_mean"]["family5_to_iid5_beta0"] = result["batch_mean"]["family5_beta0_variance"] / result["batch_mean"]["iid5_beta0_variance"]
    result["batch_mean"]["optimal10_to_iid10_trace"] = result["batch_mean"]["optimal10_trace"] / result["batch_mean"]["iid10_trace"]
    result.update(completed=True, elapsed_ns=time.perf_counter_ns() - started,
                  mean_gradient_max_error=max(row["exact_gradient_max_error"] for row in result["rows"]),
                  family5_lower_trace_inputs=sum(row["family5_trace"] < row["iid5_trace"] for row in result["rows"]))
    np.savez_compressed(output / "coordinate_moments.npz", **{name: np.stack(value) for name, value in records.items()})
    (output / "RESULT.json").write_text(json.dumps(result, indent=2) + "\n")
    return result


if __name__ == "__main__":
    run(Path(__file__).parent, Path("../covariance"))
