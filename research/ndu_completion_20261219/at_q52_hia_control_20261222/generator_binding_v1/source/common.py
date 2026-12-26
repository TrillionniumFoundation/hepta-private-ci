"""Frozen inputs and runtime identity for one CPU-only joint-learning study."""
import argparse
import hashlib
import importlib
import json
from pathlib import Path
import sys

import numpy as np
import torch

HERE = Path(__file__).resolve().parent
SOURCES = ("model.py", "common.py", "qualify.py", "train.py", "PROTOCOL_ZH.md", "THEORY_ZH.md")
SEEDS = (1103, 2207, 3301)
ARMS = ("actor_only", "generator_only", "joint", "static_T")
INPUTS = ("train.npz", "reference/frozen_generator.py", "reference/linear_actor.py",
          *(f"generator_{seed}.npz" for seed in SEEDS), *(f"actor_{seed}.npz" for seed in SEEDS))
PLAN = dict(seeds=list(SEEDS), arms=list(ARMS), steps=600, batch_size=64,
    batch_seed_offset=1200000, theta_learning_rate=1e-4, phi_learning_rate=1e-3,
    adam_betas=[0.9, 0.999], adam_epsilon=1e-8, weight_decay=0,
    torch_threads=2, torch_interop_threads=1, dtype="float64", training_inputs=1078,
    budget=18000, linear_mac_price=5e-6, qualification_rows=[0, 1], qualification_ids=[1059, 205],
    direction_seed_offset=1300000, difference_steps=[1e-5, 3e-6],
    difference_atol=5e-9, difference_rtol=2e-5, gradient_atol=2e-9, gradient_rtol=2e-8,
    feature_atol=2e-11, probability_atol=2e-10, reward_atol=2e-12,
    objective_atol=2e-10, mass_sum_atol=2e-13, total_training_deadline_seconds=7200)


def require(condition, message):
    if not condition:
        raise ValueError(message)


def identity(path):
    raw = Path(path).read_bytes()
    return dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())


def dump(path, value):
    with Path(path).open("x", encoding="utf-8") as stream:
        json.dump(value, stream, indent=2, sort_keys=True, allow_nan=False)
        stream.write("\n")


def npz(path, arrays):
    with Path(path).open("xb") as stream:
        np.savez_compressed(stream, **arrays)


def arrays(path):
    with np.load(path, allow_pickle=False) as archive:
        return {name: archive[name].copy() for name in archive.files}


def runtime():
    require(sys.version_info[:3] == (3, 14, 4) and np.__version__ == "2.3.5"
            and torch.__version__ == "2.14.0+cpu", "Fixed CPU environment required")
    prefix = Path("/home/qian-qi/.cache/hepta-ndu-joint-282018167c22/venv")
    require(Path(sys.prefix).resolve() == prefix and torch.version.cuda is None and torch.version.hip is None,
            "Unexpected interpreter or accelerator build")
    modules = {name: str(Path(module.__file__).resolve()) for name, module in (("numpy", np), ("torch", torch))}
    require(all(Path(path).is_relative_to(prefix) for path in modules.values()), "Module outside isolated environment")
    torch.set_num_threads(PLAN["torch_threads"])
    torch.set_num_interop_threads(PLAN["torch_interop_threads"])
    torch.use_deterministic_algorithms(True)
    return dict(python=sys.version, executable=sys.executable, prefix=str(prefix), modules=modules,
                numpy=np.__version__, torch=torch.__version__, threads=torch.get_num_threads(),
                interop_threads=torch.get_num_interop_threads(), deterministic=torch.are_deterministic_algorithms_enabled())


def options(description):
    parser = argparse.ArgumentParser(description=description)
    parser.add_argument("--inputs", type=Path, required=True)
    parser.add_argument("--freeze-sha256", required=True)
    parser.add_argument("--publication", required=True)
    parser.add_argument("--output", type=Path, required=True)
    return parser


def verify(args):
    freeze_path = HERE / "SOURCE_FREEZE.json"
    require(identity(freeze_path)["sha256"] == args.freeze_sha256, "Source-freeze digest changed")
    freeze = json.loads(freeze_path.read_bytes())
    require(freeze["schema"] == "hepta.joint-low-cost-training.freeze.v1" and freeze["plan"] == PLAN,
            "Different scientific plan")
    require(set(freeze["source_files"]) == set(SOURCES) and set(freeze["input_files"]) == set(INPUTS),
            "Incomplete source/input identity")
    observed = {}
    for kind, root, expected in (("source", HERE, freeze["source_files"]), ("input", args.inputs, freeze["input_files"])):
        for name, expected_identity in expected.items():
            path = root / name
            require(path.resolve().is_relative_to(root.resolve()) and not path.is_symlink(), "Input path changed")
            actual = identity(path)
            require(actual == expected_identity, "Changed frozen member: " + name)
            observed[kind + "/" + name] = actual
    require(len(args.publication) == 40 and all(c in "0123456789abcdef" for c in args.publication),
            "Published commit identity required")
    return dict(source_freeze_sha256=args.freeze_sha256, members=observed)


def read_training(inputs):
    data = arrays(inputs / "train.npz")
    require(set(data) == {"x", "target", "label", "id"}, "Training archive members differ")
    for name, width in (("x", 128), ("target", 64)):
        value = data[name]
        require(value.dtype == np.float32 and value.shape == (1078, width) and np.isfinite(value).all()
                and ((value >= 0) & (value <= 1)).all(), "Training image/observation format differs")
    require(np.isin(data["x"][:, 64:], [0, 1]).all(), "Visibility bits changed")
    for name in ("label", "id"):
        require(data[name].dtype == np.int64 and data[name].shape == (1078,), "Training integer metadata differs")
    require(np.isin(data["label"], np.arange(10)).all() and len(np.unique(data["id"])) == 1078
            and np.all((data["id"] >= 0) & (data["id"] < 1797)), "Invalid labels or identifiers")
    require(data["id"][:2].tolist() == PLAN["qualification_ids"], "Qualification prefix changed")
    return data


def initial(inputs, seed):
    from model import JointLowCost
    generator, actor = arrays(inputs / f"generator_{seed}.npz"), arrays(inputs / f"actor_{seed}.npz")
    require(all(value.dtype.kind == "f" and np.isfinite(value).all() for value in (*generator.values(), *actor.values())),
            "Nonfinite or nonfloat initial checkpoint")
    model = JointLowCost(generator, actor)
    inventory = {kind: {name: dict(shape=list(value.shape), dtype=value.dtype.str, bytes=value.nbytes)
                        for name, value in table.items()} for kind, table in (("generator", generator), ("actor", actor))}
    return model, inventory


def reference(inputs):
    root = (inputs / "reference").resolve()
    sys.path.insert(0, str(root))
    modules = {name: importlib.import_module(name) for name in ("frozen_generator", "linear_actor")}
    require(all(Path(module.__file__).resolve() == root / (name + ".py") for name, module in modules.items()),
            "Unexpected independent reference module")
    return modules


def tensor_data(data, indices):
    return (torch.from_numpy(data["x"][indices].astype(np.float64)),
            torch.from_numpy(data["target"][indices].astype(np.float64)),
            torch.from_numpy(data["label"][indices].copy()))


def manifest(output):
    dump(output / "MANIFEST.json", {str(p.relative_to(output)): identity(p)
                                  for p in sorted(output.rglob("*")) if p.is_file()})
