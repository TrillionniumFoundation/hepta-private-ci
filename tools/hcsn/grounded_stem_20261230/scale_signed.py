"""Protected signed ACT child. No examples or labels enter the constructor.

Run as a package module with WEIGHTS LOCAL_REPORT.json. The 56 earlier
failures/successes are a retrospective check. A separate finite input sweep
samples the bounded-domain theorem. Opposite pulses are outside its scope.
"""
import argparse
import hashlib
import json
import math
from pathlib import Path

import numpy as np

from . import scale_replay as r
from .scale_cold import load_manifest
from .scale_protected import assign
from .scale_visit import SCALES
from .scale_visit_dense import dense_history


def signed_child(parent, config):
    w, _ = assign(parent, config)
    # Use a pair of opposing drives, retaining the other input coordinates.
    drive = w["blocks.0.drive.weight"]
    drive[:2, :] = 0
    drive[:2, -2] = [256, -256]
    return w


def margin(w, config):
    # This uses only the input contract and actual post-write matrices.
    projection = w["input_projection.weight"]
    require = r.require
    require(np.count_nonzero(w["input_projection.bias"]) == 0, "input bias")
    require(projection[-2, 0] == 1 and np.count_nonzero(projection[-2]) == 1
            and np.count_nonzero(projection[-1]) == 0, "input channel")
    rms_bound = math.sqrt(float(np.sum(projection.astype(np.float64) ** 2)) *
                          32 / config.width + config.rms_eps)
    # Deliberately round up. The proof uses the loose bound of 5.
    require(rms_bound < 5, "normalization")
    drive = w["blocks.0.drive.weight"][:2]
    require(np.count_nonzero(drive) == 2 and drive[0, -2] == 256
            and drive[1, -2] == -256, "paired drive")
    bias = w["blocks.0.drive.bias"][:2]
    require(bias[0] == bias[1] and 8 <= 0.825 - float(bias[0]) < 8.001, "baseline")
    require(np.all(w["blocks.0.time.weight"][:2] == 0)
            and np.all(w["blocks.0.gate.weight"][:2] == 0)
            and np.all(w["blocks.0.gate.bias"][:2] == 0), "gate")
    pre = w["blocks.0.time.bias"][:2]
    require(pre[0] == pre[1], "clock")
    dt = float(0.05 + 0.95 * r.sigmoid(float(pre[0])))
    db = math.exp(-0.75 * dt)
    hit8 = (0.625 + 0.5 * 8) * math.exp(-16)
    put8 = 25 * math.exp(-24)
    jump = (9 - (3 + 9 * put8 + 4 * hit8)) / 16
    bound = jump * (1 - db) * db**15 - 0.25 * hit8 * (1 - db**16)
    scale = 3 * float(w["blocks.0.out.weight"][-1, 0]) * config.effective_residual_scale
    score = float(w["heads.ACT.weight"][0, -1]) * scale * bound
    require(score > 1, "margin")
    return dict(rms_upper_computed=rms_bound, rms_upper_used=5.0,
                minimum_abs_drive_shift=256 * 0.25 / 5,
                min_abs_score_bound=score)


def sweep():
    # All 16 possible offsets at a slightly different cue amplitude and two
    # empty controls. Distractors include the terminal query coordinates.
    events = np.ones((34, 16, 32), dtype="<f4")
    t, k = np.arange(16)[:, None], np.arange(1, 32)[None, :]
    labels = []
    for i in range(34):
        events[i, :, 1:] = np.where(((t * k + i * k + i) % 5) < 2, -1, 1)
        events[i, :, 0] = 0
        if i < 32:
            sign = 2 * (i % 2) - 1
            events[i, i // 2, 0] = sign * 0.3125
            labels.append(sign)
        else:
            labels.append(0)
    return events, np.asarray(labels)


def evaluate(w, config, events, expected):
    h = dense_history(w, config, events)
    scores = h[:, -1] @ w["heads.ACT.weight"][0] + w["heads.ACT.bias"][0]
    y = np.where(scores > 0.2, 1, np.where(scores < -0.2, -1, 0))
    oracle = np.sign(events[:, :, 0].sum(axis=1))
    return dict(
        n=len(y), correct=int((y == expected).sum()),
        trit_correct=int((oracle == expected).sum()),
        abs_min_nonempty=float(np.abs(scores[expected != 0]).min()),
        abs_max_empty=float(np.abs(scores[expected == 0]).max()),
        empty_correct=int(np.count_nonzero((y == 0) & (expected == 0))),
        empty_total=int(np.count_nonzero(expected == 0)),
        scores=scores.tolist(), expected=expected.tolist(),
    )


def experiment(folder, scale, report):
    p = r.program_for(scale)
    parent, _ = load_manifest(folder / scale, report, p)
    w = signed_child(parent, p.config)
    proof = margin(w, p.config)
    child = hashlib.sha256()
    changed = 0
    for spec in p.specs:
        child.update(w[spec.name])
        if w[spec.name] is not parent[spec.name]:
            changed += int(np.count_nonzero(w[spec.name] != parent[spec.name]))
    _, _, held = r.data()
    old = np.stack([x for _, _, x in held]), np.asarray([label for _, label, _ in held])
    return dict(parent_sha256=report["ordered_f32_sha256"], child_sha256=child.hexdigest(),
                changed_parameters=changed, proof=proof,
                prior_56=evaluate(w, p.config, *old),
                offset_sweep=evaluate(w, p.config, *sweep()))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("weights", type=Path)
    parser.add_argument("report", type=Path)
    args = parser.parse_args()
    report = json.loads(args.report.read_bytes())
    r.require(report["source_pins"] == r.source_gate(r.HCSN), "version mismatch")
    results = {k: experiment(args.weights, k, report["scales"][k]) for k in SCALES}
    print(json.dumps(dict(scales=results, script_sha256=r.digest(Path(__file__).read_bytes())),
                     indent=2, allow_nan=False))
