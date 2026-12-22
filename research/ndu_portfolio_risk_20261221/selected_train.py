"""Paired full-tree/selected OCE training; costs are measured, not presumed."""

import copy
import hashlib
import json
from pathlib import Path
import time

import numpy as np
import torch

from dense_risk import dense_batch
from model import JointLowCost
from selected_risk import complete_zero_gradients, oce_from_paths, selected_batch
from selected_state import compare_checkpoints, save_checkpoint
from torch_objective import ConditionalCritic
from train_pilot import evaluate, parameter_digest


def initialization(generator_arrays, actor_arrays, seed):
    torch.manual_seed(seed)
    model = JointLowCost(generator_arrays, actor_arrays)
    model.set_arm("joint")
    critic = ConditionalCritic().to(dtype=torch.float64)
    groups = [dict(params=list(model.theta.values()), lr=1e-4),
              dict(params=[model.alpha, model.beta], lr=3e-4),
              dict(params=list(critic.parameters()), lr=1e-3)]
    optimizer = torch.optim.Adam(groups, foreach=False, fused=False)
    sampling = torch.Generator().manual_seed(seed + 10000)
    return model, critic, optimizer, sampling


def load_inputs(root):
    with np.load(root / "data.npz", allow_pickle=False) as source:
        data = {name: torch.from_numpy(source[name]).to(
            dtype=torch.int64 if name in ("id", "label") else torch.float64) for name in source.files}
    with np.load(root / "generator.npz", allow_pickle=False) as source:
        generator_arrays = {name: source[name] for name in source.files}
    with np.load(root / "actor.npz", allow_pickle=False) as source:
        actor_arrays = {name: source[name] for name in source.files}
    return data, generator_arrays, actor_arrays


def update(model, critic, optimizer, sampling, data, indices, backend):
    if backend not in ("dense", "selected"):
        raise ValueError("Unknown paired backend")
    inputs, targets, labels = (data[name][indices] for name in ("x", "target", "label"))
    optimizer.zero_grad(set_to_none=True)
    started = time.perf_counter_ns()
    if backend == "selected":
        def forbidden(*args, **kwargs):
            raise AssertionError("Selected training entered full-tree evaluation")
        guarded = copy.copy(model)
        guarded.tree = forbidden
        batch = selected_batch(guarded, inputs, targets, labels, 4, sampling)
    else:
        batch = dense_batch(model, inputs, targets, labels, 4, sampling)
    losses = oce_from_paths(batch["reward"], batch["log_probability"], critic(inputs))
    forward_finished = time.perf_counter_ns()
    sum(losses).backward()
    backward_finished = time.perf_counter_ns()
    active = [parameter for group in optimizer.param_groups for parameter in group["params"]]
    missing = complete_zero_gradients(active)
    optimizer.step()
    if any(not bool(torch.isfinite(parameter).all()) for parameter in active):
        raise FloatingPointError("Nonfinite model/critic state after update")
    optimizer_finished = time.perf_counter_ns()
    return dict(model_loss=float(losses[0].detach()), critic_loss=float(losses[1].detach()),
                mean_sampled_reward=float(batch["reward"].detach().mean()),
                generator_actor_forward_macs=batch["forward_macs"], critic_forward_macs=len(inputs) * 4128,
                inference_macs_sum=int(batch["inference_macs"].sum()),
                route_counts=torch.bincount(batch["route"].flatten(), minlength=5).tolist(),
                leaf_sha256=hashlib.sha256(batch["leaf"].numpy().tobytes()).hexdigest(),
                rng_sha256=hashlib.sha256(sampling.get_state().numpy().tobytes()).hexdigest(),
                completed_missing_zero_gradients=missing, full_tree_calls=batch["full_tree_calls"],
                forward_ns=forward_finished - started, backward_ns=backward_finished - forward_finished,
                optimizer_and_gradient_check_ns=optimizer_finished - backward_finished)


def run(root, output):
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    data, generator_arrays, actor_arrays = load_inputs(root)
    output.mkdir(exist_ok=False)
    result = dict(schema="hepta.ndu.selected-risk-training.v1", completed=False,
                  training_inputs=len(data["x"]), heldout_inputs=0, batch_size=32, draws=4,
                  steps_per_fit=60, seeds=[4103, 5207, 6301], torch=torch.__version__,
                  device="cpu", dtype="float64", risk_aversion=5, independent_critic=True,
                  full_tree_in_selected_training_updates=False, exact_endpoint_evaluation=True,
                  all_in_speedup_claim=False, fits=[], paired=[])
    all_records = {}
    started = time.perf_counter_ns()
    with (output / "updates.jsonl").open("x") as journal:
        for position, seed in enumerate(result["seeds"]):
            batches = np.random.default_rng(seed).integers(0, len(data["x"]), size=(60, 32), dtype=np.int64)
            order = ("dense", "selected") if position % 2 == 0 else ("selected", "dense")
            for backend in order:
                model, critic, optimizer, sampling = initialization(generator_arrays, actor_arrays, seed)
                initial = evaluate(model, data, critic)
                before = parameter_digest(model)
                rows = []
                training_started = time.perf_counter_ns()
                for step, indices in enumerate(batches, 1):
                    row = update(model, critic, optimizer, sampling, data, indices, backend)
                    row.update(seed=seed, arm=backend, step=step)
                    journal.write(json.dumps(row, sort_keys=True) + "\n")
                    journal.flush()
                    rows.append(row)
                    if step == 30:
                        save_checkpoint(output / f"{seed}_{backend}_step30.npz", model, critic, optimizer,
                                        sampling, batches, step, seed)
                training_elapsed = time.perf_counter_ns() - training_started
                final = evaluate(model, data, critic)
                generator_out, actor_out = model.exported()
                np.savez_compressed(output / f"{seed}_{backend}_generator.npz", **generator_out)
                np.savez_compressed(output / f"{seed}_{backend}_actor.npz", **actor_out)
                np.savez_compressed(output / f"{seed}_{backend}_critic.npz",
                                    **{name: parameter.detach().numpy() for name, parameter in critic.named_parameters()})
                final_hash = save_checkpoint(output / f"{seed}_{backend}_step60.npz", model, critic, optimizer,
                                             sampling, batches, 60, seed)
                fit = dict(seed=seed, arm=backend, updates=60, initial=initial, final=final,
                           before_digest=before, after_digest=parameter_digest(model),
                           training_loop_ns_including_journal_and_midpoint_save=training_elapsed,
                           final_checkpoint_sha256=final_hash,
                           summed_update_ns=sum(row["forward_ns"] + row["backward_ns"] +
                                                row["optimizer_and_gradient_check_ns"] for row in rows),
                           summed_forward_ns=sum(row["forward_ns"] for row in rows),
                           summed_backward_ns=sum(row["backward_ns"] for row in rows),
                           generator_actor_forward_macs=sum(row["generator_actor_forward_macs"] for row in rows),
                           critic_forward_macs=sum(row["critic_forward_macs"] for row in rows),
                           full_tree_calls_in_updates=sum(row["full_tree_calls"] for row in rows))
                result["fits"].append(fit)
                all_records[(seed, backend)] = rows
                print(json.dumps(fit), flush=True)
                (output / "RESULT.json").write_text(json.dumps(result, indent=2) + "\n")
            dense_rows, selected_rows = (all_records[(seed, backend)] for backend in ("dense", "selected"))
            same_paths = all(first["leaf_sha256"] == second["leaf_sha256"] for first, second in zip(dense_rows, selected_rows))
            same_rng = all(first["rng_sha256"] == second["rng_sha256"] for first, second in zip(dense_rows, selected_rows))
            state = compare_checkpoints(output / f"{seed}_dense_step60.npz",
                                        output / f"{seed}_selected_step60.npz", tolerance=1e-9)
            result["paired"].append(dict(seed=seed, all_step_paths_equal=same_paths,
                                         all_step_rng_equal=same_rng, final_state=state))
            if not same_paths or not same_rng or not state["passed"]:
                (output / "RESULT.json").write_text(json.dumps(result, indent=2) + "\n")
                raise AssertionError("Paired backend trajectory or state gate failed")
    result.update(completed=True, completed_model_updates=sum(fit["updates"] for fit in result["fits"]),
                  selected_model_updates=sum(fit["updates"] for fit in result["fits"] if fit["arm"] == "selected"),
                  elapsed_ns_including_evaluation_and_saves=time.perf_counter_ns() - started)
    (output / "RESULT.json").write_text(json.dumps(result, indent=2) + "\n")
    return result


if __name__ == "__main__":
    run(Path(__file__).parent, Path("../training"))
