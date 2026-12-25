"""Fixed training protocol and shared immutable artifact helpers."""
import argparse
import hashlib
import json
from pathlib import Path
import time

import numpy as np

from frozen_generator import FrozenGenerator, terminal_rewards
from linear_actor import ARMS, fit, value_and_gradient, visible_features

SEEDS = (1103, 2207, 3301)
SOURCE = Path(__file__).resolve().parent


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def sources():
    return {name: sha(SOURCE / name) for name in (
        "PROTOCOL.md", "frozen_generator.py", "linear_actor.py", "run_train.py",
        "run_evaluation.py", "qualification.py")}


def read_npz(path):
    with np.load(path, allow_pickle=False) as data:
        return {key: data[key].copy() for key in data.files}


def write_json(path, value):
    with Path(path).open("x", encoding="utf-8") as handle:
        json.dump(value, handle, indent=2, sort_keys=True, allow_nan=False)
        handle.write("\n")


def write_npz(path, **arrays):
    with Path(path).open("xb") as handle:
        np.savez_compressed(handle, **arrays)


def checkpoint(bundle, seed):
    return Path(bundle) / f"run/training/seed_{seed}/joint.npz"


def train(args):
    bundle, out = Path(args.bundle), Path(args.output)
    fixed = sources()
    qualified = json.loads(Path(args.qualification).read_text())
    if qualified["source_sha256"] != fixed or qualified["status"] != "passed":
        raise ValueError("Qualification/source mismatch")
    train_path = bundle / "data/train.npz"
    data = read_npz(train_path)
    if set(data) != {"x", "target", "label", "id"} or data["x"].shape != (1078, 128):
        raise ValueError("Expected the retained 1078-example training archive")
    if sha(train_path) != qualified["train_sha256"] or len(np.unique(data["id"])) != 1078:
        raise ValueError("Training archive identity mismatch")
    out.mkdir(parents=True, exist_ok=False)
    write_npz(out / "train_ids.npz", id=data["id"])
    manifest = dict(schema="hepta.low-cost.training.v1", source_sha256=fixed,
                    qualification_sha256=sha(args.qualification), train_sha256=sha(train_path),
                    numpy_version=np.__version__, evaluation_targets_read=False, seeds={})
    for seed in SEEDS:
        path = checkpoint(bundle, seed)
        if sha(path) != qualified["checkpoint_sha256"][str(seed)]:
            raise ValueError("Generator changed after qualification")
        tree = FrozenGenerator(path).tree(data["x"])
        rewards = terminal_rewards(tree, data["target"], data["label"])
        batch_reference = None
        for arm in ARMS:
            start = time.perf_counter()
            initial = [np.random.default_rng(seed + 700000).normal(0, .001, (96, 3)), np.zeros(3)]
            parameters, history, batches = fit(tree, rewards, arm, seed)
            if batch_reference is not None and not np.array_equal(batch_reference, batches):
                raise ValueError("Arm batches differ")
            batch_reference = batches
            write_npz(out / f"{seed}_{arm}.npz", weight=parameters[0], bias=parameters[1],
                      initial_weight=initial[0], initial_bias=initial[1])
            features = visible_features(tree, arm)
            values = [float(value_and_gradient(tree, rewards, features, p)[0].mean())
                      for p in (initial, parameters)]
            write_json(out / f"{seed}_{arm}.json", dict(history=history, initial_final_J=values,
                                                       seconds=time.perf_counter() - start))
        write_npz(out / f"{seed}_batches.npz", indices=batch_reference, train_ids=data["id"])
        manifest["seeds"][str(seed)] = dict(checkpoint_sha256=sha(path))
    if sources() != fixed:
        raise ValueError("Source changed during training")
    manifest["files"] = {p.name: sha(p) for p in sorted(out.iterdir()) if p.is_file()}
    write_json(out / "manifest.json", manifest)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("bundle", "qualification", "output"):
        parser.add_argument("--" + name, required=True)
    train(parser.parse_args())
