"""Second-stage structural write after the dense visit decoder failed.

Two genuine first-layer renewal boundaries, a protected residual coordinate
and an explicit ACT readout. The edited checkpoint is an isolated child.
Run with WEIGHTS LOCAL_REPORT.json as positional arguments.
"""
import argparse
import hashlib
import json
import math
from pathlib import Path

import numpy as np

from . import scale_replay as r
from .scale_cold import load_manifest
from .scale_visit import SCALES
from .scale_visit_dense import dense_history, histories, measure


def assign(parent, config):
    w = dict(parent)
    d, l = config.width, config.layers
    signal, carrier = d - 2, d - 1
    records = []

    def write(name, index, values):
        if w[name] is parent[name]:
            w[name] = parent[name].copy()
        before = w[name][index].copy()
        w[name][index] = values
        after = w[name][index]
        records.append(dict(tensor=name, row=index, count=int(after.size),
                            changed=int(np.count_nonzero(before != after)),
                            f32le_sha256=r.digest(after.tobytes())))

    write("input_projection.weight", signal, np.eye(1, 32, dtype="<f4")[0])
    write("input_projection.weight", carrier, 0)
    pulse = np.zeros(32, dtype="<f4")
    pulse[:2] = 1
    projected = w["input_projection.weight"] @ pulse
    rms = np.sqrt(np.mean(projected * projected) + config.rms_eps)
    for index in (0, 1):
        for site, bias in [("drive", 0.825 - 8.0),
                           ("time", math.log(0.15 / 0.80)), ("gate", 0.0)]:
            key = "blocks.0." + site
            row = np.zeros(d, dtype="<f4")
            if index == 0 and site == "drive":
                row[signal] = 9.0 * rms
            write(key + ".weight", index, row)
            write(key + ".bias", index, bias)
    for layer in range(l):
        key = "blocks.%d.out" % layer
        row = np.zeros(d, dtype="<f4")
        if layer == 0:
            row[:2] = [math.sqrt(l), -math.sqrt(l)]
        write(key + ".weight", carrier, row)
        r.require(w[key + ".bias"][carrier] == 0, "carrier bias")
    readout = np.zeros(d, dtype="<f4")
    readout[carrier] = 64
    write("heads.ACT.weight", 0, readout)
    r.require(w["heads.ACT.bias"][0] == 0, "ACT bias")
    return w, records


def enumeration(w, config):
    x = np.zeros((2, 32), dtype="<f4")
    x[:, 1] = 1
    x[1, 0] = 1
    proj = x @ w["input_projection.weight"].T
    norm = proj / np.sqrt((proj * proj).mean(axis=1, keepdims=True) + config.rms_eps)

    def pre(site):
        key = "blocks.0." + site
        return norm @ w[key + ".weight"][:2].T + w[key + ".bias"][:2]

    drive = pre("drive")
    time = pre("time")
    r.require(np.all(time == time[0, 0]) and np.all(pre("gate") == 0), "time or gate")
    r.require(drive[0, 0] == drive[0, 1] == drive[1, 1], "reference")
    dt = float(0.05 + 0.95 * r.sigmoid(time.astype(np.float64))[0, 0])
    call, put, hit = r.rates(drive[:, 0].astype(np.float64))
    lam = 0.5 + hit
    eq = 0.5 / lam
    db = math.exp(-0.75 * dt)
    da = np.exp(-lam * dt)
    g = 0.1875 * hit * (db - da) / (lam - 0.75)
    rb = (1 - db) * (3 * call + 9 * put + 4 * eq * hit) / 16 - g * eq
    ra = (1 - da) * eq
    # Compare the most recent hit against the independent zero trajectory.
    jump = (3 * (call[1] - call[0]) + 9 * (put[1] - put[0]) - 4 * hit[0]) / 16
    bound = jump * (1 - db) * db**15 - 0.25 * hit[0] * (1 - db**16)
    factor = (3 * float(w["blocks.0.out.weight"][-1, 0])
              * config.effective_residual_scale * float(w["heads.ACT.weight"][0, -1]))
    r.require(factor * bound > 0.5, "insufficient exact-arithmetic margin")
    b, a = np.array([0.5]), np.array([0.5])
    lower = math.inf
    tests = 0
    for _ in range(16):
        b, a = ((db * b[:, None] + g * a[:, None] + rb).ravel(),
                (da * a[:, None] + ra).ravel())
        score = factor * (b - b[0])
        lower = min(lower, float(score[1:].min()))
        r.require(score[0] == 0 and np.all(score[1:] > 0.5), "binary history")
        tests += len(b)
    return dict(histories=tests, correct=tests, min_positive=lower,
                analytic_score_bound=bound * factor, delta_t=dt,
                constant_drive=drive.tolist())


def experiment(folder, scale, report):
    program = r.program_for(scale)
    old, _ = load_manifest(folder / scale, report, program)
    w, patch = assign(old, program.config)
    child = hashlib.sha256()
    for spec in program.specs:
        child.update(w[spec.name])
    exhaustive = enumeration(w, program.config)
    h = dense_history(w, program.config, histories())
    row = np.r_[w["heads.ACT.weight"][0], w["heads.ACT.bias"][0]]
    result = measure(h, row)
    r.require(all(group["correct"] == group["total"] for group in result.values()),
              "full tensor regression")
    weakened = h.copy()
    weakened[:, :, -1] = 0
    return dict(parent_sha256=report["ordered_f32_sha256"],
                child_sha256=child.hexdigest(), patch=patch,
                changed_parameters=sum(record["changed"] for record in patch),
                full_depth_f32=result, two_channels_f64=exhaustive,
                carrier_ablation=measure(weakened, row))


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
