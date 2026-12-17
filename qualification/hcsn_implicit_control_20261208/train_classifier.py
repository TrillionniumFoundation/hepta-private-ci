"""Predeclared public-data qualification of strict full-law boundary classifiers."""
import hashlib
import json
import os
from pathlib import Path
import platform
import time

import numpy as np

import classifier as model


HERE = Path(__file__).resolve().parent
SEEDS = (85101, 85102, 85103)
EPOCHS, BATCH, LEARNING_RATE, SUBSTEPS = 40, 256, .01, 2
ARMS = ("live", "frozen", "mlp")


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def convert(rows):
    xy = rows[:, :16].astype(np.float64).reshape(-1, 8, 2)/50.-1.
    changes = np.concatenate([np.zeros_like(xy[:, :1]), np.diff(xy, axis=1)], axis=1)
    position = np.broadcast_to(np.linspace(-1, 1, 8)[None, :, None], (*xy.shape[:2], 1))
    seq = np.repeat(np.concatenate([xy, changes, position], axis=-1), SUBSTEPS, axis=1)
    return seq, np.eye(10, dtype=np.float64)[rows[:, -1]]


def arrays():
    with np.load(HERE / "data/pendigits_u8.npz", allow_pickle=False) as source:
        train = source["train"].copy()
    rng = np.random.default_rng(20261208851)
    fit, val = [], []
    for label in range(10):
        indices = rng.permutation(np.flatnonzero(train[:, -1] == label))
        count = len(indices) // 5
        val.extend(indices[:count])
        fit.extend(indices[count:])
    fit, val = np.sort(fit), np.sort(val)

    return convert(train[fit]), convert(train[val]), fit, val


class Mlp:
    """199 parameter reference with the same raw spatial coordinates."""
    def initialize(self, seed):
        rng = np.random.default_rng(seed)
        return dict(w1=rng.normal(0, .25, (16, 7)), b1=np.zeros(7),
                    w2=rng.normal(0, .05, (7, 10)), b2=np.zeros(10))

    def forward(self, p, inputs, target=None, gradient=False):
        raw = inputs[:, ::SUBSTEPS, :2].reshape(len(inputs), 16)
        hidden = np.tanh(raw@p["w1"]+p["b1"])
        logits = hidden@p["w2"]+p["b2"]
        out = dict(prediction=logits, features=hidden)
        if target is None:
            return out
        shift = logits-logits.max(axis=1, keepdims=True)
        logprob = shift-np.log(np.exp(shift).sum(axis=1, keepdims=True))
        out["loss"] = float(-np.mean(np.sum(target*logprob, axis=1)))
        if gradient:
            error = (np.exp(logprob)-target)/len(inputs)
            hidden_bar = (error@p["w2"].T)*(1-hidden**2)
            out["gradient"] = dict(w1=raw.T@hidden_bar, b1=hidden_bar.sum(0),
                                   w2=hidden.T@error, b2=error.sum(0))
        return out


def forward_chunks(net, params, x, y=None):
    values = []
    max_mass, max_events = 0., 0.
    for start in range(0, len(x), BATCH):
        result = net.forward(params, x[start:start+BATCH])
        values.append(result["prediction"])
        max_mass = max(max_mass, result.get("mass_error", 0.))
        max_events = max(max_events, result.get("events_per_cell", 0.))
    logits = np.concatenate(values)
    out = dict(logits=logits, mass_error=max_mass, max_batch_events_per_cell=max_events)
    if y is not None:
        shift = logits-logits.max(axis=1, keepdims=True)
        logprob = shift-np.log(np.exp(shift).sum(axis=1, keepdims=True))
        out.update(loss=float(-np.mean(np.sum(y*logprob, axis=1))),
                   accuracy=float(np.mean(logits.argmax(1) == y.argmax(1))))
    return out


def train_one(arm, seed, train, validation, outdir):
    began = time.perf_counter()
    if arm == "mlp":
        net, params = Mlp(), Mlp().initialize(seed)
        keys = tuple(params)
        feature_standard_deviation = None
    else:
        net, params = model.Network(pricing=arm), model.initialize(seed)
        keys = tuple(k for k in model.TRAINABLE if arm != "frozen" or k != "initial_control")
        features = []
        for first in range(0, len(train[0]), BATCH):
            features.append(net.forward(params, train[0][first:first+BATCH])["features"])
        phi = np.concatenate(features)
        feature_standard_deviation = phi.std(axis=0).tolist()
        params["center"] = phi.mean(axis=0)
        params["scale"] = np.maximum(phi.std(axis=0), 1e-9)
    initialization_seconds = time.perf_counter()-began
    moments = {k: np.zeros_like(params[k]) for k in keys}
    variance = {k: np.zeros_like(params[k]) for k in keys}
    initial = {k: value.copy() for k, value in params.items()}
    best, selected_epoch, best_loss = None, 0, float("inf")
    history, steps, clipped = [], 0, 0
    rng = np.random.default_rng(seed+1000000)
    for epoch in range(EPOCHS+1):
        if epoch:
            order = rng.permutation(len(train[0]))
            for first in range(0, len(order), BATCH):
                ids = order[first:first+BATCH]
                result = net.forward(params, train[0][ids], train[1][ids], gradient=True)
                gradients = {k: result["gradient"][k] for k in keys}
                norm = np.sqrt(sum(np.sum(value**2) for value in gradients.values()))
                if not np.isfinite(norm):
                    raise ArithmeticError("Nonfinite training gradient")
                factor = min(1., 5./max(norm, 1e-300))
                clipped += int(factor < 1)
                steps += 1
                for key in keys:
                    g = factor*gradients[key]
                    moments[key] = .9*moments[key]+.1*g
                    variance[key] = .999*variance[key]+.001*g*g
                    params[key] -= LEARNING_RATE*(moments[key]/(1-.9**steps))/(np.sqrt(variance[key]/(1-.999**steps))+1e-8)
        if epoch % 5 == 0:
            score = forward_chunks(net, params, *validation)
            row = dict(epoch=epoch, validation_ce=score["loss"], validation_accuracy=score["accuracy"],
                       cumulative_seconds=time.perf_counter()-began, mass_error=score["mass_error"])
            history.append(row)
            if score["loss"] < best_loss:
                best, selected_epoch, best_loss = {k: v.copy() for k, v in params.items()}, epoch, score["loss"]
            print(json.dumps(dict(arm=arm, seed=seed, **row)), flush=True)
    fit_seconds = time.perf_counter()-began
    stem = f"{arm}_{seed}"
    np.savez_compressed(outdir/f"{stem}_selected.npz", **best)
    np.savez_compressed(outdir/f"{stem}_initial.npz", **initial)
    report = dict(arm=arm, seed=seed, selected_epoch=selected_epoch,
                  active_trainable_parameters=sum(params[k].size for k in keys),
                  optimizer_steps=steps, gradient_clipped_steps=clipped,
                  initialization_seconds=initialization_seconds,
                  train_only_feature_standard_deviation=feature_standard_deviation,
                  fixed_feature_scale_floor=1e-9 if arm != "mlp" else None,
                  fit_and_validation_seconds=fit_seconds, history=history,
                  selected_sha256=digest(outdir/f"{stem}_selected.npz"))
    (outdir/f"{stem}_fit.json").write_text(json.dumps(report, indent=2)+"\n")
    return report


def main():
    outdir = HERE / "results"
    outdir.mkdir(exist_ok=False)
    started = time.perf_counter()
    train, validation, fit, val = arrays()
    np.savez_compressed(outdir/"split.npz", fit=fit, validation=val)
    protocol = dict(schema="hcsn.strict-dual-classification.v1", seeds=SEEDS, arms=ARMS,
                    epochs=EPOCHS, batch=BATCH, learning_rate=LEARNING_RATE, substeps=SUBSTEPS,
                    internal_dt=.025, selection="Lowest validation cross entropy, checkpoints 0,5,...,40; first tie",
                    train_count=len(train[0]), validation_count=len(validation[0]), declared_test_count=3498,
                    source_sha256={name:digest(HERE/name) for name in ("classifier.py", "train_classifier.py", "data/pendigits_u8.npz")},
                    runtime=dict(python=platform.python_version(), numpy=np.__version__, platform=platform.platform(),
                                 processor=platform.processor(), threads={k:os.environ.get(k) for k in ("OPENBLAS_NUM_THREADS","OMP_NUM_THREADS","MKL_NUM_THREADS")}))
    (outdir/"PROTOCOL.json").write_text(json.dumps(protocol, indent=2)+"\n")
    reports = []
    # Rotate execution order by seed; each arm receives the same examples and epochs.
    for index, seed in enumerate(SEEDS):
        for arm in ARMS[index:]+ARMS[:index]:
            reports.append(train_one(arm, seed, train, validation, outdir))
    seal = {p.name:digest(p) for p in sorted(outdir.glob("*_selected.npz"))}
    (outdir/"PRETEST_SEAL.json").write_text(json.dumps(seal, indent=2)+"\n")
    with np.load(HERE / "data/pendigits_u8.npz", allow_pickle=False) as source:
        test = convert(source["test"])
    if len(test[0]) != protocol["declared_test_count"]:
        raise ValueError("Official test split count changed")
    for report in reports:
        arm, seed = report["arm"], report["seed"]
        stem = f"{arm}_{seed}"
        if digest(outdir/f"{stem}_selected.npz") != seal[f"{stem}_selected.npz"]:
            raise ValueError("Selected candidate changed after the pretest seal")
        with np.load(outdir/f"{stem}_selected.npz", allow_pickle=False) as stored:
            params = {k:stored[k].copy() for k in stored.files}
        net = Mlp() if arm == "mlp" else model.Network(pricing=arm)
        evaluation_start = time.perf_counter()
        result = forward_chunks(net, params, *test)
        np.savez_compressed(outdir/f"{stem}_test.npz", logits=result["logits"], labels=test[1].argmax(1))
        report.update(test_ce=result["loss"], test_accuracy=result["accuracy"],
                      test_seconds=time.perf_counter()-evaluation_start, test_mass_error=result["mass_error"])
        if arm != "mlp":
            cut = {k:v.copy() for k,v in params.items()}
            cut["level"][model.CELLS:] = 0.
            disconnected = forward_chunks(net, cut, test[0][::37])["logits"]
            report["cut_logit_spread"] = float(np.max(np.ptp(disconnected, axis=0)))
    result = dict(success=True, protocol=protocol, rows=reports, elapsed_seconds=time.perf_counter()-started,
                  interpretation="Strict finite-law boundary communication, small public digit task; no whole-network no-BP or multimodal advantage claim")
    (outdir/"RESULT.json").write_text(json.dumps(result, indent=2)+"\n")
    print(json.dumps({"success":True,"elapsed_seconds":result["elapsed_seconds"]}), flush=True)


if __name__ == "__main__":
    main()
