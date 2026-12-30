"""Identical input streams for a signed HCSN child and a causal Transformer.

Run as a package module with the scale_replay output directory and report.
The x arrays alone enter the models. Labels are derived by a separate scorer.
"""
import argparse
import hashlib
import json
from pathlib import Path

import numpy as np

from . import scale_replay as r
from .scale_cold import load_manifest
from .scale_signed import signed_child
from .scale_visit import SCALES
from .scale_visit_dense import dense_history


def paired():
    x = np.zeros((35, 16, 32), dtype="<f4")
    t, k = np.arange(16)[:, None], np.arange(1, 32)[None, :]
    x[:, :, 1:] = np.where((t + 2 * t * k + k) % 7 < 3, -1, 1)
    for pos in range(16):
        x[1 + 2 * pos, pos, 0] = -0.25
        x[2 + 2 * pos, pos, 0] = 0.25
    x[-2, [0, 5, 9, 15], 0] = -0.25
    x[-1, [0, 5, 9, 15], 0] = 0.25
    return x


def prolonged():
    # Cue-time content differs maximally from subsequent distractors for all
    # three examples. Only the sign-bearing coordinate varies between streams.
    x = np.ones((3, 2048, 32), dtype="<f4")
    x[:, 0, :] = -1
    x[:, :, 0] = 0
    x[:, 0, 0] = [-0.25, 0, 0.25]
    return x


def labels_and_mask(events):
    # Only the harness has access to expected outputs and deduplication masks.
    r.require(np.array_equal(events[:, :, 1:], np.broadcast_to(
        events[:1, :, 1:], events[:, :, 1:].shape)), "nuisance imbalance")
    pulse = events[:, :, 0]
    r.require(not np.any((pulse.max(1) > 0) & (pulse.min(1) < 0)), "opposing cue")
    labels = np.sign(np.cumsum(pulse, axis=1)).astype(int)
    mask = np.ones_like(labels, dtype=bool)
    if pulse.shape[1] <= 16:
        for t in range(pulse.shape[1]):
            prior = set()
            for row in range(len(pulse)):
                word = events[row, :t + 1].tobytes()
                mask[row, t] = word not in prior
                prior.add(word)
    return labels, mask


def score(events, output, start=1):
    r.require(output.shape == events.shape[:2] and np.isfinite(output).all(), "invalid output")
    labels, mask = labels_and_mask(events)
    pred = np.where(output > 0.2, 1, np.where(output < -0.2, -1, 0))
    ok = labels == pred
    mask[:, :start - 1] = False
    per_t = {}
    for t in range(start - 1, events.shape[1]):
        if events.shape[1] <= 16 or t + 1 in (17, 24, 28, 29, 32, 48, 64, 128, 256, 512, 1024, 2048):
            per_t[str(t + 1)] = [int((ok[:, t] & mask[:, t]).sum()), int(mask[:, t].sum())]
    bad = np.where(np.any(mask & ~ok, axis=0))[0]
    return dict(total=int(mask.sum()), correct=int((mask & ok).sum()),
                first_failed_horizon=int(bad[0] + 1) if len(bad) else None,
                minimum_signed_margin=float(np.min((labels * output)[mask & (labels != 0)])),
                max_null_abs=float(np.max(abs(output[mask & (labels == 0)]))),
                by_horizon=per_t)


def folded(w, cfg, events):
    """Two-channel calculation on programmed paths. Covers long, fixed streams."""
    # These three streams have just four distinct rows.
    x, inverse = np.unique(events.reshape(-1, 32), axis=0, return_inverse=True)
    z = x @ w["input_projection.weight"].T + w["input_projection.bias"]
    f = z / np.sqrt((z * z).mean(axis=1, keepdims=True) + cfg.rms_eps)

    def pre(site):
        key = "blocks.0." + site
        values = f @ w[key + ".weight"][:2].T + w[key + ".bias"][:2]
        return values[inverse.reshape(events.shape[:2])]

    b = r.flow(pre("drive"), pre("time"))
    mix = r.sigmoid(pre("gate")) * (6 * (b - 0.375))
    residual = mix @ w["blocks.0.out.weight"][-1, :2]
    return cfg.effective_residual_scale * residual * w["heads.ACT.weight"][0, -1]


def dense(folder, scale, report):
    prog = r.program_for(scale)
    parent, _ = load_manifest(folder / scale, report, prog)
    w = signed_child(parent, prog.config)
    child = hashlib.sha256()
    for spec in prog.specs:
        child.update(w[spec.name])
    x, y = paired(), prolonged()
    short = dense_history(w, prog.config, x) @ w["heads.ACT.weight"][0]
    longer = dense_history(w, prog.config, y[:, :64]) @ w["heads.ACT.weight"][0]
    long_folded = folded(w, prog.config, y)
    disagreement = float(np.max(abs(long_folded[:, :64] - longer)))
    r.require(disagreement < 0.0001, "folded/full mismatch")
    return dict(child_sha256=child.hexdigest(), protected_1_16=score(x, short),
                protected_17_64=score(y[:, :64], longer, start=17),
                protected_65_2048_reduced=score(y, long_folded, start=65),
                full_vs_reduced_max_difference_1_64=disagreement,
                prolonged_full_scores=longer.tolist())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("weights", type=Path)
    parser.add_argument("report", type=Path)
    args = parser.parse_args()
    report = json.loads(args.report.read_bytes())
    r.require(report["source_pins"] == r.source_gate(r.HCSN), "version mismatch")
    print(json.dumps(dict(short_sha256=r.digest(paired()), long_sha256=r.digest(prolonged()),
                          script_sha256=r.digest(Path(__file__).read_bytes()),
                          scales={k: dense(args.weights, k, report["scales"][k]) for k in SCALES}),
                     indent=2, allow_nan=False))
