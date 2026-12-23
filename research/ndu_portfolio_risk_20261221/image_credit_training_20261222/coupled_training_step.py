"""One selected-only update and separately observed endpoint diagnostics."""
import copy
import math
import time

import numpy as np
import torch

from selected_coupled import coupled_batch, zero_baseline_oce
from selected_risk import complete_zero_gradients, oce_from_paths, selected_batch
from selected_state import named_parameters
from train_pilot import evaluate


ARMS = ("iid_loo", "iid_zero", "lhs_zero")


def update(model, critic, optimizer, sampling, data, indices, arm, step, trace):
    if arm not in ARMS:
        raise ValueError("Unknown frozen sampling/baseline arm")
    inputs, targets, labels = (data[key][indices] for key in ("x", "target", "label"))
    parameters = named_parameters(model, critic)
    if len(parameters) != 22:
        raise ValueError("Expected 18 model and 4 critic tensors")
    trace.update(stage="before_forward", rng_before=sampling.get_state().clone(), indices=indices.copy())
    optimizer.zero_grad(set_to_none=True)
    guarded = copy.copy(model)
    def forbidden(*args, **kwargs):
        raise AssertionError("Selected update entered a complete tree")
    guarded.tree = guarded.action_probabilities = forbidden
    started = time.perf_counter_ns()
    if arm == "iid_loo":
        choices = []
        batch = selected_batch(guarded, inputs, targets, labels, 4, sampling, choice_times=choices)
        batch.update(sampling_ns=0, choice_ns=sum(row["elapsed_ns"] for row in choices), choice_times=choices)
        losses = oce_from_paths(batch["reward"], batch["log_probability"], critic(inputs))
    else:
        batch = coupled_batch(guarded, inputs, targets, labels, 4, sampling,
                              "iid_grid" if arm == "iid_zero" else "lhs_grid")
        losses = zero_baseline_oce(batch["reward"], batch["log_probability"], critic(inputs))
    trace.update(stage="before_backward", batch=batch)
    forward_finished = time.perf_counter_ns()
    sum(losses).backward()
    backward_finished = time.perf_counter_ns()
    unused = [name for name, parameter in parameters.items() if parameter.grad is None]
    complete_zero_gradients(parameters.values())
    gradient_max = {name: float(parameter.grad.detach().abs().max()) for name, parameter in parameters.items()}
    validated = time.perf_counter_ns()
    trace["stage"] = "optimizer_entered"
    optimizer.step()
    optimizer_finished = time.perf_counter_ns()
    clocks = {name: float(optimizer.state[parameter]["step"]) for name, parameter in parameters.items()}
    if any(not bool(torch.isfinite(parameter).all()) for parameter in parameters.values()) or any(v != step for v in clocks.values()):
        raise FloatingPointError("Parameter state or common Adam clock invalid after update")
    for parameter in parameters.values():
        if any(not bool(torch.isfinite(optimizer.state[parameter][key]).all()) for key in ("exp_avg", "exp_avg_sq")):
            raise FloatingPointError("Nonfinite Adam moment after update")
    checked = time.perf_counter_ns()
    trace.update(stage="update_completed", rng_after=sampling.get_state().clone())
    row = dict(model_loss=float(losses[0].detach()), critic_loss=float(losses[1].detach()),
               mean_sampled_reward=float(batch["reward"].detach().mean()),
               generator_actor_forward_macs=batch["forward_macs"], critic_forward_macs=len(inputs)*4128,
               inference_macs_sum=int(batch["inference_macs"].sum()),
               route_counts=torch.bincount(batch["route"].flatten(), minlength=5).tolist(),
               unused_gradient_names=unused, gradient_max_absolute=gradient_max, adam_clocks=clocks,
               forward_ns=forward_finished-started, sampling_table_ns=batch["sampling_ns"],
               categorical_choice_ns=batch["choice_ns"], backward_ns=backward_finished-forward_finished,
               gradient_validation_ns=validated-backward_finished, optimizer_ns=optimizer_finished-validated,
               state_validation_ns=checked-optimizer_finished, full_tree_calls=batch["full_tree_calls"],
               backward_macs=None)
    row["forward_excluding_table_and_choice_ns"] = row["forward_ns"]-row["sampling_table_ns"]-row["categorical_choice_ns"]
    if row["forward_excluding_table_and_choice_ns"] < 0:
        raise AssertionError("Nested forward timing inventory differs")
    return row, batch


def observed_evaluate(model, data, critic):
    """Count executed generator/actor/critic forward work without changing the endpoint objective."""
    observed = copy.copy(model)
    calls = []
    original_linear, original_actions, original_tree = observed.linear, observed.action_probabilities, observed.tree
    def linear(name, value):
        result = original_linear(name, value)
        calls.append(dict(kind="generator", layer=name, rows=math.prod(value.shape[:-1]),
                          macs=math.prod(value.shape[:-1])*value.shape[-1]*result.shape[-1]))
        return result
    def actions(tree, greedy=False):
        result = original_actions(tree, greedy=greedy)
        for key in ("x0", "xt", "xi"):
            rows = math.prod(tree[key].shape[:-1])
            calls.append(dict(kind="actor", layer=key, rows=rows, macs=rows*288))
        return result
    def tree(inputs):
        result = original_tree(inputs)
        calls.append(dict(kind="tree", rows=len(inputs), macs=0))
        return result
    def critic_call(inputs):
        result = critic(inputs)
        calls.append(dict(kind="critic", rows=len(inputs), macs=len(inputs)*4128))
        return result
    observed.linear, observed.action_probabilities, observed.tree = linear, actions, tree
    started, cpu = time.perf_counter_ns(), time.process_time_ns()
    metrics = evaluate(observed, data, critic_call)
    wall, cpu = time.perf_counter_ns()-started, time.process_time_ns()-cpu
    macs = sum(row["macs"] for row in calls if row["kind"] in ("generator", "actor"))
    rows = sum(row["rows"] for row in calls if row["kind"] == "tree")
    if rows != 2*len(data["x"]) or macs != rows*646432:
        raise AssertionError("Observed full-tree diagnostic scope changed")
    return dict(metrics=metrics, wall_ns=wall, cpu_ns=cpu, calls=calls,
                generator_actor_macs=macs, critic_macs=sum(x["macs"] for x in calls if x["kind"] == "critic"),
                backward_macs=0, scope="Original full-tree endpoint diagnostic; not a selected training update")


def failure_snapshot(path, model, critic, optimizer, sampling, trace, error):
    arrays = {"rng_after_failure": sampling.get_state().numpy(), "global_torch_rng": torch.get_rng_state().numpy()}
    for name, parameter in named_parameters(model, critic).items():
        arrays["parameter::"+name] = parameter.detach().numpy().copy()
        if parameter.grad is not None:
            arrays["gradient::"+name] = parameter.grad.detach().numpy().copy()
        for key, value in optimizer.state.get(parameter, {}).items():
            if isinstance(value, torch.Tensor):
                arrays["optimizer."+key+"::"+name] = value.detach().numpy().copy()
    for prefix, values in (("trace", trace), ("batch", trace.get("batch", {})), ("error", getattr(error, "evidence", {}))):
        for key, value in values.items():
            if isinstance(value, torch.Tensor):
                arrays[prefix+"::"+key] = value.detach().numpy().copy()
            elif isinstance(value, np.ndarray):
                arrays[prefix+"::"+key] = value.copy()
    with path.open("xb") as stream:
        np.savez_compressed(stream, **arrays)
