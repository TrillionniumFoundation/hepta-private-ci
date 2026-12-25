"""Train-only change of coordinates; folded deployment keeps the parent actor."""
import hashlib
import json
from pathlib import Path
import sys

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import run_train as base
from frozen_generator import FrozenGenerator, terminal_rewards, FEE, SLICES, ROUTES
from linear_actor import ARMS, visible_features, action_probabilities, terminal_mass, route_macs, value_and_gradient

FILES = ("PROTOCOL.md", "coordinates.py", "train_preconditioned.py", "qualify_preconditioner.py")


def require(condition, message):
    if not condition:
        raise ValueError(message)


def identity(bundle, prior):
    frozen = json.loads((HERE / "SOURCE_FREEZE.json").read_text())
    require(frozen["source_sha256"] == {name: base.sha(HERE / name) for name in FILES}, "New source changed")
    require(frozen["base_source_sha256"] == base.sources(), "Parent source changed")
    require(base.sha(prior / "manifest.json") == frozen["prior_training_manifest_sha256"], "Prior run changed")
    manifest = json.loads((prior / "manifest.json").read_text())
    require(manifest["source_sha256"] == base.sources(), "Prior source identity mismatch")
    for name, digest in manifest["files"].items():
        require(Path(name).name == name and base.sha(prior / name) == digest, "Prior artifact changed: " + name)
    require(base.sha(bundle / "data/train.npz") == frozen["train_sha256"] == manifest["train_sha256"], "Training bytes changed")
    for seed in base.SEEDS:
        require(base.sha(base.checkpoint(bundle, seed)) == frozen["checkpoint_sha256"][str(seed)]
                == manifest["seeds"][str(seed)]["checkpoint_sha256"], "Generator identity mismatch")
    return frozen, manifest


def statistics(features):
    rows = [x.reshape(-1, 96) for x in features]
    count = sum(len(x) for x in rows)
    mean = sum(x.sum(0) for x in rows) / count
    std = np.sqrt(sum(((x - mean) ** 2).sum(0) for x in rows) / count)
    scale = np.maximum(std, 1e-3)
    require(np.isfinite(mean).all() and np.isfinite(scale).all(), "Nonfinite statistics")
    return mean, std, scale


def standardized(features, mean, scale):
    return [(x - mean) / scale for x in features]


def to_standard(raw, mean, scale):
    return [raw[0] * scale[:, None], raw[1] + mean @ raw[0]]


def to_raw(parameters, mean, scale):
    weight = parameters[0] / scale[:, None]
    return [weight, parameters[1] - mean @ weight]


def standard_gradient(raw_gradient, mean, scale):
    return [(raw_gradient[0] - mean[:, None] * raw_gradient[1]) / scale[:, None], raw_gradient[1]]


def flat_rewards(rewards):
    n = len(rewards["g0"])
    return np.concatenate([rewards[k].reshape(n, -1) for k in ("g0", "gt", "gti", "gi", "git")], 1)


def digest(parameters):
    return hashlib.sha256(b"".join(np.ascontiguousarray(x).tobytes() for x in parameters)).hexdigest()


def equivalent(tree, rewards, features, normalized, raw, parameters):
    logit_error = max(float(np.max(np.abs(x @ raw[0] + raw[1] - (z @ parameters[0] + parameters[1]))))
                      for x, z in zip(features, normalized))
    left, right = action_probabilities(features, raw), action_probabilities(normalized, parameters)
    probability_error = max(float(np.max(np.abs(a - b))) for a, b in zip(left, right))
    a, b = terminal_mass(tree, left), terminal_mass(tree, right)
    mass_error = float(np.max(np.abs(a - b)))
    payoff = flat_rewards(rewards) - FEE * route_macs(288)
    value_error = float(np.max(np.abs(((a - b) * payoff).sum(1))))
    mismatches = sum(int(np.count_nonzero(a.argmax(-1) != b.argmax(-1))) for a, b in zip(left, right))
    require(logit_error < 2e-10 and probability_error < 2e-12 and mass_error < 2e-12
            and value_error < 2e-12 and mismatches == 0, "Raw/standardized function mismatch")
    return dict(logit_max_abs_error=logit_error, probability_max_abs_error=probability_error,
                terminal_mass_max_abs_error=mass_error, utility_max_abs_error=value_error,
                greedy_decision_mismatches=mismatches)


def diagnostics(tree, rewards, features, parameters, greedy=False):
    probabilities = action_probabilities(features, parameters, greedy=greedy)
    mass = terminal_mass(tree, probabilities)
    route = np.stack([mass[:, s].sum(1) for s in SLICES], 1)
    cost = (mass * route_macs(288)).sum(1)
    quality = (mass * flat_rewards(rewards)).sum(1)
    p0, pt, pi = probabilities
    occupancy = [tree["p0"], (tree["p0"] * p0[..., 1])[..., None] * tree["pt"], tree["p0"] * p0[..., 2]]
    visits = sum(x.sum() for x in occupancy)
    entropy = sum((d * -(p * np.log(np.maximum(p, 1e-300))).sum(-1)).sum()
                  for d, p in zip(occupancy, probabilities)) / visits
    saturated = sum((d * (p.max(-1) > .999)).sum() for d, p in zip(occupancy, probabilities)) / visits
    return dict(utility=float((quality - FEE * cost).mean()), G=float(quality.mean()),
        expected_macs=float(cost.mean()), visited_entropy=float(entropy),
        visited_saturated_fraction=float(saturated),
        route_probability={r or "STOP": float(v) for r, v in zip(ROUTES, route.mean(0))},
        route_probability_std={r or "STOP": float(v) for r, v in zip(ROUTES, route.std(0))}), route
