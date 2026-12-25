import hashlib
import json
from pathlib import Path

import numpy as np
import torch

from model import JointLowCost
from torch_objective import ConditionalCritic
from train_pilot import evaluate, parameter_digest


def arrays(path):
    with np.load(path, allow_pickle=False) as source:
        return {name: source[name] for name in source.files}


def tensors(data, device):
    return {name: torch.from_numpy(value).to(
        device=device, dtype=torch.int64 if name in ("label", "id") else torch.float64)
        for name, value in data.items()}


def verify(source, training):
    source, training = Path(source), Path(training)
    torch.set_num_threads(1)
    result = json.loads((training / "RESULT.json").read_text())
    journal = [json.loads(line) for line in (training / "updates.jsonl").read_text().splitlines()]
    expected_keys = {(seed, arm, step) for seed in (4103, 5207, 6301)
                     for arm in ("affine", "entropic", "oce") for step in range(1, 61)}
    actual_keys = [(row["seed"], row["arm"], row["step"]) for row in journal]
    if len(actual_keys) != 540 or set(actual_keys) != expected_keys:
        raise ValueError("Missing or duplicated v2 update journal entry")
    if not all(np.isfinite(row["loss"]) for row in journal):
        raise ValueError("Nonfinite recorded objective")
    expected_fits = {(seed, arm) for seed in (4103, 5207, 6301)
                     for arm in ("affine", "entropic", "oce")}
    if len(result["fits"]) != 9 or {(fit["seed"], fit["arm"]) for fit in result["fits"]} != expected_fits:
        raise ValueError("Missing or duplicated v2 fit")
    data = tensors(arrays(source / "data.npz"), torch.device("cpu"))
    initial_generator, initial_actor = arrays(source / "generator.npz"), arrays(source / "actor.npz")
    initial = JointLowCost(initial_generator, initial_actor)
    initial_digest = parameter_digest(initial)
    records = []
    max_metric_error = 0.0
    for fit in result["fits"]:
        prefix = f'{fit["seed"]}_{fit["arm"]}'
        generator_path = training / f"{prefix}_generator.npz"
        actor_path = training / f"{prefix}_actor.npz"
        generator, actor = arrays(generator_path), arrays(actor_path)
        if generator.keys() != initial_generator.keys() or actor.keys() != initial_actor.keys():
            raise ValueError("Checkpoint keys changed")
        original_arrays = dict(initial_generator, **initial_actor)
        current_arrays = dict(generator, **actor)
        for name, value in current_arrays.items():
            if value.shape != original_arrays[name].shape or not np.isfinite(value).all():
                raise ValueError("Invalid checkpoint array")
        model = JointLowCost(generator, actor)
        if fit["before_digest"] != initial_digest or parameter_digest(model) != fit["after_digest"]:
            raise ValueError("Checkpoint does not reproduce recorded parameter identity")
        critic = None
        paths = [generator_path, actor_path]
        if fit["arm"] == "oce":
            critic = ConditionalCritic().double()
            critic_path = training / f"{prefix}_critic.npz"
            critic.load_state_dict({name: torch.from_numpy(value) for name, value in arrays(critic_path).items()}, strict=True)
            paths.append(critic_path)
        metrics = evaluate(model, data, critic)
        for name, value in metrics.items():
            if value is None:
                if fit["final"][name] is not None:
                    raise ValueError("Metric availability changed")
                continue
            difference = abs(value - fit["final"][name])
            if not np.isfinite(value) or difference > 1e-12:
                raise ValueError(f"Metric mismatch for {prefix}: {name}")
            max_metric_error = max(max_metric_error, difference)
        records.append(dict(seed=fit["seed"], arm=fit["arm"], final_metrics=metrics,
            changed_arrays=[name for name in current_arrays if not np.array_equal(current_arrays[name], original_arrays[name])],
            checkpoint_sha256={path.name: hashlib.sha256(path.read_bytes()).hexdigest() for path in paths}))
    return dict(schema="hepta.ndu.pilot-reload.v1", passed=True, fits=len(records), journal_entries=len(journal),
        checkpoint_files=sum(len(record["checkpoint_sha256"]) for record in records),
        max_metric_absolute_error=max_metric_error, initial_parameter_digest=initial_digest,
        optimizer_state_was_retained=False, same_evaluation_implementation=True,
        training_result_sha256=hashlib.sha256((training / "RESULT.json").read_bytes()).hexdigest(), records=records)
