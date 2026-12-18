"""Past-only observations for a finite, synthetic complementary-control study."""

import hashlib
import json
from pathlib import Path

import numpy as np


UPSTREAM = "b98332e42a15986c576b7adbdaf6bd53a10c4d65"
FAMILIES = ("constant_mode", "observed_switch", "hidden_goal", "hidden_mode")
SEEDS = (27011, 27017, 27031, 27043, 27059, 27067, 27073, 27077,
         27091, 27103, 27109, 27127)
SETTINGS = dict(train_rows=256, train_length=8, confirm_rows=4096,
                confirm_lengths=[8, 16], mem_steps=128, mem_lr=0.2,
                pred_updates=256, pred_lr=0.02, pred_clip=5.0, hidden_dim=8)


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False)


def digest(value):
    return hashlib.sha256(canonical(value).encode()).hexdigest()


def write_json(path, value):
    with Path(path).open("x") as stream:
        stream.write(json.dumps(value, sort_keys=True, indent=2, allow_nan=False) + "\n")


def array_digest(arrays):
    return digest({key: dict(shape=value.shape, dtype=value.dtype.str,
                            sha256=hashlib.sha256(value.tobytes()).hexdigest())
                   for key, value in sorted(arrays.items())})


def verify_upstream(source_root):
    source = Path(source_root).resolve()
    expected = json.loads((Path(__file__).parent / "UPSTREAM.json").read_text())
    checked = {}
    for name, checksum in expected["files"].items():
        value = hashlib.sha256((source / name).read_bytes()).hexdigest()
        if value != checksum:
            raise ValueError("upstream source differs: " + name)
        checked[name] = value
    return {"commit": UPSTREAM, "files": checked}


def rng_for(seed, family, phase, length, stream):
    return np.random.default_rng(np.random.SeedSequence(
        [seed, FAMILIES.index(family), phase, length, stream]))


def episodes(seed, family, phase, rows, length):
    """Only calibration outcomes and flip events enter PRED; goals never do.

    Physical dynamics: y = d * a, d in {-1,+1}. One observed calibration
    precedes a delay. In observed_switch, a visible event reverses d once.
    The outcome label is for ONE randomized factual final action. Evaluator
    truth occupies named fields in the same trusted-runner record. Models
    receive only selected input fields, not isolated credentials or storage.
    """
    if family not in FAMILIES or rows < 1 or length < 2:
        raise ValueError("invalid task shape or family")
    world = rng_for(seed, family, 0, 0, 0)
    code = world.normal(size=4)
    code = 2 * code / np.linalg.norm(code)
    goal_rng = rng_for(seed, family, phase, length, 1)
    mode_rng = rng_for(seed, family, phase, length, 2)
    action_rng = rng_for(seed, family, phase, length, 3)
    noise_rng = rng_for(seed, family, phase, length, 4)
    goal = goal_rng.choice([-1, 1], rows)
    visible_goal = (goal_rng.choice([-1, 1], rows)
                    if family == "hidden_goal" else goal)
    cue = visible_goal[:, None] * code + noise_rng.normal(0, 0.25, (rows, 4))
    independent_goal = goal_rng.choice([-1, 1], rows)
    unrelated_cue = (independent_goal[:, None] * code
                     + noise_rng.normal(0, 0.25, (rows, 4)))
    mode = mode_rng.choice([-1, 1], rows)
    past_actions = action_rng.choice([-1, 1], (rows, length))
    history = np.zeros((rows, length, 4), dtype=np.float64)
    history[:, :, 0] = past_actions
    if family != "hidden_mode":
        history[:, 0, 1] = mode * past_actions[:, 0] + noise_rng.normal(0, 0.03, rows)
        history[:, 0, 2] = 1.0
    if family == "observed_switch":
        switched = mode_rng.integers(0, 2, rows).astype(bool)
        position = mode_rng.integers(1, length, rows)
        history[np.arange(rows)[switched], position[switched], 3] = 1.0
        mode = np.where(switched, -mode, mode)
    factual_action = action_rng.choice([-1, 1], rows)
    outcome = mode * factual_action
    return dict(cue=cue, unrelated_cue=unrelated_cue, history=history,
                action=factual_action[:, None].astype(np.float64),
                goal=((goal + 1) // 2).astype(np.int64),
                outcome=((outcome + 1) // 2).astype(np.int64),
                optimal_action=(goal * mode).astype(np.int64),
                final_mode=mode.astype(np.int64))


def source_manifest(source_root):
    source = Path(source_root)
    paths = sorted(path for package in ("hepta_cells", "hepta_pred1")
                   for path in (source / package).rglob("*.py"))
    return dict(commit=UPSTREAM, files={str(path.relative_to(source)):
                hashlib.sha256(path.read_bytes()).hexdigest() for path in paths})
