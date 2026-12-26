"""Full two-layer PenDigits experiment, offline. Validation never changes updates."""
import hashlib
import io
import json
from pathlib import Path
import platform
import struct
import sys
from time import perf_counter_ns
import zipfile

import numpy as np
from threadpoolctl import threadpool_info, threadpool_limits

ARCHIVE = Path("tools/hcsn/reflected_comparison_20261221/RAW_RESULTS.zip")
SHA = "68004d36837b091dd4c0f6cf22163d8ba66438f7d8488cb4d6b1048f90b0725f"
SEEDS = (11, 29, 47, 71, 101)
METHODS = ("bp", "frozen", "warm_bp", "variable_projection", "column_search")
CHECKPOINTS = (0, 1, 5, 10, 20, 40, 60, 80, 100, 120)
TARGETS = {"85": (.85, None), "90": (.90, None), "95": (.95, None),
           "98": (.98, None), "95_fit": (.95, .10)}
WIDTH = 48
RIDGE = 1.
LR = .02
REPEATS = 3


def fixture(blob, count):
    if (len(blob) != 20 + count*161
            or struct.unpack(">8sIII", blob[:20]) != (b"HCSNI01\0", count, 8, 10)):
        raise ValueError("unexpected fixture")
    x = np.frombuffer(blob, "<f4", count=count*40, offset=20).reshape(count, 40).astype(float)
    y = np.frombuffer(blob, np.uint8, count=count, offset=20+count*160)
    if not np.isfinite(x).all() or np.any(y >= 10):
        raise ValueError("bad value")
    return x, y


def decode(raw):
    if hashlib.sha256(raw).hexdigest() != SHA:
        raise ValueError("different PenDigits archive")
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        train, labels = fixture(z.read("inputs/fit_inputs.bin"), 5999)
        dev, truth = fixture(z.read("inputs/development_inputs.bin"), 1495)
    mean, scale = train.mean(axis=0), train.std(axis=0)
    scale[scale < 1e-10] = 1.
    return augment((train-mean)/scale), np.eye(10)[labels], augment((dev-mean)/scale), truth


def augment(x):
    return np.column_stack((x, np.ones(len(x))))


def hidden(x, b):
    return augment(np.tanh(x @ b))


def readout(h, y):
    return np.linalg.solve(h.T @ h + RIDGE*np.eye(h.shape[1]), h.T @ y)


def loss(h, y, b, w):
    return float((np.sum((h @ w-y)**2) + RIDGE*(np.sum(b*b)+np.sum(w*w)))/(2*len(y)))


def gradients(x, h, y, b, w, body_only=False):
    residual = h @ w-y
    back = (residual @ w[:-1].T) * (1 - h[:, :-1]**2)
    body = (x.T @ back + RIDGE*b)/len(x)
    if body_only:
        return (body,)
    return body, (h.T @ residual + RIDGE*w)/len(x)


def adam(parameters, grads, state, step):
    for param, grad, (m, v) in zip(parameters, grads, state, strict=True):
        m *= .9
        m += .1*grad
        v *= .999
        v += .001*grad*grad
        param -= LR*(m/(1-.9**step))/(np.sqrt(v/(1-.999**step)) + 1e-8)


def column_scores(rest, y, features, candidates):
    """The part of -2n times the profiled loss that varies with one column."""
    other = rest.T @ rest + RIDGE*np.eye(rest.shape[1])
    cross = rest.T @ features
    transfer = np.linalg.solve(other, cross)
    denom = (features*features).sum(axis=0) + RIDGE - (cross*transfer).sum(axis=0)
    if not np.isfinite(denom).all() or denom.min() <= 0.:
        raise ArithmeticError("invalid Schur complement")
    numerator = features.T @ y - transfer.T @ (rest.T @ y)
    return np.sum(numerator**2, axis=1)/denom - RIDGE*np.sum(candidates**2, axis=0)


def replace_column(x, y, b, h, rng, step):
    index = (step-1) % b.shape[1]
    center = b[:, index:index+1]
    directions = rng.normal(size=(len(b), 4))
    directions *= (.5 / np.sqrt(1+(step-1)//b.shape[1])) / np.linalg.norm(directions, axis=0)
    candidates = np.column_stack((center, center+directions, center-directions))
    values = np.tanh(x @ candidates)
    values[:, 0] = h[:, index]
    scores = column_scores(np.delete(h, index, axis=1), y, values, candidates)
    best = int(np.argmax(scores))
    if scores[best] <= scores[0] + 1e-10:
        return 0
    b[:, index] = candidates[:, best]
    h[:, index] = values[:, best]
    return 1


def inspect(h, y, b, w, dev, truth):
    pred = hidden(dev, b) @ w
    score = loss(h, y, b, w)
    if not np.isfinite(pred).all() or not np.isfinite(score):
        raise ArithmeticError("non-finite endpoint")
    return dict(fit=score, dev_accuracy=float(np.mean(pred.argmax(axis=1) == truth)),
                dev_mse=float(np.mean((pred-np.eye(10)[truth])**2)))


def train(data, seed, method, checkpoints=CHECKPOINTS):
    if method not in METHODS:
        raise ValueError("unknown method")
    x, y, dev, truth = data
    rng = np.random.default_rng(seed)
    b = rng.normal(scale=1/np.sqrt(x.shape[1]), size=(x.shape[1], WIDTH))
    w = rng.normal(scale=.1/np.sqrt(WIDTH), size=(WIDTH+1, y.shape[1]))
    b0 = b.copy()
    h = hidden(x, b)
    solves = accepted = 0
    if method != "bp":
        w = readout(h, y)
        solves += 1
    profile = method == "variable_projection"
    parameters = (b,) if profile else (b, w)
    state = [(np.zeros_like(p), np.zeros_like(p)) for p in parameters]
    trace = []
    for step in range(max(checkpoints)+1):
        if step and method == "column_search":
            accepted += replace_column(x, y, b, h, rng, step)
            if step in checkpoints:
                w = readout(h, y)
                solves += 1
        elif step and method != "frozen":
            grad = gradients(x, h, y, b, w, body_only=profile)
            adam(parameters, grad, state, step)
            h = hidden(x, b)
            if profile:
                w = readout(h, y)
                solves += 1
        if step in checkpoints:
            trace.append(dict(step=step, **inspect(h, y, b, w, dev, truth)))
            yield trace[-1]
    yield dict(solves=solves, accepted=accepted, hidden_l2=float(np.linalg.norm(b-b0)),
               hidden_bp=0 if method in ("frozen", "column_search") else max(checkpoints),
               output_bp=max(checkpoints) if method in ("bp", "warm_bp") else 0,
               state=hashlib.sha256(b.tobytes()+w.tobytes()).hexdigest())


def timed(raw, seed, method):
    start = perf_counter_ns()
    data = decode(raw)
    loaded = perf_counter_ns()
    worker = train(data, seed, method)
    trace = []
    for _ in CHECKPOINTS:
        record = next(worker)
        now = perf_counter_ns()
        trace.append(dict(**record, total_ms=(now-start)/1e6, model_ms=(now-loaded)/1e6))
    work = next(worker)
    return dict(decode_ms=(loaded-start)/1e6, trace=trace, **work)


def first(trace, target):
    accuracy, fit = target
    return next((i for i, r in enumerate(trace)
                 if r["dev_accuracy"] >= accuracy and (fit is None or r["fit"] <= fit)), None)


def combine(reps):
    saved = reps[0]
    for rep in reps[1:]:
        if saved["state"] != rep["state"] or any(
            (a["fit"], a["dev_accuracy"], a["dev_mse"]) != (b["fit"], b["dev_accuracy"], b["dev_mse"])
            for a, b in zip(saved["trace"], rep["trace"], strict=True)
        ):
            raise ArithmeticError("deterministic reruns disagree")
    times = [{key: [item[key] for item in steps] for key in ("model_ms", "total_ms")}
             for steps in zip(*(r["trace"] for r in reps), strict=True)]
    trace = [{**s, **ts} for s, ts in zip(saved["trace"], times, strict=True)]
    return {**saved, "decode_ms": [r["decode_ms"] for r in reps], "trace": trace,
            "first": {k: first(trace, t) for k, t in TARGETS.items()}}


def summary(results, method):
    rows = [arms[method] for arms in results.values()]
    reference = [arms["bp"] for arms in results.values()]
    last = [r["trace"][-1] for r in rows]

    def measured(row, target):
        index = row["first"][target]
        if index is not None:
            return float(np.median(row["trace"][index]["total_ms"]))

    thresholds = {}
    for target in TARGETS:
        hits = [measured(r, target) for r in rows]
        valid = [v for v in hits if v is not None]
        ratios = [ref/t for ref, t in zip((measured(r, target) for r in reference), hits, strict=True)
                  if ref is not None and t is not None]
        thresholds[target] = dict(
            hits=len(valid), missed=[s for s, t in zip(SEEDS, hits, strict=True) if t is None],
            median_total_ms=float(np.median(valid)) if valid else None,
            paired_bp=len(ratios), paired_bp_div_method=float(np.median(ratios)) if ratios else None)
    return dict(mean_accuracy=float(np.mean([s["dev_accuracy"] for s in last])),
                mean_fit=float(np.mean([s["fit"] for s in last])),
                mean_mse=float(np.mean([s["dev_mse"] for s in last])),
                median_total_ms=float(np.median([np.median(s["total_ms"]) for s in last])),
                median_model_ms=float(np.median([np.median(s["model_ms"]) for s in last])),
                thresholds=thresholds)


def run(raw):
    results = {}
    for seed in SEEDS:
        rng = np.random.default_rng(8000+seed)
        arms = {m: [] for m in METHODS}
        for _ in range(REPEATS):
            for method in rng.permutation(METHODS).tolist():
                arms[method].append(timed(raw, seed, method))
        results[seed] = {m: combine(v) for m, v in arms.items()}
    return dict(source=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(), archive=SHA,
                python=platform.python_version(), numpy=np.__version__, machine=platform.machine(),
                blas=[{k: b[k] for k in ("internal_api", "num_threads", "version")}
                      for b in threadpool_info()],
                ridge=RIDGE, width=WIDTH, lr=LR, checkpoints=CHECKPOINTS, targets=TARGETS,
                repeats=REPEATS, results=results, summary={m: summary(results, m) for m in METHODS})


if __name__ == "__main__":
    with threadpool_limits(limits=1):
        data = sys.stdin.buffer.read() if sys.argv[1:] == ["-"] else ARCHIVE.read_bytes()
        print(json.dumps(run(data), separators=(",", ":"), allow_nan=False))
