"""Grouped ridge discovery on public digits and already exposed Hepta trajectories."""

import argparse
import hashlib
import io
import itertools
import json
from pathlib import Path
import tarfile
from time import perf_counter_ns

import numpy as np
from sklearn.datasets import load_digits

ARCHIVE = "qualification/cell_circuit_route_20261208/native/SEMANTIC_ROUTER_DEVELOPMENT_V1.tar.xz"
EXPECTED = "5a11a7adb965efaa9478e6569d61d288cd2cc4c0e60118d505f5bb7539a49dac"
INPUT_SHA = "f2747bda8f716d4ad374aa83b16dbbefb97dfc6efb93cfc391a3faa6399b77c1"
DIGITS_SHA = "87ff0c9e40dc7e2c0e34e7257799c2e3f3aec1a016363bb11cad869ec428a826"
PATCHES = np.array(list(itertools.combinations(range(16), 4)))
USERS = (10, 20, 40, 80)
SCHEDULES = ("raster", "static", "adaptive", "pairwise")
SEEDS = range(241200, 241224)


def panel():
    x, y = load_digits(return_X_y=True)
    raw = x.astype("u1").tobytes() + y.astype("u1").tobytes()
    if hashlib.sha256(raw).hexdigest() != DIGITS_SHA:
        raise ValueError("digits changed")
    # Rearrange 8x8 into sixteen adjacent 2x2 groups. Bias uses the same scale.
    patches = x.reshape(-1, 4, 2, 4, 2).transpose(0, 1, 3, 2, 4).reshape(-1, 64)
    return np.column_stack((np.full(len(x), 16), patches)).astype("i8"), y


def clients(labels, seed, users, growing):
    """Nested prefixes, grouped by label, with no sample shared across clients."""
    rng = np.random.default_rng(seed)
    for digit in range(10):
        pool = rng.permutation(np.flatnonzero(labels[:1100] == digit))
        count = 12 * (users // 10) if growing else 96
        yield from np.split(pool[:count], users // 10)


def aggregate(x, y, shards):
    """Integer sufficient statistics. Each client emits the upper triangle and RHS."""
    gram = np.zeros((65, 65), dtype=np.int64)
    rhs = np.zeros((65, 10), dtype=np.int64)
    for ids in shards:
        z = x[ids]
        gram += z.T @ z
        rhs += z.T @ np.eye(10, dtype=np.int64)[y[ids]]
    return gram / 256, rhs / 16


def supports(blocks):
    indices = (4 * blocks[..., None] + np.arange(1, 5)).reshape(len(blocks), -1)
    return np.column_stack((np.zeros(len(blocks), dtype=int), indices))


def models(gram, rhs, seed):
    """Exhaustively minimize regularized training error at four incoming edges."""
    system = gram + np.eye(65)
    dense = np.linalg.solve(system, rhs)
    columns = supports(PATCHES)
    local = system[columns[:, :, None], columns[:, None, :]]
    coefficients = np.linalg.solve(local, rhs[columns])
    gains = (coefficients * rhs[columns]).sum(axis=1)
    chosen = PATCHES[gains.argmax(axis=0)]
    shared = np.tile(PATCHES[gains.sum(axis=1).argmax()], (10, 1))
    magnitude = (dense[1:].reshape(16, 4, 10) ** 2).sum(axis=1).T
    masks = {
        "discovered": chosen,
        "shared": shared,
        "rewired": np.roll(chosen, 1, axis=0),
        "random": PATCHES[np.random.default_rng(seed + 2000).integers(len(PATCHES), size=10)],
        "magnitude": np.argsort(-magnitude, kind="stable")[:, :4],
    }
    heads = {"dense": dense}
    for name, mask in masks.items():
        weights = np.zeros_like(dense)
        for label, cols in enumerate(supports(mask)):
            weights[cols, label] = np.linalg.solve(system[np.ix_(cols, cols)], rhs[cols, label])
        heads[name] = weights
    return heads, masks


def bounded_dispatch(pixels, weights, order):
    """Stop on strict interval dominance. Only surviving class/block pairs run."""
    if (pixels.dtype != np.int64 or weights.dtype != np.int64 or pixels.ndim != 2
            or pixels.shape[1] != 64 or weights.shape != (65, 10)
            or np.any(pixels < 0) or np.any(pixels > 16)
            or np.any(weights > 8 << 24) or np.any(weights < -(8 << 24))):
        raise ValueError("invalid bounded input")
    if order not in SCHEDULES:
        raise ValueError("unknown schedule")
    blocks = weights[1:].reshape(16, 4, 10).transpose(0, 2, 1)
    low = 16 * np.minimum(blocks, 0).sum(axis=2)
    high = 16 * np.maximum(blocks, 0).sum(axis=2)
    span = high - low
    ranking = np.argsort(-span.sum(axis=1), kind="stable") if order in {"static", "pairwise"} else np.arange(16)
    if order == "pairwise":
        pair_low = 16 * np.minimum(blocks[:, :, None, :] - blocks[:, None, :, :], 0).sum(axis=3)
        remaining = pair_low.sum(axis=0)
        partial = np.tile(16 * weights[0], (len(pixels), 1))
    raw = pixels.reshape(-1, 16, 4)
    available = np.ones((len(pixels), 16), dtype=bool)
    active = np.ones((len(pixels), 10), dtype=bool)
    lower = np.tile(16 * weights[0] + low.sum(axis=0), (len(pixels), 1))
    upper = np.tile(16 * weights[0] + high.sum(axis=0), (len(pixels), 1))
    edges = reads = 0
    for group in ranking:
        if order == "pairwise":
            # Only live challengers have read every previous block.
            margin = partial[:, :, None] - partial[:, None, :] + remaining
            active &= ~((margin > 0) & active[:, :, None]).any(axis=1)
        else:
            active &= upper >= lower.max(axis=1, keepdims=True)
        pending = active.sum(axis=1) > 1
        if not pending.any():
            break
        if order == "adaptive":
            priority = active @ span.T
            chosen = np.where(available, priority, -1).argmax(axis=1)
        else:
            chosen = np.full(len(pixels), group)
        available[pending, chosen[pending]] = False
        row, label = np.nonzero(active & pending[:, None])
        block = chosen[row]
        dot = (raw[row, block] * blocks[block, label]).sum(axis=1)
        if order == "pairwise":
            partial[row, label] += dot
            remaining -= pair_low[group]
        lower[row, label] += dot - low[block, label]
        upper[row, label] += dot - high[block, label]
        reads += int(pending.sum())
        edges += len(row)
    return lower.argmax(axis=1), {"edges": edges, "reads": reads}


def dispatch_check(test, w):
    q24 = np.rint(w * (1 << 24)).astype("i8")
    exact = (test @ q24).argmax(axis=1)
    out = {"quantized_argmax_changes": int((exact != (test @ w).argmax(axis=1)).sum())}
    for schedule in SCHEDULES:
        actual, cost = bounded_dispatch(test[:, 1:], q24, schedule)
        if not np.array_equal(actual, exact):
            raise ValueError("bounded dispatch changed top-1")
        out[schedule] = cost
    return out


def evaluation(x, y, ids, heads):
    test = x[1300:] / 16
    scores = {name: test @ w for name, w in heads.items()}
    train = x[ids] / 16
    # Direct squared distance, with first training index winning exact ties.
    dist = (train * train).sum(axis=1)[None, :] - 2 * test @ train.T
    predictions = {k: z.argmax(axis=1) for k, z in scores.items()}
    predictions["nearest"] = y[ids[dist.argmin(axis=1)]]
    return {k: (v == y[1300:]).sum().item() for k, v in predictions.items()}


def experiment(x, y, seed):
    rows = []
    reference = None
    for users in USERS:
        fixed = list(clients(y, seed, users, growing=False))
        moments = aggregate(x, y, fixed)
        if reference is None:
            reference = moments
        elif not all(np.array_equal(a, b) for a, b in zip(reference, moments, strict=True)):
            raise ValueError("fixed-data repartition changed moments")
        shards = list(clients(y, seed, users, growing=True))
        ids = np.sort(np.concatenate(shards))
        gram, rhs = aggregate(x, y, shards)
        if users == 80 and not all(np.array_equal(a, b) for a, b in zip(reference, (gram, rhs), strict=True)):
            raise ValueError("panels differ at common endpoint")
        heads, masks = models(gram, rhs, seed)
        support = masks["discovered"]
        rows.append({
            "users": users,
            "correct": evaluation(x, y, ids, heads),
            "dispatch": dispatch_check(x[1300:], heads["dense"]),
            "active_sources": len(np.unique(support)),
            "unique_routes": len(np.unique(support, axis=0)),
            "routes": support.tolist(),
        })
    return rows


def estimates(runs):
    result = []
    for i, n in enumerate(USERS):
        rows = [r[i] for r in runs]
        accuracy = {k: np.array([r["correct"][k] for r in rows]) / 497 for k in rows[0]["correct"]}
        delta = {k: accuracy["discovered"] - a for k, a in accuracy.items() if k != "discovered"}
        result.append({
            "users": n, "images": n * 12, "uplink_bytes_int64": n * 8 * (65 * 66 // 2 + 65 * 10),
            "accuracy": {k: round(float(a.mean()), 6) for k, a in accuracy.items()},
            "discovered_minus_control_mean_and_sd": {
                k: [round(float(a.mean()), 6), round(float(a.std(ddof=1)), 6)]
                for k, a in delta.items()
            },
            "dispatch_per_image": {
                schedule: {key: round(float(np.mean([r["dispatch"][schedule][key] for r in rows])) / 497, 4)
                           for key in ("edges", "reads")}
                for schedule in SCHEDULES
            },
            "quantized_argmax_changes": sum(r["dispatch"]["quantized_argmax_changes"] for r in rows),
            "mean_sources": float(np.mean([r["active_sources"] for r in rows])),
            "mean_distinct_routes": float(np.mean([r["unique_routes"] for r in rows])),
        })
    return result


def development(path):
    data = path.read_bytes()
    if hashlib.sha256(data).hexdigest() != EXPECTED:
        raise ValueError("expected the pinned development archive")
    with tarfile.open(fileobj=io.BytesIO(data), mode="r:xz") as tar:
        raw = tar.extractfile("router-study-v1-INPUT.json").read()
    if hashlib.sha256(raw).hexdigest() != INPUT_SHA:
        raise ValueError("episode source changed")
    split = json.loads(raw)["splits"]
    return split["router_fit"], split["router_select"]


def projected_routes(fit, holdout, groups):
    """Two outputs with a common support. Holdout outcomes never enter fitting."""
    q = 1 << 24
    y = np.array([r["success"] for r in fit], dtype=float)
    cols = (512 * np.array(groups)[:, None] + np.arange(512)).ravel()
    features = np.array([r["features_q24"] for r in fit + holdout], dtype=np.int64)
    design = np.column_stack((np.full(len(features), q), features[:, cols]))
    x = design[:len(fit)] / q
    alpha = np.linalg.solve(x @ x.T + 0.01 * np.eye(len(fit)), y)
    theta = x.T @ alpha
    objective = ((x @ theta - y) ** 2).sum() + 0.01 * (theta ** 2).sum()
    weights = (np.sign(theta) * np.floor(np.abs(theta) * q + 0.5)).astype("i8")
    if np.abs(weights).max() > 8 * q:
        raise ValueError("head range")
    # Python integer arithmetic also covers the worst-case 3073-term accumulator.
    acc = design[len(fit):].astype(object) @ weights.astype(object)
    logits = np.where(acc >= 0, acc // q, -((-acc) // q))
    if np.abs(logits).max() > 8 * q:
        raise ValueError("output range")
    return float(objective), logits.argmax(axis=1)


def replay(path):
    fit, holdout = development(path)
    pairs = list(itertools.combinations(range(6), 2))
    trials = [projected_routes(fit, holdout, p) for p in pairs]
    pick = min(range(len(trials)), key=lambda i: trials[i][0])
    _, dense = projected_routes(fit, holdout, range(6))

    def score(route):
        return {k: sum(int(row[k][j]) for row, j in zip(holdout, route, strict=True))
                for k in ("success", "calls")}

    return {
        "episode_input_sha256": INPUT_SHA,
        "observed_fit": len(fit), "exposed_selection": len(holdout),
        "selected_groups": pairs[pick], "sparse": score(trials[pick][1]),
        "identical_to_dense_routes": sum(np.array_equal(dense, route) for _, route in trials),
        "dense": score(dense), "always_A": score([0] * len(holdout)),
        "always_B": score([1] * len(holdout)),
        "oracle_success": sum(any(r["success"]) for r in holdout),
        "pairs_diagnostic": [{"groups": p, "fit_objective": round(obj, 9), **score(route)}
                             for p, (obj, route) in zip(pairs, trials, strict=True)]
    }


def timing(x, y):
    """Local machine observations only. Keep non-deterministic timings out of replay data."""
    heads, _ = models(*aggregate(x, y, clients(y, 241200, 80, growing=True)), 241200)
    weights = np.rint(heads["dense"] * (1 << 24)).astype("i8")
    test = x[1300:]
    calls = {"dense": lambda: (test @ weights).argmax(axis=1)}
    for order in SCHEDULES:
        calls[order] = lambda order=order: bounded_dispatch(test[:, 1:], weights, order)[0]
    elapsed = {k: [] for k in calls}
    expected = calls["dense"]()
    for i in range(22):
        for key in np.random.default_rng(i).permutation(list(calls)):
            start = perf_counter_ns()
            actual = calls[key]()
            duration = perf_counter_ns() - start
            if not np.array_equal(actual, expected):
                raise ValueError("timed route mismatch")
            if i >= 2:
                elapsed[key].append(duration / 1e6)
    return {k: np.percentile(v, [25, 50, 75]).tolist() for k, v in elapsed.items()}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive", type=Path, default=Path(ARCHIVE))
    parser.add_argument("--timing", action="store_true", help="only batch timing quartiles in ms")
    args = parser.parse_args()
    x, y = panel()
    if args.timing:
        print(json.dumps(timing(x, y)))
        return
    runs = [experiment(x, y, seed) for seed in SEEDS]
    result = {
        "digits_sha256": DIGITS_SHA, "seeds": list(SEEDS),
        "evaluation_images": len(y) - 1300,
        "fixed_960_identical_moments_all_partitions": True,
        "growing": estimates(runs), "exposed_episode_replay": replay(args.archive),
        "trials_in_seed_order": runs,
    }
    print(json.dumps(result, sort_keys=True, allow_nan=False, separators=(",", ":")))


if __name__ == "__main__":
    main()
