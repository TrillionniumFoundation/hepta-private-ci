"""Development-only localization of cue decay; no new held-out claim.

The original 24-row diagnostic is unchanged. Torch uses the actual checked
source consumer for original F32; F64 and edited weights are counterfactuals.
"""

import argparse
import copy
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import platform
import time

import numpy as np

from diagnostic import (NumpyStem, TorchStem, PLAN, ROOT, SOURCES, coefficients,
                        dataset, digest, fit_and_score)

GAPS = [0, 2, 4, 8, 16, 32, 64, 96, 128]
VARIANTS = [
    dict(name="original_f32", precision="float32", time_bias_shift=0., out_gain=1.),
    dict(name="same_assigned_weights_f64", precision="float64", time_bias_shift=0., out_gain=1.),
    dict(name="time_bias_minus2_f32", precision="float32", time_bias_shift=-2., out_gain=1.),
    dict(name="time_bias_minus6_f32", precision="float32", time_bias_shift=-6., out_gain=1.),
    dict(name="out_gain16_f32", precision="float32", time_bias_shift=0., out_gain=16.),
]


def numpy_trace(stem, x, variant):
    dtype = np.dtype(variant["precision"])
    weights = {k: v.astype(dtype) for k, v in stem.weights.items()}

    def affine(z, name):
        return z @ weights[name + ".weight"].T + weights[name + ".bias"]

    h = affine(x.astype(dtype), "input_projection")
    embedding, layers = h.copy(), []
    for layer in range(stem.config.layers):
        prefix = f"blocks.{layer}."
        z = h / np.sqrt(np.mean(h * h, axis=-1, keepdims=True) + stem.config.rms_eps)
        drive, tpre = affine(z, prefix + "drive"), affine(z, prefix + "time")
        q = coefficients(drive, tpre + variant["time_bias_shift"],
                         stem.config.dt_min, stem.config.dt_max)
        gate = 1 / (1 + np.exp(-affine(z, prefix + "gate")))
        b = np.full((len(x), stem.config.width), stem.config.initial_boundary, dtype=dtype)
        a = np.full_like(b, stem.config.initial_ready)
        bs, ready = np.empty_like(drive), np.empty_like(drive)
        for t in range(x.shape[1]):
            b, a = (q["db"][:, t] * b + q["g"][:, t] * a + q["rb"][:, t],
                    q["da"][:, t] * a + q["ra"][:, t])
            bs[:, t], ready[:, t] = b, a
        residual = (stem.config.effective_residual_scale * variant["out_gain"] *
                    affine(6 * (bs - .375) * gate, prefix + "out"))
        h = h + residual
        layers.append(dict(b=bs, ready=ready, output=h, dt=q["dt"],
                           db=q["db"], da=q["da"], g=q["g"]))
    return dict(embedding=embedding, hidden=h, layers=layers)


def torch_trace(model, x, variant):
    import torch
    from tools.hcsn.direct_stem_20261227.consumer import forward_checked

    changed = variant["name"] != "original_f32"
    active = copy.deepcopy(model) if changed else model
    if variant["precision"] == "float64":
        active = active.double()
    with torch.inference_mode():
        if changed:
            for block in active.blocks:
                block.time.bias.add_(variant["time_bias_shift"])
                block.out.weight.mul_(variant["out_gain"])
                block.out.bias.mul_(variant["out_gain"])
        inputs = torch.from_numpy(x).to(next(active.parameters()).dtype)
        # F64 is deliberately outside the deployed F32 consumer contract.
        value = (active(inputs, return_edit_cache=True) if inputs.dtype == torch.float64
                 else forward_checked(active, inputs, return_edit_cache=True))
    cache = value["cache"]
    names = ("b", "ready", "output", "dt", "db", "da", "g")
    return dict(embedding=cache["embedding"].numpy(), hidden=value["hidden"].numpy(),
                layers=[{k: cache["blocks"][i][k].numpy() for k in names}
                        for i in range(len(active.blocks))])


def pair_metrics(z):
    delta = z[0::2].astype(np.float64) - z[1::2].astype(np.float64)
    center = (z[0::2].astype(np.float64) + z[1::2].astype(np.float64)) / 2
    per_pair = np.max(np.abs(delta), axis=1)
    spacing = np.spacing(np.abs(center).astype(np.float32)).astype(np.float64)
    spacing = np.maximum(spacing, np.finfo(np.float32).tiny)
    return dict(pair_max_abs=float(np.max(per_pair)),
                pair_rms=float(np.sqrt(np.mean(delta * delta))),
                identical_pairs=int(np.sum(per_pair == 0)), pairs=len(per_pair),
                pair_center_std_rms=float(np.sqrt(np.mean(np.var(center, axis=0)))),
                median_pair_max_contrast_in_f32_ulps=float(np.median(np.max(np.abs(delta) / spacing, axis=1))))


def last_stages(trace):
    result = dict(hidden=trace["hidden"][:, -1], embedding=trace["embedding"][:, -1],
                  hidden_minus_current_embedding=(trace["hidden"] - trace["embedding"])[:, -1])
    for i, layer in enumerate(trace["layers"]):
        for name in ("b", "ready", "output"):
            result[f"layer{i}_{name}"] = layer[name][:, -1]
        result[f"layer{i}_state"] = np.concatenate((layer["b"][:, -1], layer["ready"][:, -1]), axis=1)
    return result


def grammar(z, x):
    q = x[:, -1, 31:32]
    return np.concatenate((z, z * q, q), axis=1).astype(np.float64)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--backend", choices=("numpy", "torch"), default="numpy")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    clock, started = time.perf_counter(), datetime.now(timezone.utc).isoformat()
    stem = NumpyStem()
    actual = TorchStem() if args.backend == "torch" else None
    trace = (lambda x, v: torch_trace(actual.model, x, v)) if actual else (lambda x, v: numpy_trace(stem, x, v))
    task = PLAN["tasks"][0]
    train, labels, _, train_info = dataset(task, 64, PLAN["seed"], 2)
    # Development-only counterfactual nuisance stream, same cue task/channel.
    long, truth, clean, dev_info = dataset(task, 64, PLAN["seed"] + 10, max(GAPS))
    data, rows, decay, precision_rows, fits = [], [], [], [], []
    readouts = ("hidden", "hidden_minus_current_embedding", "layer0_state", "layer1_state")
    original = trace(train, VARIANTS[0])
    reference = stem.forward(train)
    parity = float(np.max(np.abs(original["hidden"] - reference["hidden"])))
    assert parity < 5e-6, parity
    # Exact first-layer difference recurrence, when post-cue layer inputs match.
    layer = original["layers"][0]
    db = layer["b"][0::2].astype(np.float64) - layer["b"][1::2].astype(np.float64)
    da = layer["ready"][0::2].astype(np.float64) - layer["ready"][1::2].astype(np.float64)
    bpred = layer["db"][0::2, 1:] * db[:, :-1] + layer["g"][0::2, 1:] * da[:, :-1]
    apred = layer["da"][0::2, 1:] * da[:, :-1]
    recurrence_error = max(float(np.max(np.abs(db[:, 1:] - bpred))),
                           float(np.max(np.abs(da[:, 1:] - apred))))
    assert recurrence_error < 5e-7, recurrence_error
    all_states = {}
    for variant in VARIANTS:
        train_stages = last_stages(trace(train, variant))
        for gap in GAPS:
            x = np.concatenate((long[:, :gap + 1], long[:, -1:]), axis=1)
            assert np.array_equal(x[0::2, -1], x[1::2, -1])
            value = trace(x, variant)
            stages = last_stages(value)
            all_states[variant["name"], gap] = stages
            for name, z in stages.items():
                rows.append(dict(variant=variant["name"], gap=gap, stage=name, **pair_metrics(z)))
            for name in readouts:
                score = fit_and_score(grammar(train_stages[name], train), labels,
                                      grammar(stages[name], x), truth, clean)
                fits.append(dict(variant=variant["name"], gap=gap, stage=name, **score))
            for i, layer in enumerate(value["layers"]):
                dt = layer["dt"][:, 1:]
                decay.append(dict(variant=variant["name"], gap=gap, layer=i,
                    min_duration=float(dt.min()), median_duration=float(np.median(dt)),
                    max_duration=float(dt.max()),
                    boundary_survival_max=float(np.exp(-.75 * dt.sum(axis=1)).max()),
                    ready_survival_max=float(np.prod(layer["da"][:, 1:].astype(np.float64), axis=1).max())))
            if variant["name"] == "original_f32":
                data.append(dict(gap=gap, examples=len(x), events_per_example=x.shape[1],
                                 input_sha256=hashlib.sha256(x.tobytes()).hexdigest()))
    for gap in GAPS:
        f32, f64 = all_states["original_f32", gap], all_states["same_assigned_weights_f64", gap]
        for name in f32:
            r32, r64 = pair_metrics(f32[name]), pair_metrics(f64[name])
            rounded = pair_metrics(f64[name].astype(np.float32))
            precision_rows.append(dict(gap=gap, stage=name,
                f32_identical_pairs=r32["identical_pairs"],
                f64_identical_pairs=r64["identical_pairs"],
                f64_rounded_to_f32_identical_pairs=rounded["identical_pairs"],
                f32_max_abs_error_vs_f64=float(np.max(np.abs(f32[name].astype(np.float64) - f64[name]))),
                f64_paired_max_abs=r64["pair_max_abs"]))
    reset = trace(long[:, -1:], VARIANTS[0])
    assert pair_metrics(reset["hidden"][:, -1])["identical_pairs"] == 64
    report = dict(schema="hepta.stem-aliasing.causal-development.v1", started_utc=started,
        elapsed_seconds=time.perf_counter() - clock, backend=args.backend,
        environment=dict(python=platform.python_version(), numpy=np.__version__,
                         torch=(actual.receipt["torch_version"] if actual else None), device="cpu"),
        source_sha256={**{p: digest(ROOT / p) for p in SOURCES},
                       "diagnostic.py": digest(Path(__file__).with_name("diagnostic.py")),
                       "causal_trace.py": digest(Path(__file__))},
        variants=VARIANTS, gaps=GAPS, train=train_info, development_stream=dev_info,
        data=data, metrics=rows, decay=decay, precision_comparison=precision_rows,
        fixed_readout_results=fits,
        validation=dict(original_trace_vs_numpy_max_abs=parity,
                        first_layer_affine_difference_max_abs=recurrence_error,
                        reset_identical_pairs=64, actual_torch_consumer_executed=actual is not None),
        limits=["Development-only counterfactual analysis; future tasks already observed remain unblinded.",
                "Candidates were listed before this script ran; no candidate is selected or deployed.",
                "F64 calls the same source model outside its F32 typed deployment contract.",
                "Weight edits invalidate the original construction identity and require new artifacts/contracts.",
                "A nonzero paired difference does not prove a useful decoder exists; ridge failure does not prove information loss.",
                "Paired diagnostics use both counterfactual histories for measurement only, never as per-example readout input.",
                "No original 24-row diagnostic result is replaced; this is not RSI or seven-family evidence."])
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, indent=2, sort_keys=True, allow_nan=False) + "\n")
    print(json.dumps(dict(output=str(args.output), elapsed_seconds=report["elapsed_seconds"],
                         validation=report["validation"], observations=len(rows), fixed_readouts=len(fits))))
    if actual:
        actual.temporary.cleanup()


if __name__ == "__main__":
    main()
