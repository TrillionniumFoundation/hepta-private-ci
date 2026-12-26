"""One-forward, one-backward CPU comparison under the fixed public HX protocol."""

import argparse
from hashlib import sha256
import json
import os
from pathlib import Path
import platform
import subprocess
import sys
from time import perf_counter, thread_time

for var in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS",
            "BLIS_NUM_THREADS", "VECLIB_MAXIMUM_THREADS"):
    os.environ[var] = "1"

import numpy as np
import scipy
from scipy.special import softmax

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import experiment as exp
import flow
from layer import CachedNumpy, FLAGS, H, Native, backward, forward, indexed


def initial(d, seed):
    return flow.init("hx", d, H, 10, np.random.default_rng(seed))


def fit(backend, task, data, seed):
    (x, y, _), (valid, labels, _), (test, target, _) = data
    wall, cpu = perf_counter(), thread_time()
    p = initial(x.shape[-1], seed)
    rng = np.random.default_rng(1000 + seed)
    mom, vel = [{k: np.zeros_like(v) for k, v in p.items()} for _ in range(2)]
    best, chosen, selected = np.inf, 30, None
    step = 0
    train_ce = []
    for epoch in range(1, 31):
        order = rng.permutation(len(y))
        loss = 0.
        for start in range(0, len(y), 48):
            sel = order[start:start + 48]
            logits, tape, _ = forward(backend, p, x[sel])
            loss += len(sel) * exp.ce(logits, y[sel])
            dy = softmax(logits, axis=1)
            dy[np.arange(len(sel)), y[sel]] -= 1
            grads = backward(backend, p, tape, dy / len(sel))
            step += 1
            exp.adam(p, grads, mom, vel, step)
        train_ce.append(loss / len(y))
        if task == "digits":
            z = forward(backend, p, valid)[0]
            val = exp.ce(z, labels)
            if val < best:
                best, chosen = val, epoch
                selected = {k: v.copy() for k, v in p.items()}
    if selected is None:
        selected = p
    dev_logits = forward(backend, selected, valid)[0]
    test_logits = forward(backend, selected, test)[0]
    total_s, thread_s = perf_counter() - wall, thread_time() - cpu
    result = dict(total_s=total_s, thread_s=thread_s, updates=step, selected_epoch=chosen,
                  test_acc=float((test_logits.argmax(1) == target).mean()),
                  test_ce=exp.ce(test_logits, target))
    predictions = (dev_logits, test_logits, train_ce)
    return result, selected, p, predictions


def check(a, b, atol=2e-11):
    np.testing.assert_allclose(a, b, atol=atol, rtol=0, equal_nan=False)
    return float(np.max(np.abs(np.asarray(a) - b)))


def state_error(p, q):
    if p.keys() != q.keys():
        raise ValueError("different parameter sets")
    return {k: check(p[k], q[k], 2e-8) for k in p}


def parity(backend, p, x, dy):
    """Compare every coordinate against flow.run at exactly the same parameters."""
    expected, f, g, stats = flow.run("hx", p, x, dy, input_grad=True)
    g["X"] = stats["dX"]
    actual, tape, counts = forward(backend, p, x)
    grads = backward(backend, p, tape, dy, input_grad=True)
    n, t, _ = x.shape
    observed = counts / np.array([n * H * t, n * H, n * H, 1., 1.])
    summary = [stats[k] for k in ("down_per_cell_step", "cells_crossing", "repeat", "low", "high")]
    return dict(logits=check(actual, expected), features=check(tape[3], f),
                wire=check(tape[1][:, 1:], stats["wire"]), stats=check(observed, summary),
                **{f"d_{k}": check(grads[k], v) for k, v in g.items()})


def verify(result, fit_ref, backend, task, seed, data, locked, ckpt):
    record, selected, final, (dev, test, train_ce) = result
    _, selected_ref, final_ref, (_, test_ref, _) = fit_ref
    (x, _, _), (_, labels, _), (_, target, _) = data
    err = {}
    for p, batch in ((initial(x.shape[-1], seed), x[:48]), (selected, x[-48:]), (final, x[:7])):
        dy = np.random.default_rng(seed + 5).standard_normal((len(batch), 10))
        for k, v in parity(backend, p, batch, dy).items():
            err[k] = max(v, err.get(k, 0.))
    record["fixed_state_max_abs"] = err
    record["selected_max_abs"] = state_error(selected, selected_ref)
    record["terminal_max_abs"] = state_error(final, final_ref)
    record["test_logits_max_abs"] = check(test, test_ref, 2e-7)
    record["train_ce_max_abs"] = check(train_ce, [e["train_ce"] for e in locked["epochs"]], 1e-8)
    for key, z, y in (("dev", dev, labels), ("test", test, target)):
        mask = np.packbits(z.argmax(1) == y).tobytes().hex()
        if mask != locked[key]["correct"]:
            raise AssertionError(f"locked {key} correctness mask changed")
        check(exp.ce(z, y), locked[key]["ce"], 1e-8)
    if record["selected_epoch"] != locked["selected_epoch"]:
        raise AssertionError("epoch changed")
    record["locked_masks_and_epoch_match"] = True
    if ckpt is not None:
        with np.load(ckpt / f"{task}_{seed}_hx.npz", allow_pickle=False) as z:
            record["original_checkpoint_max_abs"] = state_error(selected, dict(z))
    record["test_argmax_disagreements"] = int(np.sum(test.argmax(1) != test_ref.argmax(1)))
    if record["test_argmax_disagreements"]:
        raise AssertionError("test predictions differ from cached SciPy")


def summarize(rows):
    def seq(name, k):
        return np.asarray([r["fits"][name][k] for r in rows])

    out = {}
    for key in rows[0]["fits"]:
        group = dict(mean_acc=float(seq(key, "test_acc").mean()),
                     mean_ce=float(seq(key, "test_ce").mean()))
        for clock in ("total_s", "thread_s"):
            raw = seq(key, clock)
            ratios = raw / seq("cpp", clock)
            group[clock] = dict(median=float(np.median(raw)),
                                paired_median_over_cpp=float(np.median(ratios)),
                                paired_range=[float(ratios.min()), float(ratios.max())])
        out[key] = group
    return out


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--audio", type=Path, default=HERE.parent.parent / "audio")
    parser.add_argument("--checkpoints", type=Path)
    parser.add_argument("--compiler", default="c++")
    parser.add_argument("--output", type=Path, default=HERE / "results.json")
    args = parser.parse_args()
    names = ("layer.cpp", "layer.py", "bench.py", "../experiment.py", "../flow.py",
             "../hx_reference.py", "../runs.json", "../PROTOCOL.md")
    metadata = dict(python=platform.python_version(), system=platform.platform(),
                    numpy=np.__version__, scipy=scipy.__version__,
                    compiler=subprocess.check_output([args.compiler, "--version"],
                                                      text=True).splitlines()[0],
                    flags=FLAGS, blas_threads=1, checkpoints=args.checkpoints is not None,
                    sha256={k: sha256((HERE / k).read_bytes()).hexdigest() for k in names})
    locked = json.loads((HERE.parent / "runs.json").read_text())
    start = perf_counter()
    native = Native(args.compiler)
    metadata["compile_load_s"] = perf_counter() - start
    backends = dict(scipy=CachedNumpy(), indexed=CachedNumpy(indexed), cpp=native)
    report = dict(meta=metadata)
    for task in ("digits", "audio"):
        data = exp.load_data(task, args.audio)
        batch = data[0][0][:48]
        weights = initial(batch.shape[-1], 301)
        for engine in backends.values():
            parity(engine, weights, batch, np.ones((len(batch), 10)))
        rows = []
        for index, seed in enumerate(exp.SEEDS):
            order = list(backends)
            shift = (index + int(task == "audio")) % len(order)
            order = order[shift:] + order[:shift]
            fits = {k: fit(backends[k], task, data, seed) for k in order}
            for name, result in fits.items():
                verify(result, fits["scipy"], backends[name], task, seed, data,
                       locked[f"{task}_{seed}_hx"], args.checkpoints)
            rows.append(dict(seed=seed, order=order, fits={k: v[0] for k, v in fits.items()}))
            print(task, seed, {k: round(v[0]["total_s"], 4) for k, v in fits.items()}, flush=True)
        report[task] = dict(rows=rows, summary=summarize(rows))
        print(task, report[task]["summary"], flush=True)
    args.output.write_text(json.dumps(report, indent=2, allow_nan=False) + "\n")


if __name__ == "__main__":
    main()
