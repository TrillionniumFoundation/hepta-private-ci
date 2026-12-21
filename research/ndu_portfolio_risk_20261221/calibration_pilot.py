import json
import time

import numpy as np
import torch

from followup_pilot import checked_step, finite_parameters, save_state
from model import JointLowCost
from torch_objective import ConditionalCritic, conditional_utility, selected_oce_losses, terminal_law
from train_pilot import evaluate, parameter_digest
from verify_pilot import tensors


def calibration_gap(estimate, targets, risk_aversion):
    if risk_aversion <= 0 or estimate.shape != targets.shape:
        raise ValueError("Positive risk and matching conditional labels are required")
    residual = risk_aversion * (estimate - targets.detach())
    return (residual.expm1() - residual) / risk_aversion


def calibration_metrics(estimate, targets):
    residual = estimate - targets
    multiplier = (5 * residual).exp()
    return dict(mse=float(residual.square().mean()), gap=float(calibration_gap(estimate, targets, 5).mean()),
        max_absolute_error=float(residual.abs().max()), mean_multiplier=float(multiplier.mean()),
        min_multiplier=float(multiplier.min()), max_multiplier=float(multiplier.max()),
        multiplier_quantiles=torch.quantile(multiplier, torch.tensor([0.1, 0.5, 0.9], dtype=multiplier.dtype)).tolist())


def calibrate_risk_gap(model, critic, data, seed, journal):
    started = time.monotonic()
    frozen_digest = parameter_digest(model)
    with torch.no_grad():
        targets = []
        for start in range(0, len(data["x"]), 32):
            mass, reward, _ = terminal_law(
                model, data["x"][start:start + 32], data["target"][start:start + 32], data["label"][start:start + 32])
            targets.append(conditional_utility(mass, reward, 5))
        targets = torch.cat(targets)
        initial = calibration_metrics(critic(data["x"]), targets)
    batches = np.random.default_rng(seed + 20000).integers(0, len(targets), size=(200, 32))
    optimizer = torch.optim.Adam(critic.parameters(), lr=1e-3, foreach=False, fused=False)
    for step, indices in enumerate(batches, 1):
        positions = torch.from_numpy(indices)
        optimizer.zero_grad(set_to_none=True)
        loss = calibration_gap(critic(data["x"][positions]), targets[positions], 5).mean()
        checked_step(loss, optimizer, list(critic.parameters()))
        journal.write(json.dumps(dict(seed=seed, phase="critic_only", step=step,
                                      calibration_gap=float(loss.detach()))) + "\n")
        journal.flush()
    if parameter_digest(model) != frozen_digest or any(parameter.grad is not None for parameter in model.parameters()):
        raise ValueError("Calibration changed or differentiated the generator")
    with torch.no_grad():
        final = calibration_metrics(critic(data["x"]), targets)
    return dict(updates=200, initial=initial, final=final, regression_input_evaluations=6400,
        full_law_target_input_evaluations=len(targets), critic_diagnostic_input_evaluations=2 * len(targets),
        model_digest_unchanged=True, pretraining_optimizer_discarded=True, seconds=time.monotonic() - started)


def run(data, generator_arrays, actor_arrays, output):
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    data = tensors(data, torch.device("cpu"))
    output.mkdir(parents=True, exist_ok=False)
    result = dict(schema="hepta.ndu.risk-gap-calibration.v1", completed=False, device="cpu", torch=torch.__version__,
        initialization="same retained 1103_joint initial weights as v2", training_inputs=len(data["x"]),
        batch_seeds=[4103, 5207, 6301], arms=["risk_calibrated_oce"], batch_size=32,
        model_steps_per_fit=60, independent_critic_pretraining_steps=200, selected_draws=4,
        evaluation="same training subset only", full_graph_enumerated=True, speedup_claim=False,
        adaptive_followup_after_observing_previous_mse_results=True, fits=[])
    started = time.monotonic()
    with (output / "updates.jsonl").open("x") as journal, (output / "critic_updates.jsonl").open("x") as critic_journal:
        for seed in result["batch_seeds"]:
            torch.manual_seed(seed)
            model = JointLowCost(generator_arrays, actor_arrays)
            model.set_arm("joint")
            critic = ConditionalCritic().double()
            initial_parameters = {name: value.detach().clone() for name, value in model.named_parameters()}
            fit_started = time.monotonic()
            fit = dict(seed=seed, arm="risk_calibrated_oce", before_digest=parameter_digest(model),
                initial=evaluate(model, data, critic), model_updates=0, critic_only_updates=0)
            fit["calibration"] = calibrate_risk_gap(model, critic, data, seed, critic_journal)
            fit["critic_only_updates"] = fit["calibration"]["updates"]
            fit["after_calibration"] = evaluate(model, data, critic)
            groups = [dict(params=list(model.theta.values()), lr=1e-4),
                      dict(params=[model.alpha, model.beta], lr=3e-4),
                      dict(params=list(critic.parameters()), lr=1e-3)]
            optimizer = torch.optim.Adam(groups, foreach=False, fused=False)
            active = finite_parameters(groups)
            sampling = torch.Generator().manual_seed(seed + 10000)
            batches = np.random.default_rng(seed).integers(0, len(data["x"]), size=(60, 32))
            for step, indices in enumerate(batches, 1):
                positions = torch.from_numpy(indices)
                inputs, targets, labels = (data[name][positions] for name in ("x", "target", "label"))
                optimizer.zero_grad(set_to_none=True)
                mass, reward, _ = terminal_law(model, inputs, targets, labels)
                model_loss, critic_loss = selected_oce_losses(mass, reward, critic(inputs), 5, 4, sampling)
                loss = model_loss + critic_loss
                checked_step(loss, optimizer, active)
                fit["model_updates"] = step
                journal.write(json.dumps(dict(seed=seed, arm=fit["arm"], step=step,
                                              surrogate_loss=float(loss.detach()))) + "\n")
                journal.flush()
            prefix = f"{seed}_risk_calibrated_oce"
            fit.update(after_digest=parameter_digest(model), final=evaluate(model, data, critic),
                training_full_graph_input_evaluations=60 * 32,
                diagnostic_full_graph_input_evaluations=6 * len(data["x"]),
                model_parameter_delta_l2={name: float((value.detach() - initial_parameters[name]).norm())
                                          for name, value in model.named_parameters()},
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
