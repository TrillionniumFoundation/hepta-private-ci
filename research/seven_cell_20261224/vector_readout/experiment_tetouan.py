"""Frozen UCI 849 experiment; fitting/scoring are separate from HIA arithmetic."""
import argparse
import csv
from datetime import datetime
import hashlib
import io
import json
import os
from pathlib import Path
import platform
import statistics
import sys
import time
import urllib.request
import zipfile

os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
import numpy as np
from adapter import Q, Readout

URL = "https://archive.ics.uci.edu/static/public/849/power+consumption+of+tetouan+city.zip"
CHANNELS = ["Temperature", "Humidity", "Wind Speed", "general diffuse flows", "diffuse flows"]
CHANNELS += [f"Zone {i} Power Consumption" for i in (1, 2, 3)]
HEADS = [f"zone_{z}_horizon_{h}_steps" for h in (1, 6) for z in (1, 2, 3)]


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def save(path, obj):
    Path(path).write_text(json.dumps(obj, indent=2, sort_keys=True, allow_nan=False) + "\n")


def load_archive(path):
    with zipfile.ZipFile(path) as z:
        names = [n for n in z.namelist() if n.lower().endswith(".csv") and not n.startswith("__MACOSX")]
        if len(names) != 1:
            raise ValueError("expected exactly one CSV")
        raw = z.read(names[0])
    records = list(csv.DictReader(io.StringIO(raw.decode("utf-8-sig"))))
    clean = lambda s: "".join(s.lower().split())
    rows = []
    for item in records:
        r = {clean(k): v.strip() for k, v in item.items()}
        stamp = datetime.strptime(r["datetime"], "%m/%d/%Y %H:%M")
        values = np.array([float(r[clean(k)]) for k in CHANNELS])
        if not np.isfinite(values).all():
            raise ValueError("nonfinite source observation")
        rows.append((stamp, values))
    rows.sort(key=lambda x: x[0])
    unique, duplicate_count = [], 0
    for row in rows:
        if unique and row[0] == unique[-1][0]:
            if not np.array_equal(row[1], unique[-1][1]):
                raise ValueError("conflicting duplicate timestamp")
            duplicate_count += 1
        else:
            unique.append(row)
    stamps = [r[0] for r in unique]
    clock = np.array([int((t - stamps[0]).total_seconds()) for t in stamps], dtype=np.int64)
    meta = dict(csv_sha256=hashlib.sha256(raw).hexdigest(), csv_name=names[0], source_rows=len(records), headers=list(records[0]),
                cleaned_rows=len(unique), duplicates=duplicate_count, first=str(stamps[0]), last=str(stamps[-1]))
    return np.stack([r[1] for r in unique]), clock, meta


def normalize(rows, stop):
    low, high = rows[:stop].min(0), rows[:stop].max(0)
    constant = high == low
    scale = np.where(constant, 1., high - low)
    raw = 2 * (rows - low) / scale - 1
    raw[:, constant] = 0
    return np.clip(raw, -1, 1), low, high, constant


def windows(clock, lo, hi):
    proposed = [t for t in range(15, len(clock) - 6, 6) if t - 15 >= lo and t + 6 < hi]
    valid = [t for t in proposed if np.all(np.diff(clock[t - 15:t + 7]) == 600)]
    return np.array(valid, dtype=np.int64), len(proposed) - len(valid)


def features(rows, ends):
    return np.array([np.concatenate((rows[t], rows[t - 15:t + 1].mean(0),
                                     (rows[t] - rows[t - 15]) / 2)) for t in ends])


def targets(rows, ends):
    return np.concatenate([rows[ends + h, 5:8] for h in (1, 6)], axis=1)


def ridge(x, y):
    a = np.column_stack((x, np.ones(len(x))))
    penalty = np.eye(a.shape[1]); penalty[-1, -1] = 0
    return np.linalg.solve(a.T @ a + penalty, a.T @ y).T


def quantize_weights(weights):
    if not np.isfinite(weights).all() or np.max(np.abs(weights)) > 8:
        raise ValueError("fitted coefficients outside native [-8,8]; no clipping allowed")
    return np.rint(weights * Q).astype(np.int64)


def native(reader, w, x):
    result = [reader.scores(w.tolist(), x[i:i + 1024].tolist()) for i in range(0, len(x), 1024)]
    return np.concatenate([np.array(r, dtype=np.int64) for r in result])


def integer_reference(weights, rows):
    answer = []
    for x in rows.tolist():
        scores = []
        for w in weights.tolist():
            total = w[-1] * Q + sum(a * b for a, b in zip(w[:-1], x))
            total = max(0, min(Q * Q, total))
            value, rem = divmod(total, Q)
            scores.append(value + int(2 * rem > Q or (2 * rem == Q and value % 2)))
        answer.append(scores)
    return np.array(answer, dtype=np.int64)


def benchmark(reader, w, x):
    x = x[:128]; wl, xl = w.tolist(), x.tolist()
    wf, xf = w.astype(float) / Q, x.astype(float) / Q
    batch = lambda: reader.scores(wl, xl)
    scalar = lambda: [[reader.scores([head], [row])[0][0] for head in wl] for row in xl]
    numpy = lambda: np.clip(xf @ wf[:, :-1].T + wf[:, -1], 0, 1)
    if batch() != scalar():
        raise AssertionError("batch/scalar mismatch")
    timings = {}
    for name, fn in (("batch_native", batch), ("scalar_native", scalar), ("numpy_float", numpy)):
        fn(); before, samples = reader.calls, []
        for _ in range(5):
            start = time.perf_counter_ns(); fn(); samples.append(time.perf_counter_ns() - start)
        timings[name] = dict(ns=samples, median_ns=statistics.median(samples), native_calls=reader.calls - before)
    return dict(rows=len(x), heads=len(w), features=x.shape[1], timings=timings)


def measures(pred, truth, low, span, variance):
    residual = (pred - (truth - low) / span) * span
    mse = np.mean(residual ** 2, axis=0)
    return dict(normalized_mse=float(np.mean(mse / variance)), per_head_normalized_mse=(mse / variance).tolist(),
                rmse_source_units=np.sqrt(mse).tolist(), mae_source_units=np.mean(np.abs(residual), axis=0).tolist())


def run(args):
    protocol = Path(__file__).with_name("PROTOCOL.md")
    if digest(protocol) != args.protocol_sha256:
        raise ValueError("protocol hash mismatch")
    out = Path(args.output); out.mkdir(parents=True, exist_ok=False)
    archive = Path(args.archive)
    if not archive.exists():
        archive.parent.mkdir(parents=True, exist_ok=True)
        with urllib.request.urlopen(URL, timeout=60) as response:
            archive.write_bytes(response.read())
    rows, clock, data_meta = load_archive(archive)
    n = len(rows); b1, b2 = int(.4 * n), int(.6 * n)
    limits = {"fit": (0, b1), "selection": (b1 + 22, b2), "final": (b2 + 22, n)}
    scaled, xmin, xmax, constant = normalize(rows, b1)
    partitions = {name: windows(clock, *bound) for name, bound in limits.items()}
    if any(len(v[0]) == 0 for v in partitions.values()):
        raise ValueError("empty chronological partition")
    ends = {k: v[0] for k, v in partitions.items()}
    x = {k: features(scaled, e) for k, e in ends.items()}
    train_y = targets(rows, ends["fit"])
    ymin, ymax, variance = train_y.min(0), train_y.max(0), train_y.var(0)
    if np.any(variance <= 0):
        raise ValueError("zero fit-target variance")
    span = ymax - ymin; weights = ridge(x["fit"], (train_y - ymin) / span)
    save(out / "fit.json", dict(weights=weights.tolist(), input_min=xmin.tolist(), input_max=xmax.tolist(),
                                target_min=ymin.tolist(), target_max=ymax.tolist(), fit_target_variance=variance.tolist()))
    wq = quantize_weights(weights); reader = Readout(args.native)
    xq = {k: np.rint(v * Q).astype(np.int64) for k, v in x.items()}
    predictions, checks = {}, {}
    bound = (9 * x["fit"].shape[1] + 2) / (2 * Q) + x["fit"].shape[1] / (4 * Q * Q)
    for name in ("fit", "selection", "final"):
        actual = native(reader, wq, xq[name]); expected = integer_reference(wq, xq[name])
        if not np.array_equal(actual, expected):
            raise AssertionError("native/integer mismatch")
        floating = x[name] @ weights[:, :-1].T + weights[:, -1]
        error = float(np.max(np.abs(actual / Q - np.clip(floating, 0, 1))))
        if error > bound + 1e-12:
            raise AssertionError("quantization error exceeds bound")
        persistence = np.tile(rows[ends[name], 5:8], (1, 2))
        predictions[name] = {"ridge": actual / Q, "float_clipped": np.clip(floating, 0, 1),
                             "float_unclipped": floating, "persistence": (persistence - ymin) / span,
                             "fit_mean": np.broadcast_to((train_y.mean(0) - ymin) / span, actual.shape)}
        checks[name] = dict(exact_integer_match=True, max_float_error=error, theoretical_bound=bound)
    select_y = targets(rows, ends["selection"])
    selection = {k: measures(p, select_y, ymin, span, variance) for k, p in predictions["selection"].items()}
    selected = min(("persistence", "fit_mean", "ridge"), key=lambda k: selection[k]["normalized_mse"])
    clip = {name: dict(low=(rows[lo:hi] < xmin).sum(0).tolist(), high=(rows[lo:hi] > xmax).sum(0).tolist(),
                       constant_changed=((rows[lo:hi] != xmin) & constant).sum(0).tolist()) for name, (lo, hi) in limits.items()}
    frozen = dict(protocol_sha256=args.protocol_sha256, freeze_commit=args.freeze_commit, archive_sha256=digest(archive),
                  data=data_meta, channels=CHANNELS, heads=HEADS, limits=limits, selected=selected,
                  counts={k: len(e) for k, e in ends.items()}, irregular_exclusions={k: v[1] for k, v in partitions.items()},
                  input_clips=clip, selection=selection, numerical=checks, native_sha256=reader.image_sha256,
                  code_sha256=digest(__file__), adapter_sha256=digest(Path(__file__).with_name("adapter.py")),
                  weights_q24=wq.tolist(), fit_sha256=digest(out / "fit.json"))
    timings = benchmark(reader, wq, xq["selection"])
    np.savez_compressed(out / "predictions.npz", indices=ends["final"], **predictions["final"])
    frozen["prediction_sha256"] = digest(out / "predictions.npz"); save(out / "frozen.json", frozen)
    with (out / "final_scoring_started.json").open("x") as marker:
        json.dump({"prediction_sha256": frozen["prediction_sha256"], "frozen_sha256": digest(out / "frozen.json")}, marker)
    final_y = targets(rows, ends["final"])
    metrics = {k: measures(p, final_y, ymin, span, variance) for k, p in predictions["final"].items()}
    result = dict(status="completed", scope="one new domain; native equivalence and adapter cost, not RSI", frozen=frozen,
                  final=metrics, target_outside_fit_range=((final_y < ymin) | (final_y > ymax)).sum(0).tolist(),
                  benchmark=timings, total_native_calls=reader.calls,
                  python=sys.version, numpy=np.__version__, platform=platform.platform(),
                  threads={k: os.environ.get(k) for k in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS")})
    save(out / "result.json", result)
    print(json.dumps({"result": str(out / "result.json"), "selected": selected, "final": metrics}, sort_keys=True))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    for flag in ("native", "archive", "output", "protocol-sha256", "freeze-commit"):
        parser.add_argument("--" + flag, required=True)
    run(parser.parse_args())
