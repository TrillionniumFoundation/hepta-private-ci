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
