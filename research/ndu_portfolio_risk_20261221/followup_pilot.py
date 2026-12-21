import json
import time

import numpy as np
import torch

from model import JointLowCost
from torch_objective import ConditionalCritic, conditional_utility, selected_oce_losses, terminal_law
from train_pilot import evaluate, parameter_digest
from verify_pilot import tensors


def finite_parameters(groups):
    return [parameter for group in groups for parameter in group["params"]]


def checked_step(loss, optimizer, active):
    if not bool(torch.isfinite(loss)):
        raise FloatingPointError("Nonfinite objective")
    loss.backward()
    if any(parameter.grad is None or not bool(torch.isfinite(parameter.grad).all()) for parameter in active):
        raise FloatingPointError("Missing or nonfinite gradient")
    optimizer.step()
    if any(not bool(torch.isfinite(parameter).all()) for parameter in active):
        raise FloatingPointError("Nonfinite parameter after update")


def calibrate(model, critic, data, seed, journal):
    started = time.monotonic()
    frozen_digest = parameter_digest(model)
    with torch.no_grad():
        targets = []
        for start in range(0, len(data["x"]), 32):
            mass, reward, _ = terminal_law(
                model, data["x"][start:start + 32], data["target"][start:start + 32], data["label"][start:start + 32])
            targets.append(conditional_utility(mass, reward, 5))
        targets = torch.cat(targets)
    batches = np.random.default_rng(seed + 20000).integers(0, len(targets), size=(200, 32))
    optimizer = torch.optim.Adam(critic.parameters(), lr=1e-3, foreach=False, fused=False)
    losses = []
    for step, indices in enumerate(batches, 1):
        positions = torch.from_numpy(indices)
        optimizer.zero_grad(set_to_none=True)
        loss = (critic(data["x"][positions]) - targets[positions]).square().mean()
        checked_step(loss, optimizer, list(critic.parameters()))
        losses.append(float(loss.detach()))
        journal.write(json.dumps(dict(seed=seed, phase="critic_only", step=step, mse=losses[-1])) + "\n")
        journal.flush()
    if parameter_digest(model) != frozen_digest or any(parameter.grad is not None for parameter in model.parameters()):
        raise ValueError("Calibration changed or differentiated the generator")
    with torch.no_grad():
        final_mse = float((critic(data["x"]) - targets).square().mean())
    return dict(updates=200, regression_input_evaluations=6400, full_law_target_input_evaluations=len(targets),
        initial_batch_mse=losses[0], final_full_subset_mse=final_mse,
        model_digest_unchanged=True, pretraining_optimizer_discarded=True, seconds=time.monotonic() - started)


def save_state(output, prefix, model, critic, optimizer, sampling):
    generator, actor = model.exported()
    np.savez_compressed(output / f"{prefix}_generator.npz", **generator)
    np.savez_compressed(output / f"{prefix}_actor.npz", **actor)
    if critic is not None:
        np.savez_compressed(output / f"{prefix}_critic.npz", **{
            name: parameter.detach().numpy() for name, parameter in critic.named_parameters()})
    state = optimizer.state_dict()
    saved = {"sampling_rng_state": sampling.get_state().numpy()}
    steps = []
    for identifier, values in state["state"].items():
        steps.append(float(values["step"]))
        for name, value in values.items():
            if not isinstance(value, torch.Tensor) or not bool(torch.isfinite(value).all()):
                raise ValueError("Unsupported optimizer state")
            saved[f"parameter_{identifier}_{name}"] = value.detach().cpu().numpy()
    if len(steps) != sum(len(group["params"]) for group in state["param_groups"]) or set(steps) != {60.0}:
        raise ValueError("Joint Adam clocks do not cover all sixty updates")
    np.savez_compressed(output / f"{prefix}_adam.npz", **saved)
    names = {id(parameter): name for name, parameter in model.named_parameters()}
    if critic is not None:
        names.update({id(parameter): "critic." + name for name, parameter in critic.named_parameters()})
    order = [names[id(parameter)] for group in optimizer.param_groups for parameter in group["params"]]
    (output / f"{prefix}_adam.json").write_text(json.dumps(dict(
        schema=1, parameter_names_in_group_order=order, param_groups=state["param_groups"],
        all_step_counters=steps, numpy_archive=f"{prefix}_adam.npz", pickle_used=False), indent=2) + "\n")
    return dict(optimizer_parameter_count=len(steps), all_joint_adam_steps=60)


def run(data, generator_arrays, actor_arrays, output):
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    device = torch.device("cpu")
    data = tensors(data, device)
    output.mkdir(parents=True, exist_ok=False)
    result = dict(schema="hepta.ndu.risk-followup.v1", completed=False, device="cpu", torch=torch.__version__,
        initialization="same retained 1103_joint initial weights as v2", training_inputs=len(data["x"]),
        batch_seeds=[4103, 5207, 6301], arms=["oracle_oce", "calibrated_oce"], batch_size=32,
        model_steps_per_fit=60, independent_critic_pretraining_steps=200, selected_draws=4,
        evaluation="same training subset only", full_graph_enumerated=True, speedup_claim=False, fits=[])
    started = time.monotonic()
    with (output / "updates.jsonl").open("x") as journal, (output / "critic_updates.jsonl").open("x") as critic_journal:
        for seed in result["batch_seeds"]:
            batches = np.random.default_rng(seed).integers(0, len(data["x"]), size=(60, 32))
            for arm in result["arms"]:
                torch.manual_seed(seed)
                model = JointLowCost(generator_arrays, actor_arrays)
                model.set_arm("joint")
                critic = ConditionalCritic().double() if arm == "calibrated_oce" else None
                fit_started = time.monotonic()
                fit = dict(seed=seed, arm=arm, before_digest=parameter_digest(model),
                    initial=evaluate(model, data, critic), model_updates=0, critic_only_updates=0)
                if critic is not None:
                    fit["calibration"] = calibrate(model, critic, data, seed, critic_journal)
                    fit["critic_only_updates"] = fit["calibration"]["updates"]
                    fit["after_calibration"] = evaluate(model, data, critic)
                groups = [dict(params=list(model.theta.values()), lr=1e-4),
                          dict(params=[model.alpha, model.beta], lr=3e-4)]
                if critic is not None:
                    groups.append(dict(params=list(critic.parameters()), lr=1e-3))
                optimizer = torch.optim.Adam(groups, foreach=False, fused=False)
                active = finite_parameters(groups)
                sampling = torch.Generator().manual_seed(seed + 10000)
                for step, indices in enumerate(batches, 1):
                    positions = torch.from_numpy(indices)
                    inputs, targets, labels = (data[name][positions] for name in ("x", "target", "label"))
                    optimizer.zero_grad(set_to_none=True)
                    mass, reward, _ = terminal_law(model, inputs, targets, labels)
                    estimate = critic(inputs) if critic is not None else conditional_utility(mass, reward, 5).detach()
                    model_loss, critic_loss = selected_oce_losses(mass, reward, estimate, 5, 4, sampling)
                    loss = model_loss + critic_loss if critic is not None else model_loss
                    checked_step(loss, optimizer, active)
                    fit["model_updates"] = step
                    journal.write(json.dumps(dict(seed=seed, arm=arm, step=step, surrogate_loss=float(loss.detach()))) + "\n")
                    journal.flush()
                prefix = f"{seed}_{arm}"
                fit.update(after_digest=parameter_digest(model), final=evaluate(model, data, critic),
                    training_full_graph_input_evaluations=60 * 32,
                    diagnostic_full_graph_input_evaluations=len(data["x"]) * 2 * (3 if critic is not None else 2),
                    **save_state(output, prefix, model, critic, optimizer, sampling))
                fit["seconds"] = time.monotonic() - fit_started
                result["fits"].append(fit)
                print(json.dumps(fit), flush=True)
                (output / "RESULT.json").write_text(json.dumps(result, indent=2) + "\n")
    result.update(completed=True, elapsed_seconds=time.monotonic() - started,
        completed_model_updates=sum(fit["model_updates"] for fit in result["fits"]),
        completed_critic_only_updates=sum(fit["critic_only_updates"] for fit in result["fits"]))
    (output / "RESULT.json").write_text(json.dumps(result, indent=2) + "\n")
    return result
