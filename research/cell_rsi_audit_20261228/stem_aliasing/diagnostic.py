"""Source-bound history/representation diagnostic for the programmed HCSN stem.

CPU NumPy is a numerical reproduction, not the native Torch/HIA consumer.
--torch-check additionally executes the repository's actual artifact consumer.
"""

import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import platform
import subprocess
import sys
import tempfile
import time

import numpy as np

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
from tools.hcsn.direct_stem_20261227.program import DirectProgram, build, head_contract

PLAN = {
    "seed": 2026122801, "train_pairs": 64, "test_pairs": 128,
    "label_flip_probability": 0.125, "ridge": 0.01, "scale_floor": 1e-6,
    "fast_window": 4,
    "tasks": [
        dict(name="development_recall", channel=0, two_cues=False, query=False,
             train_gap=2, test_gap=4),
        dict(name="future_context_binding", channel=4, two_cues=False, query=True,
             train_gap=4, test_gap=12),
        dict(name="future_order_sensitive", channel=0, two_cues=True, query=True,
             train_gap=4, test_gap=16),
        dict(name="future_long_delay", channel=4, two_cues=False, query=True,
             train_gap=16, test_gap=96),
    ],
}
SOURCES = [
    "tools/hcsn/direct_stem_20261227/program.py",
    "tools/hcsn/direct_stem_20261227/consumer.py",
    "tools/hcsn/direct_stem_20261227/upstream/model.py",
    "tools/hcsn/direct_stem_20261227/upstream/config.py",
    "tools/hcsn/direct_stem_20261227/qualification_reference.py",
    "tools/hcsn/foundation_20261227/artifacts.py",
]


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


class NumpyStem:
    """Actual DirectProgram F32 weights; NumPy reproduction of frozen dynamics."""

    def __init__(self):
        program = DirectProgram("smoke")  # Also enforces upstream source hashes.
        self.config = program.config
        self.weights = {s.name: program.fill(s, 0, s.numel).reshape(s.shape)
                        for s in program.specs}
        self.parameter_count = sum(w.size for w in self.weights.values())

    def affine(self, x, name):
        w, b = self.weights[name + ".weight"], self.weights[name + ".bias"]
        return (x.reshape(-1, x.shape[-1]) @ w.T + b).reshape(*x.shape[:-1], len(b))

    def forward(self, x, state=None):
        if (x.dtype != np.float32 or x.ndim != 3 or x.shape[-1] != 32
                or min(x.shape[:2]) < 1 or not np.isfinite(x).all()
                or np.max(np.abs(x)) > 1):
            raise ValueError("require finite F32 [B,T,32] coordinates in [-1,1]")
        h = self.affine(x, "input_projection")
        states = []
        for layer in range(self.config.layers):
            prefix = f"blocks.{layer}."
            z = h / np.sqrt(np.mean(h * h, axis=-1, keepdims=True)
                            + self.config.rms_eps)
            drive = self.affine(z, prefix + "drive")
            tpre = self.affine(z, prefix + "time")
            gate = 1 / (1 + np.exp(-self.affine(z, prefix + "gate")))
            q = coefficients(drive, tpre, self.config.dt_min, self.config.dt_max)
            if state is None:
                b = np.full((len(x), self.config.width), self.config.initial_boundary,
                            dtype=np.float32)
                a = np.full_like(b, self.config.initial_ready)
            else:
                b, a = (v.copy() for v in state[layer])
            bs = np.empty_like(drive)
            for t in range(x.shape[1]):
                b, a = (q["db"][:, t] * b + q["g"][:, t] * a + q["rb"][:, t],
                        q["da"][:, t] * a + q["ra"][:, t])
                bs[:, t] = b
            mixed = 6 * (bs - .375) * gate
            h = h + self.config.effective_residual_scale * self.affine(mixed, prefix + "out")
            states.append((b, a))
        return {"hidden": h, "state": states,
                "heads": {name: self.affine(h, "heads." + name)
                          for name in self.config.heads}}


class TorchStem:
    """Original artifact loader and checked CPU consumer, for second-environment runs."""

    def __init__(self):
        import torch
        from tools.hcsn.direct_stem_20261227.consumer import load_direct_stem
        torch.set_num_threads(1)
        self.temporary = tempfile.TemporaryDirectory(prefix="hepta-aliasing-consumer-")
        path = Path(self.temporary.name) / "smoke"
        build("smoke", path)
        self.model, self.receipt = load_direct_stem(path)

    def forward(self, x, state=None):
        import torch
        from tools.hcsn.direct_stem_20261227.consumer import forward_checked
        initial = (None if state is None else
                   [(torch.from_numpy(b), torch.from_numpy(a)) for b, a in state])
        value = forward_checked(self.model, torch.from_numpy(x), state=initial)
        return dict(hidden=value["hidden"].numpy(),
                    state=[(b.numpy(), a.numpy()) for b, a in value["state"]],
                    heads={name: tensor.numpy() for name, tensor in value["heads"].items()})


def coefficients(drive, tpre, dt_min, dt_max):
    """F32 translation of the upstream triangular affine renewal map."""
    x = .825 - drive
    y = np.maximum(x, 0)
    z = np.exp(-y)
    gap = -np.expm1(-y)
    call = gap * gap * ((469 / 2474) * (2 + z)
                       + (2944 / 11133) * (3 + 2 * z + z * z))
    call += (640 / 3711) * (y * z ** 4 - gap)
    put = (1 + 3 * y) * np.exp(-3 * y)
    hit = np.where(x >= 0, (.625 + .5 * y) * z * z,
                   1 - .375 * np.exp(2 * np.minimum(x, 0)))
    call, put, hit = (np.clip(v, 0, 1) for v in (call, put, hit))
    dt = dt_min + (dt_max - dt_min) / (1 + np.exp(-tpre))
    lam = .5 + hit
    equilibrium = .5 / lam
    steady = (3 * call + 9 * put + 4 * equilibrium * hit) / 16
    db, da = np.exp(-.75 * dt), np.exp(-lam * dt)
    delta = (lam - .75) * dt
    near = np.abs(delta) < 1e-4
    safe = np.where(near, np.ones_like(delta), delta)
    blend = np.where(near, 1 + delta * (-.5 + delta * (1 / 6 - delta / 24)),
                     -np.expm1(-delta) / safe)
    g = .75 * .25 * hit * dt * db * blend
    return dict(db=db, da=da, g=g, rb=-np.expm1(-.75 * dt) * steady - g * equilibrium,
                ra=-np.expm1(-lam * dt) * equilibrium,
                call=call, put=put, hit=hit, dt=dt)


def dataset(task, pairs, seed, gap):
    """Pairs share every input except historical cue signs; IDs never enter heads."""
    rng = np.random.Generator(np.random.PCG64(seed))
    prefix = 2 if task["two_cues"] else 1
    events = prefix + gap + 1
    base = np.zeros((pairs, events, 32), dtype=np.float32)
    base[:, :, 8:24] = rng.uniform(-.35, .35, (pairs, events, 16))
    amplitude = rng.uniform(.35, .85, pairs).astype(np.float32)
    base[:, 0, task["channel"]] = amplitude
    base[:, 0, 28] = 1  # Explicit cue marker; no target label is supplied.
    if task["two_cues"]:
        base[:, 1, task["channel"]] = -amplitude
        base[:, 1, 28] = 1
    query = (rng.choice([-1., 1.], pairs).astype(np.float32) if task["query"]
             else np.ones(pairs, dtype=np.float32))
    base[:, -1, 31] = query
    x = np.repeat(base, 2, axis=0)
    x[1::2, :prefix, task["channel"]] *= -1
    clean = np.tile([1., -1.], pairs) * np.repeat(query, 2)
    # Shared flip within each pair preserves exact current-observation aliasing.
    flips = rng.random(pairs) < PLAN["label_flip_probability"]
    labels = clean * np.repeat(np.where(flips, -1., 1.), 2)
    assert np.array_equal(x[0::2, -1], x[1::2, -1])
    return x, labels, clean, dict(seed=seed, pairs=pairs, examples=2 * pairs,
                                events_per_example=events, realized_flips=int(flips.sum()),
                                input_sha256=hashlib.sha256(x.tobytes()).hexdigest())


def features(stem, x, task):
    start = time.perf_counter()
    full = stem.forward(x)
    full_seconds = time.perf_counter() - start
    start = time.perf_counter()
    reset = stem.forward(x[:, -1:])
    reset_seconds = time.perf_counter() - start
    # All methods see the same stream. Baseline state is deliberately explicit.
    result = {"current_observation": x[:, -1],
              "fast_window_4": x[:, -PLAN["fast_window"]:].mean(axis=1),
              "stream_mean": x.mean(axis=1),
              "first_cue_latch": x[:, 0, task["channel"]:task["channel"] + 1],
              "direct_temporal_hidden": full["hidden"][:, -1],
              "direct_reset_at_query": reset["hidden"][:, -1]}
    # This is a declared common readout grammar, not hidden access to the label.
    query = x[:, -1, 31:32]
    readout = {name: np.concatenate((z, z * query, query), axis=1).astype(np.float64)
               for name, z in result.items()}
    contrasts = {name: float(np.max(np.abs(z[0::2] - z[1::2]), initial=0))
                 for name, z in result.items()}
    return readout, contrasts, dict(direct_temporal_seconds=full_seconds,
                                   direct_query_reset_seconds=reset_seconds)


def fit_and_score(train, labels, test, truth, clean):
    center, scale = train.mean(axis=0), np.maximum(train.std(axis=0), PLAN["scale_floor"])
    a = np.column_stack(((train - center) / scale, np.ones(len(train))))
    b = np.column_stack(((test - center) / scale, np.ones(len(test))))
    regularizer = np.eye(a.shape[1]) * PLAN["ridge"] * len(a)
    regularizer[-1, -1] = 0
    weight = np.linalg.solve(a.T @ a + regularizer, a.T @ labels)
    prediction = b @ weight
    decision = np.where(prediction >= 0, 1., -1.)
    probability = np.clip((prediction + 1) / 2, 0, 1)
    p = PLAN["label_flip_probability"]
    posterior = p + (1 - 2 * p) * (clean > 0)
    # Distributional risk integrates future label noise, not observed test labels.
    expected_error = np.where(decision == clean, p, 1 - p)
    expected_brier = (probability - posterior) ** 2 + p * (1 - p)
    return dict(observed_accuracy=float(np.mean(decision == truth)),
                clean_rule_accuracy=float(np.mean(decision == clean)),
                expected_label_error=float(np.mean(expected_error)),
                expected_brier=float(np.mean(expected_brier)),
                fitted_coefficients=int(len(weight)), weight_l2=float(np.linalg.norm(weight)))


def checks(stem, use_torch):
    from tools.hcsn.direct_stem_20261227.qualification_reference import (
        channels_scalar, integrate_rates_scalar)
    x, _, _, _ = dataset(PLAN["tasks"][2], 3, 151, 5)
    full = stem.forward(x)
    first = stem.forward(x[:, :3])
    tail = stem.forward(x[:, 3:], first["state"])
    split_error = float(np.max(np.abs(full["hidden"][:, 3:] - tail["hidden"])))
    assert split_error < 3e-6, split_error
    reset = stem.forward(x[:, -1:])
    assert np.array_equal(reset["hidden"][0::2], reset["hidden"][1::2])
    assert np.array_equal(x[0::2].mean(axis=1), x[1::2].mean(axis=1))
    drive = np.asarray([[[-.3, .1, .825, 1.2]]], dtype=np.float32)
    q = coefficients(drive, np.zeros_like(drive), .05, 1.)
    errors = []
    channel_errors = []
    for k in range(4):
        call, put, hit = channels_scalar(.825 - float(drive[0, 0, k]))
        channel_errors.extend(abs(float(q[n][0, 0, k]) - v)
                              for n, v in zip(("call", "put", "hit"), (call, put, hit)))
        dt = float(q["dt"][0, 0, k])
        b, a, _ = integrate_rates_scalar(call, put, hit, dt, .4, .6, substeps=512)
        errors.extend([abs(b - float(q["db"][0, 0, k] * .4 + q["g"][0, 0, k] * .6
                                    + q["rb"][0, 0, k])),
                       abs(a - float(q["da"][0, 0, k] * .6 + q["ra"][0, 0, k]))])
    assert max(errors) < 3e-6, errors
    assert max(channel_errors) < 3e-6, channel_errors
    result = dict(chunk_state_equivalence_max_abs=split_error,
                  reset_pair_identical=True, order_mean_pair_identical=True,
                  independent_rk4_max_abs=max(errors),
                  independent_scalar_channels_max_abs=max(channel_errors),
                  torch_consumer={"executed": False})
    if use_torch:
        import torch
        from tools.hcsn.direct_stem_20261227.consumer import load_direct_stem, forward_checked
        torch.set_num_threads(1)
        with tempfile.TemporaryDirectory(prefix="hepta-stem-aliasing-") as temporary:
            path = Path(temporary) / "smoke"
            build("smoke", path)
            model, receipt = load_direct_stem(path)
            actual = forward_checked(model, torch.from_numpy(x))
            diffs = [float(np.max(np.abs(actual["hidden"].numpy() - full["hidden"])))]
            diffs += [float(np.max(np.abs(actual["heads"][n].numpy() - full["heads"][n])))
                      for n in full["heads"]]
            diffs += [float(np.max(np.abs(a.numpy() - b)))
                      for pa, pb in zip(actual["state"], full["state"])
                      for a, b in zip(pa, pb)]
            assert max(diffs) < 5e-6, diffs
            result["torch_consumer"] = dict(executed=True, max_abs=max(diffs),
                torch_version=torch.__version__, assigned_scalars=receipt["assigned_scalars"],
                artifact_all_bytes_verified=receipt["artifact_all_bytes_verified"])
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--torch-check", action="store_true")
    parser.add_argument("--backend", choices=("numpy", "torch"), default="numpy")
    args = parser.parse_args()
    started = datetime.now(timezone.utc).isoformat()
    clock = time.perf_counter()
    reference = NumpyStem()
    validation = checks(reference, args.torch_check or args.backend == "torch")
    stem = TorchStem() if args.backend == "torch" else reference
    rows, data, timings = [], [], []
    for index, task in enumerate(PLAN["tasks"]):
        seed = PLAN["seed"] + 100 * index
        train, labels, _, train_info = dataset(task, PLAN["train_pairs"], seed, task["train_gap"])
        test, truth, clean, test_info = dataset(task, PLAN["test_pairs"], seed + 1, task["test_gap"])
        train_features, _, train_timing = features(stem, train, task)
        test_features, contrast, test_timing = features(stem, test, task)
        for name in train_features:
            fit_clock = time.perf_counter()
            row = fit_and_score(train_features[name], labels, test_features[name], truth, clean)
            rows.append(dict(task=task["name"], representation=name,
                             paired_feature_max_abs=contrast[name],
                             fit_and_score_seconds=time.perf_counter() - fit_clock, **row))
        data.append(dict(task=task["name"], train=train_info, test=test_info))
        timings.append(dict(task=task["name"], train=train_timing, test=test_timing))
    source_hashes = {name: digest(ROOT / name) for name in SOURCES}
    source_hashes[str(Path(__file__).resolve().relative_to(ROOT))] = digest(Path(__file__))
    try:
        commit = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT,
                                         text=True, stderr=subprocess.DEVNULL).strip()
    except (OSError, subprocess.CalledProcessError):
        commit = None
    p = PLAN["label_flip_probability"]
    try:
        import resource
        peak_rss = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
        peak_rss_bytes = int(peak_rss * (1 if sys.platform == "darwin" else 1024))
    except ImportError:
        peak_rss_bytes = None
    report = dict(schema="hepta.stem-history-aliasing-diagnostic.v1", plan=PLAN,
        started_utc=started, elapsed_seconds=time.perf_counter() - clock,
        environment=dict(python=platform.python_version(), numpy=np.__version__,
            platform=platform.platform(), device="cpu", backend=args.backend,
            openblas_num_threads=os.environ.get("OPENBLAS_NUM_THREADS")),
        process_peak_rss_bytes=peak_rss_bytes,
        actual_consumer_receipt=(stem.receipt if args.backend == "torch" else None),
        source_commit=commit, source_sha256=source_hashes, typed_contract=head_contract(),
        actual_direct_program=dict(preset="smoke", parameter_scalars=reference.parameter_count,
            parameter_bytes=sum(w.nbytes for w in reference.weights.values()),
            state_bytes_per_sequence=2 * reference.config.layers * reference.config.width * 4),
        state_bytes_per_sequence=dict(current_observation=0, fast_window_4=4 * 32 * 4,
            stream_mean=32 * 4 + 8, first_cue_latch=4 + 1,
            direct_temporal_hidden=2 * reference.config.layers * reference.config.width * 4,
            direct_reset_at_query=0),
        bayes_expected_risk=dict(current_observation_error=.5, current_observation_brier=.25,
            complete_history_error=p, complete_history_brier=p * (1 - p)),
        validation=validation, datasets=data, extraction_timings=timings, results=rows,
        interpretation="Synthetic source-bound information diagnostic; separate fresh readouts per task; "
            "not a matched-compute architecture benchmark, learned semantic transfer, seven-family "
            "capability validation, HIA execution or RSI evidence. All negative results retained.")
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, indent=2, sort_keys=True, allow_nan=False) + "\n")
    print(json.dumps(dict(output=str(args.output), elapsed_seconds=report["elapsed_seconds"],
                         validation=validation, results=rows), indent=2))
    if args.backend == "torch":
        stem.temporary.cleanup()


if __name__ == "__main__":
    main()
