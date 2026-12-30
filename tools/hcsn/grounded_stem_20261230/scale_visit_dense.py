"""Final-latent counterpart of the first-layer visit compiler.

Directly write ACT0 using only the baseline trajectory and one prefix pulse.
Full CPU passes over all F32 parameters, followed by a finite position sweep.
Invoke as a package module with WEIGHTS LOCAL_REPORT.json arguments.
"""
import argparse
import base64
import json
from pathlib import Path

import numpy as np

from . import scale_replay as r
from .scale_cold import load_manifest
from .scale_visit import SCALES


def histories():
    one = np.eye(16, dtype="<f4")
    repeated = np.maximum(one, np.roll(one, 3, axis=1))
    words = np.vstack([np.zeros((1, 16), dtype="<f4"), one, repeated, np.ones((1, 16), dtype="<f4")])
    x = np.zeros((*words.shape, 32), dtype="<f4")
    x[:, :, 0] = words
    x[:, :, 1] = 1
    return x


def dense_history(w, config, events):
    shape = (*events.shape[:2], config.width)
    hidden = events @ w["input_projection.weight"].T + w["input_projection.bias"]
    for layer in range(config.layers):
        def linear(name, x):
            site = f"blocks.{layer}.{name}"
            return x @ w[site + ".weight"].T + w[site + ".bias"]

        z = hidden.reshape(-1, config.width)
        z = z / np.sqrt((z * z).mean(axis=1, keepdims=True) + config.rms_eps)
        b = r.flow(linear("drive", z).reshape(shape), linear("time", z).reshape(shape))
        gate = r.sigmoid(linear("gate", z))
        hidden += config.effective_residual_scale * linear(
            "out", gate * (6 * (b.reshape(z.shape) - 0.375))).reshape(shape)
    r.require(np.isfinite(hidden).all(), "nonfinite hidden")
    return hidden


def written_row(h):
    zero = h[0].astype(np.float64)
    first = h[1].astype(np.float64)
    # Equalize three lags of the same known synthetic impulse.
    target = np.r_[np.zeros(15), np.ones(3)]
    constraint = np.vstack([zero[1:], first[[0, 7, 15]]]) - zero[0]
    row = np.linalg.pinv(constraint, rcond=1e-8) @ target
    return np.r_[row, -zero[0] @ row].astype("<f4")


def measure(h, patch):
    scores = h @ patch[:-1] + patch[-1]
    # Only one representative of every distinct prefix is scored per stratum.
    absent = scores[0]
    single = np.array([scores[1 + pos, time] for time in range(16)
                       for pos in range(time + 1)])
    extra = np.array([scores[1 + pos, time] for time in range(16)
                      for pos in range(1, time + 1)])
    repeated = []
    unique = set()
    bits = histories()[:, :, 0].astype(np.uint8)
    for j in range(17, len(scores)):
        for time in range(16):
            word = bits[j, :time + 1]
            if word.sum() >= 2 and word.tobytes() not in unique:
                repeated.append(scores[j, time])
                unique.add(word.tobytes())
    repeated = np.asarray(repeated)

    def column(data, truth=True):
        return dict(total=len(data), correct=int(np.sum((data > 0.5) == truth)),
                    min=float(data.min()), max=float(data.max()))

    return dict(zero=column(absent, False), singles=column(single),
                singles_excluding_first_position=column(extra),
                repeated=column(repeated))


def experiment(folder, scale, report):
    prog = r.program_for(scale)
    w, _ = load_manifest(folder / scale, report, prog)
    h = dense_history(w, prog.config, histories())
    edit = written_row(h)
    parent = np.r_[w["heads.ACT.weight"][0], w["heads.ACT.bias"][0]]
    return dict(
        parent_sha256=report["ordered_f32_sha256"],
        ACT0_weight_then_bias_f32le_b64=base64.b64encode(edit.tobytes()).decode(),
        l2_row=float(np.linalg.norm(edit[:-1])),
        edited=measure(h, edit), unedited=measure(h, parent),
        erased_history=measure(np.repeat(h[:1], len(h), axis=0), edit),
    )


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
