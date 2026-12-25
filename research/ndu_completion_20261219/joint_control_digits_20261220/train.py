"""Frozen CPU training protocol; reads train.npz and never evaluation targets."""

import argparse
import hashlib
import io
import json
import platform
import time
from pathlib import Path

import numpy as np
import torch

from model import JointDigitsModel


SEEDS = (1103, 2207, 3301)
ARMS = ("controller_only", "supervised_controller", "joint", "joint_frozen_encoder")
WARMUP_STEPS = 240
FINETUNE_STEPS = 240
BATCH_SIZE = 64
WARMUP_LR = 0.003
FINETUNE_LR = 0.001


def write_json(path, value):
    with path.open("x", encoding="utf-8") as handle:
        json.dump(value, handle, indent=2, sort_keys=True, allow_nan=False)
        handle.write("\n")


def checkpoint(path, model):
    arrays = {}
    for name, tensor in model.state_dict().items():
        if tensor.dtype != torch.float32:
            raise ValueError(f"non-float32 checkpoint state: {name}: {tensor.dtype}")
        arrays[name] = tensor.detach().cpu().numpy().copy()
    with path.open("xb") as handle:
        np.savez_compressed(handle, **arrays)
    return {"filename": path.name, "bytes": path.stat().st_size,
            "sha256": hashlib.sha256(path.read_bytes()).hexdigest()}


def validated_groups(model):
    groups = model.parameter_groups()
    if set(groups) != {"encoder", "generator", "actor"}:
        raise ValueError("model parameter groups do not match the frozen protocol")
    groups = {name: list(values) for name, values in groups.items()}
    identifiers = [id(p) for values in groups.values() for p in values]
    if len(identifiers) != len(set(identifiers)) or set(identifiers) != {
        id(p) for p in model.parameters()
    }:
        raise ValueError("parameter groups must partition all model parameters")
    if any(not values for values in groups.values()):
        raise ValueError("empty model parameter group")
    return groups


def changes(model, before):
    names = {id(p): name for name, p in model.named_parameters()}
    report = {}
    for group, parameters in validated_groups(model).items():
        current = torch.cat([p.detach().double().flatten() for p in parameters])
        original = torch.cat([before[names[id(p)]].double().flatten() for p in parameters])
        delta = current - original
        report[group] = {
            "parameters": current.numel(), "changed_coordinates": int((delta != 0).sum()),
            "delta_l2": float(torch.linalg.vector_norm(delta)),
            "delta_linf": float(delta.abs().max()),
            "initial_l2": float(torch.linalg.vector_norm(original)),
            "final_l2": float(torch.linalg.vector_norm(current)),
        }
    return report


def train_stage(model, data, batches, arm, learning_rate, path, seed):
    groups = validated_groups(model)
    for name, parameters in groups.items():
        enabled = (arm != "warmup" or name != "actor") and (
            arm != "controller_only" or name == "actor"
        ) and (arm != "joint_frozen_encoder" or name != "encoder")
        for parameter in parameters:
            parameter.requires_grad_(enabled)
    parameters = [p for p in model.parameters() if p.requires_grad]
    optimizer = torch.optim.Adam(parameters, lr=learning_rate, foreach=False)
    actor = groups["actor"]
    nonactor = groups["encoder"] + groups["generator"]
    started = time.perf_counter()
    last = None
    model.train()
    with path.open("x", encoding="utf-8") as log:
        for step, indices in enumerate(batches, start=1):
            step_started = time.perf_counter()
            x, target, label = (array[indices] for array in data)
            optimizer.zero_grad(set_to_none=True)
            losses = model.losses(
                x, target, label, policy="uniform" if arm == "warmup" else "learned"
            )
            if any(value.numel() != 1 or not bool(torch.isfinite(value))
                   for value in (losses["utility"], losses["supervised"])):
                raise FloatingPointError(f"nonfinite or nonscalar loss: {seed}/{arm}/{step}")
            if arm == "supervised_controller":
                actor_grads = torch.autograd.grad(-losses["utility"], actor, retain_graph=True)
                supervised_grads = torch.autograd.grad(losses["supervised"], nonactor)
                for parameter, grad in zip(actor + nonactor, actor_grads + supervised_grads):
                    parameter.grad = grad
            else:
                loss = losses["supervised"] if arm == "warmup" else -losses["utility"]
                loss.backward()
            if any(p.grad is None or not bool(torch.isfinite(p.grad).all()) for p in parameters):
                raise FloatingPointError(f"missing or nonfinite gradient: {seed}/{arm}/{step}")
            optimizer.step()
            if any(not bool(torch.isfinite(p).all()) for p in parameters):
                raise FloatingPointError(f"nonfinite parameter: {seed}/{arm}/{step}")
            last = {
                "seed": seed, "arm": arm, "step": step, "batch_size": len(indices),
                "utility_before_update": float(losses["utility"].detach()),
                "supervised_before_update": float(losses["supervised"].detach()),
                "step_wall_seconds": time.perf_counter() - step_started,
                "elapsed_wall_seconds": time.perf_counter() - started,
            }
            log.write(json.dumps(last, sort_keys=True, allow_nan=False) + "\n")
            log.flush()
    return {"steps": len(batches), "wall_seconds": time.perf_counter() - started,
            "batch_index_sha256": hashlib.sha256(batches.tobytes()).hexdigest(),
            "last_training_batch": last}


def run(data_directory, output_directory):
    """Run the predeclared seeds and arms without validation/test selection."""
    started = time.perf_counter()
    train_path = Path(data_directory) / "train.npz"
    output_directory = Path(output_directory)
    if output_directory.exists():
        raise FileExistsError(output_directory)
    train_bytes = train_path.read_bytes()
    with np.load(io.BytesIO(train_bytes), allow_pickle=False) as source:
        if set(source.files) != {"x", "target", "label", "id"}:
            raise ValueError("train.npz must contain only x, target, label and id")
        arrays = {name: source[name].copy() for name in source.files}
    count = len(arrays["id"])
    if count != 1078 or arrays["x"].shape != (count, 128) or arrays["target"].shape != (count, 64):
        raise ValueError("unexpected training split or dimensions")
    if arrays["label"].shape != (count,) or arrays["id"].shape != (count,):
        raise ValueError("invalid label or id dimensions")
    if arrays["x"].dtype != np.float32 or arrays["target"].dtype != np.float32:
        raise ValueError("training images must be float32")
    if arrays["label"].dtype != np.int64 or arrays["id"].dtype != np.int64:
        raise ValueError("training labels and identifiers must be int64")
    if len(np.unique(arrays["id"])) != count or not np.isin(arrays["label"], np.arange(10)).all():
        raise ValueError("invalid labels or duplicate identifiers")
    if any(not np.isfinite(arrays[name]).all() for name in ("x", "target")):
        raise ValueError("nonfinite training values")
    if any(((arrays[name] < 0) | (arrays[name] > 1)).any() for name in ("x", "target")):
        raise ValueError("training images lie outside [0,1]")
    if not np.isin(arrays["x"][:, 64:], [0.0, 1.0]).all():
        raise ValueError("visibility values must be binary")
    data = tuple(torch.from_numpy(arrays[name]) for name in ("x", "target", "label"))
    torch.set_num_threads(2)
    torch.set_num_interop_threads(1)
    torch.use_deterministic_algorithms(True)
    torch.set_default_dtype(torch.float32)
    source_directory = Path(__file__).resolve().parent
    source_files = {name: hashlib.sha256((source_directory / name).read_bytes()).hexdigest()
                    for name in ("model.py", "data.py", "train.py", "test_joint.py")}
    manifest = {
        "schema": "hepta.ndu.joint-digits.training.v1", "seeds": list(SEEDS),
        "arms": list(ARMS), "warmup_steps": WARMUP_STEPS, "finetune_steps": FINETUNE_STEPS,
        "batch_size": BATCH_SIZE, "warmup_lr": WARMUP_LR, "finetune_lr": FINETUNE_LR,
        "batch_sampling": "with replacement; warmup seed, finetuning seed+10000",
        "train_npz_sha256": hashlib.sha256(train_bytes).hexdigest(),
        "train_ids_sha256": hashlib.sha256(arrays["id"].tobytes()).hexdigest(),
        "source_sha256": source_files,
        "software": {"python": platform.python_version(), "numpy": np.__version__,
                     "torch": torch.__version__},
        "device": "cpu", "threads": 2, "interop_threads": 1,
        "evaluation_data_read": False,
        "supervised_controller": "utility gradients only actor; detached-uniform supervision only encoder/generator",
        "joint": "exact expected net utility gradients through all parameter groups",
        "joint_frozen_encoder": "exact expected net utility through generator/actor only",
        "optimizer_state": "new Adam per stage/arm; no warmup moments reused",
    }
    output_directory.mkdir(parents=True, exist_ok=False)
    write_json(output_directory / "manifest.json", manifest)
    summaries = []
    for seed in SEEDS:
        seed_directory = output_directory / f"seed_{seed}"
        seed_directory.mkdir()
        torch.manual_seed(seed)
        model = JointDigitsModel()
        initial = {name: tensor.detach().clone() for name, tensor in model.state_dict().items()}
        initial_file = checkpoint(seed_directory / "initial.npz", model)
        warm_batches = np.random.default_rng(seed).integers(count, size=(WARMUP_STEPS, BATCH_SIZE))
        warmup = train_stage(model, data, warm_batches, "warmup", WARMUP_LR,
                            seed_directory / "warmup.jsonl", seed)
        warmup["checkpoint"] = checkpoint(seed_directory / "warmup.npz", model)
        warmup["changes_from_initial"] = changes(model, initial)
        warm_state = {name: tensor.detach().clone() for name, tensor in model.state_dict().items()}
        fine_batches = np.random.default_rng(seed + 10000).integers(
            count, size=(FINETUNE_STEPS, BATCH_SIZE)
        )
        arms = {}
        for arm in ARMS:
            arm_model = JointDigitsModel()
            arm_model.load_state_dict(warm_state, strict=True)
            stage = train_stage(arm_model, data, fine_batches, arm, FINETUNE_LR,
                                seed_directory / f"{arm}.jsonl", seed)
            stage["checkpoint"] = checkpoint(seed_directory / f"{arm}.npz", arm_model)
            stage["changes_from_warmup"] = changes(arm_model, warm_state)
            arms[arm] = stage
            write_json(seed_directory / f"{arm}_training.json", stage)
        summary = {"seed": seed, "initial_checkpoint": initial_file, "warmup": warmup, "arms": arms}
        write_json(seed_directory / "summary.json", summary)
        summaries.append(summary)
    if any(hashlib.sha256((source_directory / name).read_bytes()).hexdigest() != digest
           for name, digest in source_files.items()):
        raise RuntimeError("training source changed during execution")
    result = {"status": "completed", "wall_seconds": time.perf_counter() - started,
              "seeds": summaries, "evaluation_data_read": False}
    write_json(output_directory / "summary.json", result)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data-dir", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    args = parser.parse_args()
    result = run(args.data_dir, args.output_dir)
    print(json.dumps({"status": result["status"], "wall_seconds": result["wall_seconds"],
                      "seeds": list(SEEDS), "arms": list(ARMS)}, sort_keys=True))


if __name__ == "__main__":
    main()
