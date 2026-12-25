"""Bounded paired training qualification; a mechanistic pilot, not a benchmark."""

import hashlib
import json
from pathlib import Path
import time

import numpy as np
import torch

from model import JointLowCost
from torch_objective import ConditionalCritic, conditional_utility, selected_oce_losses, terminal_law


def parameter_digest(model):
    hasher = hashlib.sha256()
    for name, parameter in model.named_parameters():
        hasher.update(name.encode())
        hasher.update(parameter.detach().cpu().numpy().tobytes())
    return hasher.hexdigest()


def evaluate(model, data, critic=None):
    totals = {"stochastic_ce0": [], "stochastic_ce5": [], "greedy_ce0": [], "greedy_ce5": [], "stochastic_quality": [], "critic_gap": []}
    with torch.no_grad():
        for start in range(0, len(data["x"]), 32):
            batch = {key: value[start:start + 32] for key, value in data.items()}
            for greedy, mode in ((False, "stochastic"), (True, "greedy")):
                mass, reward, quality = terminal_law(model, batch["x"], batch["target"], batch["label"], greedy=greedy)
                for gamma in (0, 5):
                    utility = conditional_utility(mass, reward, gamma)
                    totals[f"{mode}_ce{gamma}"].extend(utility.cpu().tolist())
                if not greedy:
                    totals["stochastic_quality"].extend((mass * quality).sum(-1).cpu().tolist())
                    if critic is not None:
                        estimate = critic(batch["x"])
                        lower = estimate - (mass * (-5 * (reward - estimate[:, None])).expm1()).sum(-1) / 5
                        totals["critic_gap"].extend((conditional_utility(mass, reward, 5) - lower).cpu().tolist())
    return {key: float(np.mean(value)) if value else None for key, value in totals.items()}


def run(data, generator_arrays, actor_arrays, output):
    torch.set_num_threads(1)
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    torch.use_deterministic_algorithms(True)
    data = {key: torch.from_numpy(value).to(device=device, dtype=torch.int64 if key in ("label", "id") else torch.float64)
            for key, value in data.items()}
    result = dict(schema="hepta.ndu.risk-pilot.v1", completed=False, device=str(device), torch=torch.__version__,
        cuda_device=torch.cuda.get_device_name(0) if device.type == "cuda" else None,
        training_inputs=len(data["x"]), batch_size=32, steps_per_fit=60, selected_draws=4,
        initialization="retained 1103_joint initial weights", batch_seeds=[4103, 5207, 6301],
        arms=["affine", "entropic", "oce"], evaluation="same training subset only", fits=[],
        full_graph_enumerated_even_for_selected_oce=True, speedup_claim=False, backbone_is_large_model=False)
    output.mkdir(parents=True, exist_ok=False)
    started = time.monotonic()
    with (output / "updates.jsonl").open("x") as journal:
        for seed in result["batch_seeds"]:
            batches = np.random.default_rng(seed).integers(0, len(data["x"]), size=(60, 32))
            for arm in result["arms"]:
                torch.manual_seed(seed)
                model = JointLowCost(generator_arrays, actor_arrays).to(device)
                model.set_arm("joint")
                critic = ConditionalCritic().to(device=device, dtype=torch.float64)
                actor_parameters = [model.alpha, model.beta]
                groups = [dict(params=list(model.theta.values()), lr=1e-4), dict(params=actor_parameters, lr=3e-4)]
                if arm == "oce":
                    groups.append(dict(params=list(critic.parameters()), lr=1e-3))
                optimizer = torch.optim.Adam(groups, foreach=False, fused=False)
                sampling = torch.Generator(device=device).manual_seed(seed + 10000)
                fit_started = time.monotonic()
                fit = dict(seed=seed, arm=arm, before_digest=parameter_digest(model), initial=evaluate(model, data, critic if arm == "oce" else None), updates=0)
                for step, indices in enumerate(batches, 1):
                    positions = torch.from_numpy(indices).to(device)
                    inputs, targets, labels = (data[key][positions] for key in ("x", "target", "label"))
                    optimizer.zero_grad(set_to_none=True)
                    mass, reward, _ = terminal_law(model, inputs, targets, labels)
                    if arm == "oce":
                        actor_loss, critic_loss = selected_oce_losses(mass, reward, critic(inputs), 5, 4, sampling)
                        loss = actor_loss + critic_loss
                    else:
                        loss = -conditional_utility(mass, reward, 0 if arm == "affine" else 5).mean()
                    if not bool(torch.isfinite(loss)):
                        raise FloatingPointError("Nonfinite objective before update")
                    loss.backward()
                    active = [parameter for group in groups for parameter in group["params"]]
                    if any(parameter.grad is None or not bool(torch.isfinite(parameter.grad).all()) for parameter in active):
                        raise FloatingPointError("Nonfinite or missing gradient")
                    optimizer.step()
                    if any(not bool(torch.isfinite(parameter).all()) for parameter in active):
                        raise FloatingPointError("Nonfinite parameter after update")
                    fit["updates"] = step
                    journal.write(json.dumps(dict(seed=seed, arm=arm, step=step, loss=float(loss.detach()))) + "\n")
                    journal.flush()
                fit.update(after_digest=parameter_digest(model), final=evaluate(model, data, critic if arm == "oce" else None), seconds=time.monotonic() - fit_started)
                result["fits"].append(fit)
                generator_out, actor_out = model.exported()
                np.savez_compressed(output / f"{seed}_{arm}_generator.npz", **generator_out)
                np.savez_compressed(output / f"{seed}_{arm}_actor.npz", **actor_out)
                if arm == "oce":
                    np.savez_compressed(output / f"{seed}_{arm}_critic.npz", **{name: parameter.detach().cpu().numpy() for name, parameter in critic.named_parameters()})
                print(json.dumps(fit), flush=True)
                (output / "RESULT.json").write_text(json.dumps(result, indent=2) + "\n")
    result.update(completed=True, elapsed_seconds=time.monotonic() - started, completed_updates=sum(fit["updates"] for fit in result["fits"]))
    (output / "RESULT.json").write_text(json.dumps(result, indent=2) + "\n")
    return result
