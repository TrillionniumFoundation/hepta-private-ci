"""Single-thread synthetic capacity controls. No labels, checkpoints or dense drives."""
import argparse
from collections import defaultdict
import json
import math
import os
from pathlib import Path

for _flag in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "BLIS_NUM_THREADS"):
    os.environ[_flag] = "1"

import numpy as np
from scipy.fft import dct, idct
from scipy.linalg import cho_factor, cho_solve
from scipy.linalg.blas import dsyrk

P = 40
TASK = 733
WIDTHS = {1024: 24, 2048: 30, 2560: 38}
LEVELS = np.array([-.4, -.2, 0, .1, .2, .3, .4], dtype=np.float32)
CUTS = (LEVELS[1:].astype(float)+LEVELS[:-1]) / 2
SEED = 202612281
REPEATS = 8
OUT = Path(__file__).resolve().parents[3]/"research/hcsn_address_capacity_20261228"


def require(ok, message):
    if not ok:
        raise RuntimeError(message)


def synthetic(n, repeat):
    """The first 733 values match across widths. No language content."""
    return np.random.default_rng([SEED, repeat]).integers(0, 7, size=(n, 4), dtype=np.uint8)


def serialize(matrix, reserve):
    """Materialize four F32 factor rows, recover spectral coordinates in F64."""
    d = matrix.shape[1] + reserve
    alpha = math.sqrt(3*d)/2
    data = np.pad(matrix.astype(float), ((0, 0), (reserve, 0)))
    f = (idct(data, norm="ortho", workers=1)/alpha).astype(np.float32)
    recovered = dct(f.astype(float), norm="ortho", workers=1)*alpha
    leakage = float(np.abs(recovered[:, :reserve]).max(initial=0))
    return recovered[:, reserve:], leakage, f.nbytes


def decode(y):
    return np.searchsorted(CUTS, y, side="left")


def judge(predicted, indices):
    require(predicted.shape == indices.shape and np.isfinite(predicted).all(), "invalid prediction")
    ok = np.all(decode(predicted) == indices, axis=1)
    residual = predicted - LEVELS[indices]
    return dict(exact=float(ok.mean()), mse=float(np.mean(residual**2)),
                peak=float(np.abs(residual).max()))


def pages(indices, d, groups, reserve):
    """Interleaved ID routing onto separately addressed small fields."""
    width = d//groups
    require(width*groups == d and width > reserve, "invalid partition")
    capacity = groups*(width-reserve)
    require(len(indices) == capacity, "all page slots must be exercised")
    full = np.empty(indices.shape, float)
    size, peak = 0, 0.
    for i in range(groups):
        local, leak, nbytes = serialize(LEVELS[indices[i::groups]].T, reserve)
        full[i::groups] = local.T
        size += nbytes
        peak = max(peak, leak)
    result = judge(full, indices)
    require(result["exact"] == 1. and size == 16*d, "small field")
    return dict(pages=groups, width=width, physical_bytes=size, capacity=capacity,
                protected_per_page=reserve, max_protected=peak, exact=result["exact"],
                peak=result["peak"], exact_first_733=judge(full[:TASK], indices[:TASK])["exact"])


def pack(indices):
    if indices.dtype != np.uint8 or indices.ndim != 2 or indices.shape[1] != 4 or (indices > 6).any():
        raise ValueError("expected four seven-level symbols")
    codes = np.zeros(len(indices), dtype=np.uint16)
    for col in indices.T:
        codes *= 7
        codes += col
    return codes


def unpack(codes):
    if codes.dtype != np.uint16 or codes.ndim != 1 or (codes >= 7**4).any():
        raise ValueError("invalid packed symbols")
    tmp = codes.copy()
    out = np.empty((len(codes), 4), np.uint8)
    for col in reversed(out.T):
        col[:] = tmp % 7
        tmp //= 7
    return out


def controls(d):
    q = d-P
    n_pages = d//512
    labels = synthetic(8*q, 0)
    full = pages(labels[:q], d, 1, P)
    split = pages(labels[:q], q, 4, 0)
    repeated = pages(labels[:d-n_pages*P], d, n_pages, P)
    table = LEVELS[labels[:q]].copy()
    require(table.nbytes == 16*q and np.array_equal(decode(table), labels[:q]), "table")
    compressed = pack(labels)
    require(compressed.nbytes == 16*q and np.array_equal(unpack(compressed), labels), "packed control")
    stress, leakage, _ = serialize(LEVELS[labels[:TASK]].T, P)
    require(judge(stress.T, labels[:TASK])["exact"] == 1., "minimum carrier")
    # A reserving model with a strict smaller width exercises exactly the required 733 slots.
    return dict(full=full, shared_budget_four_pages=split, independent_512_pages=repeated,
                minimal_width=dict(width=TASK+P, addressed=TASK, exact=1., max_protected=leakage),
                active_budget_bytes=table.nbytes, f32_table_capacity=q,
                packed_u16_capacity=len(compressed), packed_verified=len(labels),
                task_fraction=TASK/q, spare_slots=q-TASK, table_bytes_733=16*TASK,
                packed_bytes_733=2*TASK, one_dense_drive_bytes=4*d*d,
                all_dense_drives_bytes=4*d*d*WIDTHS[d], layers=WIDTHS[d])


def random_keys(d, repeat, n):
    """Independent signed dense keys in the q-dimensional unprotected subspace."""
    q = d-P
    rng = np.random.default_rng([SEED, d, repeat, 19])
    keys = np.empty((n, q), np.float32)
    for i in range(0, n, 128):
        section = keys[i:i+128]
        section[:] = rng.integers(0, 2, section.shape, dtype=np.int8)
    keys *= 2
    keys -= 1
    keys *= np.float32(1/math.sqrt(q))
    return keys


def update(state, key, value, norm2):
    residual = value - state @ key
    state += np.outer(residual/np.float32(norm2), key)
    return float(np.abs(state @ key - value).max())


def measure(matrix, k, labels, old_q):
    """k contains only random addresses, old_q addresses are implicit coordinates."""
    back, protection, _ = serialize(matrix, P)
    # Convert only a small block of keys to F64 at once.
    reads = np.empty((len(labels), 4), np.float64)
    reads[:old_q] = back[:, :old_q].T
    for i in range(0, len(k), 128):
        block = k[i:i+128]
        reads[old_q+i:old_q+i+len(block)] = block.astype(float) @ back.T
    overall = judge(reads, labels)
    overall["protected"] = protection
    if len(labels) >= TASK:
        overall["first_733"] = judge(reads[:TASK], labels[:TASK])["exact"]
    if old_q:
        previous = judge(reads[:old_q], labels[:old_q])
        overall.update(old_exact=previous["exact"], old_mse=previous["mse"])
        if len(k):
            overall["new_exact"] = judge(reads[old_q:], labels[old_q:])["exact"]
    else:
        quartile = len(reads)//4
        overall["oldest_quarter"] = judge(reads[:quartile], labels[:quartile])["exact"]
        overall["newest_quarter"] = judge(reads[-quartile:], labels[-quartile:])["exact"]
    return overall


def joint_under(keys, values):
    """Minimum-Frobenius solution for fewer independent keys than dimensions."""
    k = keys.astype(float)
    factor = cho_factor(k @ k.T, lower=True, overwrite_a=True)
    return (cho_solve(factor, values.astype(float)).T @ k).astype(np.float32)


def joint_over(keys, values):
    """Exact least squares for [I; K] using a blocked, one-triangle Gram matrix."""
    q = keys.shape[1]
    gram = np.eye(q, order="F")
    rhs = values[:q].astype(float)
    for i in range(0, len(keys), 128):
        block = keys[i:i+128].astype(float)
        gram = dsyrk(1., block.T, beta=1., c=gram, lower=1, overwrite_c=1)
        rhs += block.T @ values[q+i:q+i+len(block)]
    factor = cho_factor(gram, lower=True, overwrite_a=True, check_finite=False)
    return cho_solve(factor, rhs).T.astype(np.float32)


def run_once(d, repeat):
    q = d-P
    idx = synthetic(2*q, repeat)
    targets = LEVELS[idx]
    keys = random_keys(d, repeat, 2*q)
    norm2 = float(keys[0, 0])**2 * q
    loads = {TASK, q, q+1, 5*q//4, 3*q//2, 2*q}
    paths = {}
    for name, prior in (("orthogonal_then_random", q), ("random_only", 0)):
        state = targets[:q].T.copy() if prior else np.zeros((4, q), np.float32)
        outstanding = 0.
        records = {}
        start = prior
        extra = ({q+t for t in (2, 4, 8, 16, 32, 64, 128)} if prior
                 else {max(4, q//t) for t in (2, 4, 8, 16, 32, 64, 128, 256)})
        for n in sorted(loads | extra):
            if n < prior:
                continue
            for i in range(start, n):
                outstanding = max(outstanding, update(state, keys[i], targets[i], norm2))
            start = n
            r = measure(state, keys[prior:n], idx[:n], prior)
            r["immediate_max"] = outstanding
            require(outstanding < 1e-4 and r["protected"] < 1e-5, "roundtrip")
            if prior and n == q:
                require(r["exact"] == 1., "orthogonal field")
            records[n] = r
        paths[name] = records
    direct = joint_under(keys[:TASK], targets[:TASK])
    small = measure(direct, keys[:TASK], idx[:TASK], 0)
    require(small["exact"] == 1. and small["peak"] < 1.e-5, "global assignment")
    overloaded = joint_over(keys[q:], targets)
    large = measure(overloaded, keys[q:], idx, q)
    require(large["mse"] < paths["orthogonal_then_random"][2*q]["mse"], "joint residual")
    paths["joint_random_733"] = {TASK: small}
    paths["joint_orthogonal_then_random"] = {2*q: large}
    return paths


def stats(records):
    data = defaultdict(list)
    for trial in records:
        for k, value in trial.items():
            data[k].append(value)
    result = {}
    for k, values in data.items():
        if k in ("immediate_max", "peak", "protected"):
            result[k] = max(values)
        else:
            result[k] = dict(mean=float(np.mean(values)), sample_sd=float(np.std(values, ddof=1)))
    return result


def study(d):
    q = d-P
    cases = controls(d)
    trials = [run_once(d, rep) for rep in range(REPEATS)]
    paths = {}
    for name, measurements in trials[0].items():
        rows = {}
        for n in measurements:
            summary = stats([trial[name][n] for trial in trials])
            summary["linear_mse_floor_in_expectation"] = (167/2450)*max(0., 1.-q/n)
            summary["strict_orthogonal_admission"] = min(q, n)/n
            if name == "orthogonal_then_random":
                m = n-q
                theory = (1/7)*(1-(1-1/q)**m)
                summary["expected_old_mse"] = theory
                require(abs(summary["old_mse"]["mean"]-theory) < .005, "distortion prediction")
            rows[n] = summary
        paths[name] = rows
    grid = {}
    for name in ("orthogonal_then_random", "random_only"):
        fence = next(n for n, r in paths[name].items() if r["exact"]["mean"] < .95)
        earlier = max(n for n in paths[name] if n < fence)
        grid[name] = dict(last_sample_before_first_failure=earlier, first_sample_below_95=fence)
    return dict(q=q, controls=cases, paths=paths, mean_exact_95_grid=grid)


def run():
    values = {}
    for d in WIDTHS:
        values[d] = study(d)
        stats_for_d = values[d]["paths"]
        print(json.dumps(dict(d=d, at_733=stats_for_d["random_only"][TASK]["exact"],
                              old_at_double=stats_for_d["orthogonal_then_random"][2*(d-P)]["old_exact"])),
              flush=True)
    return dict(seed=SEED, repeats=REPEATS, data="uniform independent synthetic seven-level symbols",
                base_widths=values)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--check", action="store_true")
    args = p.parse_args()
    report = OUT/"CAPACITY.json"
    payload = json.dumps(run(), indent=2, sort_keys=True, allow_nan=False) + "\n"
    if args.check:
        require(payload == report.read_text(), "report changed")
    else:
        report.write_text(payload)
