"""Sequential label corrections, fixed rows, tied and untied coefficient banks."""
import argparse
import csv
import json
from fractions import Fraction as Q
from math import floor
from statistics import median
from time import perf_counter_ns

import numpy as np
from scipy.linalg import cho_factor, cho_solve
from threadpoolctl import threadpool_limits
from charge.sparse_edit import (N, LAMBDA, ROOT, SEED, TASKS, DIMS, layout,
                                norm2, alpha, CHARGE_ERR, SEAM, close)
from entropy.study import features
from flow.paired import load
from onset.margin import RATE, ERR, rounded

FILE = ROOT/"tied.json"
TIMES = ROOT/"tied_time.csv"
STEPS, ORDERS, REPS = 64, (7611, 7612), 41
POOL_SEED = 6163
METHODS = ("digital", "tied", "dense", "broadcast", "tight", "square")
SPARSE = ("tight", "square")
PREFIX = Q(".00535")
OVERHEAD = Q("1.0243e-8")


def prepare(path, name):
    raw, y, _, n, t = load(path, name, SEED)
    f = np.ascontiguousarray(features(raw, n, name))
    a, d, c = f[:n], f.shape[1], y.shape[1]
    h, meta = layout(d)
    m = meta["m"]
    pool = np.random.default_rng(POOL_SEED).permutation(n)[:STEPS]
    old = y[:n].copy()
    correct = old.argmax(1)
    fake = (correct+1) % c
    old[pool, correct[pool]], old[pool, fake[pool]] = (
        old[pool, fake[pool]], old[pool, correct[pool]])
    delta = y[:n]-old
    assert np.count_nonzero(delta) == 2*STEPS
    assert np.all(delta[pool, correct[pool]] == 1)
    assert np.all(delta[pool, fake[pool]] == -1)
    schedules = [[(int(i), int(correct[i]), int(fake[i]))
                  for i in np.random.default_rng(seed).permutation(pool)] for seed in ORDERS]
    assert schedules[0] != schedules[1] and sorted(schedules[0]) == sorted(schedules[1])
    # Timed construction starts from frozen features and the same incorrect labels.
    def gram():
        return a.T@a/n+LAMBDA*np.eye(d)

    def fit():
        ch = cho_factor(gram(), lower=True, check_finite=False)
        b = cho_solve(ch, a.T@old/n, check_finite=False)
        return ch, b

    ch, b = fit()
    def kernel():
        return cho_solve(ch, np.eye(d)/n, check_finite=False)

    K = kernel()
    h0 = h[:, :m]
    build = dict(digital=lambda:K, tied=lambda:h0.T@K, dense=lambda:h.T@K,
                 broadcast=lambda:h0.T@K, tight=lambda:(N//m)*(h0.T@K),
                 square=lambda:np.linalg.solve(h[:, :d], K))
    maps = {key:np.ascontiguousarray(fn()) for key, fn in build.items()}
    np.testing.assert_array_equal(maps["broadcast"], maps["tied"])
    # Class-major contiguous arrays permit two in-place row updates per correction.
    initial = dict(digital=lambda:b.T.copy(), tied=lambda:b.T@h0,
                   dense=lambda:b.T@h, broadcast=lambda:b.T@h,
                   tight=lambda:b.T@h, square=lambda:b.T@h)
    models = {key:fn() for key, fn in initial.items()}
    assert all(z.flags.c_contiguous for z in models.values())
    np.testing.assert_array_equal(models["broadcast"], np.tile(models["tied"], N//m))
    return dict(name=name, f=f, h=h, n=n, t=t, y=y, old=old, a=a, m=m, b=b,
                maps=maps, models=models, schedules=schedules, fit=fit, gram=gram,
                kernel=kernel, initial=initial, build=build)


def update(z, v, good, bad, key):
    if key == "broadcast":
        z[good].reshape(-1, len(v))[:] += v
        z[bad].reshape(-1, len(v))[:] -= v
    else:
        z[good, :len(v)] += v
        z[bad, :len(v)] -= v


def bound(grid, u):
    v = grid["w"]
    assert 0 < 2*u*v < 2**63
    scale = Q(grid["scale"])
    err = (u+v)*ERR/RATE+ERR**2
    assert Q(u, RATE)+ERR <= 5 and 5*scale*(Q(v, RATE)+ERR) < Q(".05")
    # Thresholds are integers. All grid gaps strictly above cut pass the test.
    cut = floor(RATE**2*(2*err+2*CHARGE_ERR/scale+SEAM))
    peak = scale*(Q(grid["peak"], RATE**2)+err)+OVERHEAD
    remain = Q(grid["gap"], RATE**2)-2*err-2*CHARGE_ERR/scale
    return cut, float(peak), float(remain)


def quantized(xgrid, w, winner, m):
    """Check every prefix in original stream order by repeated-block convexity."""
    p, u = xgrid
    q, v = rounded(w.T)
    r = N//m
    assert 0 < 2*u*v < 2**63
    np.testing.assert_array_equal(q, np.tile(q[:, :m], r))
    block = np.ascontiguousarray(p[:, :m])
    scores = np.empty((len(p), len(q)), dtype=np.int64)
    peak = 0
    for j, col in enumerate(q):
        partial = block*col[:m]
        np.cumsum(partial, axis=1, out=partial)
        step = partial[:, -1].copy()
        scores[:, j] = r*step
        # For each residue compare the first and last blocks, both signs.
        lo, hi = partial.min(axis=1), partial.max(axis=1)
        shift = (r-1)*step
        peak = max(peak, int(-lo.min()), int(hi.max()),
                   int(-(lo+shift).min()), int((hi+shift).max()))
    ordered = np.sort(scores, axis=1)
    gaps = ordered[:, -1]-ordered[:, -2]
    data = dict(w=v, gap=int(gaps.min()), peak=peak, scale=alpha(w))
    cut, _, _ = bound(data, u)
    reliable = gaps > cut
    assert np.all(scores.argmax(1)[reliable] == winner[reliable])
    data["unresolved"] = int((~reliable).sum())
    data["grid_changes"] = int((scores.argmax(1) != winner).sum())
    return data


def iter_tied(data, name):
    """Replay tied updates. Shared x, y and xgrid are held-out only, read-only by convention.

    Every yield is a dict. seed identifies the correction order. step counts
    edits from 1. w is an independent (1024, classes) copy, grid is the
    archived aggregate. unresolved indexes x and y, not the training set.
    """
    env = prepare(data, name)
    t, m = env["t"], env["m"]
    x = env["f"][t:]@env["h"]
    y = env["y"][t:]
    p, u = xgrid = rounded(x)
    r = N//m
    np.testing.assert_array_equal(x, np.tile(x[:, :m], r))
    records = next(item for item in json.loads(FILE.read_text()) if item["task"] == name)
    assert u == records["x_units"]
    for events, stream in zip(env["schedules"], records["streams"], strict=True):
        z = env["models"]["tied"].copy()
        for step, (i, good, bad) in enumerate(events, 1):
            update(z, env["maps"]["tied"]@env["a"][i], good, bad, "tied")
            w = np.tile(z.T, (r, 1))
            grid = stream["grid"][step-1]
            q, v = rounded(w.T)
            assert v == grid["w"] and alpha(w) == grid["scale"] and 2*u*v < 2**63
            scores = (p[:, :m]@q[:, :m].T)*r
            ordered = np.sort(scores, axis=1)
            gaps = ordered[:, -1]-ordered[:, -2]
            cut = bound(grid, u)[0]
            idx = np.flatnonzero(gaps <= cut)
            assert int(gaps.min()) == grid["gap"] and len(idx) == grid["unresolved"]
            yield dict(task=name, seed=stream["seed"], step=step, m=m, x=x, y=y, w=w,
                       xgrid=xgrid, grid=grid, gaps=gaps, unresolved=idx)


def audit(env):
    name, f, h, n, t, y, old, m, a, maps = [env[k] for k in
        ("name", "f", "h", "n", "t", "y", "old", "m", "a", "maps")]
    gram = env["gram"]()
    x = f@h
    np.testing.assert_array_equal(x, np.tile(x[:, :m], N//m))
    xgrid = rounded(x[t:])
    d, c, r = f.shape[1], y.shape[1], N//m
    base = env["models"]["dense"].T
    b0 = env["b"]
    def score(b):
        return f@b

    desired = score(np.linalg.solve(gram, a.T@y[:n]/n))
    prior = score(b0)
    gold = y[t:].argmax(1)
    changes = lambda z:int((z[t:].argmax(1) != desired[t:].argmax(1)).sum())
    hits = lambda z:int((z[t:].argmax(1) == gold).sum())
    data = dict(task=name, train=n, validation=t-n, test=len(y)-t, d=d, m=m, classes=c,
                x_units=xgrid[1], dirty_changes=changes(prior), dirty_correct=hits(prior),
                clean_correct=hits(desired), streams=[])
    final = []
    for seed, events in zip(ORDERS, env["schedules"], strict=True):
        bank = {k:v.copy() for k, v in env["models"].items()}
        labels = old.copy()
        metrics = {k:dict(stored=int(z.size), cache=int(maps[k].size),
                       writes=2*(N if k == "broadcast" else len(maps[k])),
                       score=0., coeff=0., physical=0., excess=0., max_norm_ratio=0.,
                       final_excess=0., final_norm=0., max_fit_delta=0.) for k,z in bank.items()}
        grid, progress = [], []
        for step, (i, good, bad) in enumerate(events, 1):
            labels[i] = y[i]
            # Independent exact-system reference. No reuse of the edited coefficients.
            bstar = np.linalg.solve(gram, a.T@labels/n)
            wstar = h.T@bstar
            ref = score(bstar)
            win = ref.argmax(1)
            norm_star = norm2(wstar)
            fit_star = norm2(ref[:n]-labels)/n
            if step in (1, 16, 32, 48, 64):
                progress.append(dict(step=step, test_correct=hits(ref),
                                     diff_from_clean=changes(ref), norm=float(np.sqrt(norm_star))))
            for k,z in bank.items():
                update(z, maps[k]@a[i], good, bad, k)
                # Materialize only for audit, also for the digital baseline.
                w = (h.T@z.T if k == "digital" else
                     np.tile(z.T, (r, 1)) if k == "tied" else z.T)
                if k == "tied":
                    tied = w
                    grid.append(quantized(xgrid, w, win[t:], m))
                elif k == "broadcast":
                    np.testing.assert_array_equal(w, tied)
                if k in SPARSE:
                    p = len(maps[k])
                    assert np.array_equal(w[p:], base[p:])
                pred = score(z.T) if k == "digital" else x@w
                assert np.array_equal(win, pred.argmax(1))
                gap = LAMBDA*norm2(w-wstar)
                fit_delta = abs(norm2(pred[:n]-labels)/n-fit_star)
                assert abs(LAMBDA*(norm2(w)-norm_star)-gap) < 2e-13
                if k == "tight":
                    expected = LAMBDA*(r-1)*norm2(bstar-b0)
                    assert abs(gap-expected) < 2e-13
                item = metrics[k]
                for label, val in dict(score=np.max(abs(pred-ref)),
                        coeff=np.max(abs(h@w-bstar)), physical=np.max(abs(w-wstar)),
                        excess=gap, max_norm_ratio=np.sqrt(norm2(w)/norm_star),
                        max_fit_delta=fit_delta).items():
                    item[label] = max(item[label], float(val))
                item["final_excess"] = gap
                item["final_norm"] = float(np.sqrt(norm2(w)))
        np.testing.assert_array_equal(labels, y[:n])
        final.append(bank)
        data["streams"].append(dict(seed=seed, metrics=metrics, grid=grid, progress=progress))
    data["order_drift"] = {k:float(np.max(abs(final[0][k]-final[1][k]))) for k in METHODS}
    print(name, "audited", flush=True)
    return data


def clock(env):
    """Separate offline preparation, live in-place edits and optional emissions."""
    a, h, m, models, maps = [env[k] for k in ("a", "h", "m", "models", "maps")]
    r = N//m
    jobs = {}
    # All setup times are incremental from the declared dependency, not cumulative.
    jobs["fit"] = env["fit"], 1
    jobs["kernel"] = env["kernel"], 1
    for key in ("tied", "dense", "square", "tight"):
        jobs["map_"+key] = env["build"][key], 1
    for key in ("digital", "tied", "dense"):
        jobs["init_"+key] = env["initial"][key], 4
    # Emitting a full bank after any state. Neither native digital nor tied
    # inference intrinsically needs this cost. Arrays are newly allocated.
    def emit():
        z = models["tied"]
        out = np.empty_like(models["broadcast"])
        out.reshape(len(z), r, m)[:] = z[:, None, :]
        return out

    def digital_emit():
        z = models["digital"]@h[:, :m]
        out = np.empty_like(models["broadcast"])
        out.reshape(len(z), r, m)[:] = z[:, None, :]
        return out

    np.testing.assert_allclose(digital_emit(), emit(), atol=2e-14, rtol=0.)
    jobs["emit_tied"] = emit, 32
    jobs["emit_digital"] = digital_emit, 32
    # Optional pretabulation over *all* training rows, no future indices used.
    tables = {}
    for key in ("digital", "tied", "square", "tight"):
        prod = lambda key=key:a@maps[key].T
        jobs["table_"+key] = prod, 1
        tables[key] = prod()
    tables["broadcast"] = tables["tied"]
    for k in METHODS:
        jobs["edit_"+k] = None, 1
        if k in tables:
            jobs["lookup_"+k] = None, 1
    rng = np.random.default_rng(903177)
    stream_results = {}
    for turn in range(-4, REPS):
        order = turn % len(ORDERS)
        events = env["schedules"][order]
        for job in rng.permutation(list(jobs)).tolist():
            fn, count = jobs[job]
            if fn is not None:
                start = perf_counter_ns()
                for _ in range(count):
                    result = fn()
                elapsed = (perf_counter_ns()-start)/count
            else:
                src, key = job.split("_")
                bank = models[key].copy()
                if src == "lookup":
                    precalc = tables[key]
                    start = perf_counter_ns()
                    for i, good, bad in events:
                        update(bank, precalc[i], good, bad, key)
                else:
                    mapping = maps[key]
                    start = perf_counter_ns()
                    for i, good, bad in events:
                        update(bank, mapping@a[i], good, bad, key)
                elapsed = (perf_counter_ns()-start)/STEPS
                # Check timed loop outputs outside the timing interval.
                output = stream_results.setdefault((order, key), bank)
                np.testing.assert_allclose(bank, output, atol=1e-13, rtol=0.)
                other = stream_results.get((order, "tied"))
                if key == "broadcast" and other is not None:
                    np.testing.assert_allclose(bank, np.tile(other, r), atol=1e-13, rtol=0.)
            if turn >= 0:
                yield (env["name"], turn, ORDERS[order], job, elapsed)


CLOCKS = (["fit", "kernel", "emit_tied", "emit_digital"]+
          ["init_"+k for k in ("digital", "tied", "dense")]+
          ["map_"+k for k in ("tied", "dense", "square", "tight")]+
          ["table_"+k for k in ("digital", "tied", "square", "tight")]+
          ["edit_"+k for k in METHODS]+["lookup_"+k for k in METHODS if k != "dense"])


def timing(rows):
    values = {}
    for name, turn, seed, job, ns in rows:
        entry = name, int(turn), job
        assert entry not in values and int(seed) == ORDERS[int(turn)%2]
        ns = float(ns)
        assert 0 < ns < 1e10
        values[entry] = ns/1000
    assert set(values) == {(name, turn, job) for name in TASKS
                           for turn in range(REPS) for job in CLOCKS}
    for name in TASKS:
        times = {job:[values[name, i, job] for i in range(REPS)] for job in CLOCKS}
        print(name, "us", {k:round(median(v), 3) for k,v in times.items()})
        for src in ("edit_", "lookup_"):
            ref = times[src+"tied"]
            ratios = {}
            for k in METHODS:
                if src+k in times and k != "tied":
                    rel = [x/y for x,y in zip(times[src+k], ref, strict=True)]
                    ratios[k] = (round(median(rel), 3), sum(x>1 for x in rel))
            print(src, "other/tied and tied wins", ratios)


def verify(tasks):
    assert [d["task"] for d in tasks] == list(TASKS)
    assert [d["clean_correct"] for d in tasks] == [328, 2713, 327]
    assert sum(d["test"] for d in tasks) == 3847
    assert N == 1024 and LAMBDA == .001 and STEPS == 64
    for data, d in zip(tasks, DIMS, strict=True):
        _, meta = layout(d)
        m, c, n = meta["m"], data["classes"], data["test"]
        assert d == data["d"] and m == data["m"]
        width = dict(digital=d, tied=m, dense=N, broadcast=m, tight=m, square=d)
        assert [s["seed"] for s in data["streams"]] == list(ORDERS)
        assert set(data["order_drift"]) == set(METHODS)
        assert max(data["order_drift"].values()) < 1.e-12
        for stream in data["streams"]:
            stats = stream["metrics"]
            assert set(stats) == set(METHODS)
            assert [x["step"] for x in stream["progress"]] == [1,16,32,48,64]
            assert stream["progress"][-1]["diff_from_clean"] == 0
            assert stream["progress"][-1]["test_correct"] == data["clean_correct"]
            for key, item in stats.items():
                assert item["stored"] == c*(width[key] if key in ("digital","tied") else N)
                assert item["cache"] == d*width[key]
                assert item["writes"] == 2*(N if key == "broadcast" else width[key])
                assert 0 <= item["score"] < 1.e-11 and 0 <= item["coeff"] < 1.e-11
                assert 0 <= item["max_fit_delta"] < 1.e-11
                assert 0 <= item["final_excess"] <= item["excess"]
                assert item["max_norm_ratio"] >= 1-1.e-12
                if key in SPARSE:
                    assert item["final_excess"] > 1.e-7 and item["physical"] > 1.e-6
                else:
                    assert item["excess"] < 1.e-20 and item["physical"] < 1.e-11
                assert abs(item["final_excess"]-LAMBDA*(
                    item["final_norm"]**2-stats["tied"]["final_norm"]**2)) < 2.e-13
            # Same entries, but C- and Fortran-order sums can round differently.
            assert abs(stats["tied"]["final_norm"]-stats["broadcast"]["final_norm"]) < 1.e-13
            assert len(stream["grid"]) == STEPS
            grid = stream["grid"]
            for row in grid:
                cut, peak, remain = bound(row, data["x_units"])
                assert 0 < row["peak"] <= data["x_units"]*row["w"]
                assert 0 <= row["grid_changes"] <= row["unresolved"] <= n
                assert (row["unresolved"] == 0) == (row["gap"] > cut) == (remain > float(SEAM))
            assert grid[-1]["unresolved"] == 0
            def below_seam(row):
                err = (data["x_units"]+row["w"])*ERR/RATE+ERR**2
                return Q(row["gap"], RATE**2)+2*err < SEAM
            low = [j+1 for j,x in enumerate(grid) if below_seam(x)]
            outside = sum(bound(x,data["x_units"])[1] >= float(PREFIX) for x in grid)
            assert low == ([8,9] if data["task"] == "har" and stream["seed"] == 7612 else [])
            print(data["task"], stream["seed"], "max prefix, remaining min, unresolved, steps",
                  max(bound(x,data["x_units"])[1] for x in grid),
                  min(bound(x,data["x_units"])[2] for x in grid),
                  sum(x["unresolved"] for x in grid), sum(x["unresolved"]>0 for x in grid),
                  "outside short return", outside, "below seam", low)
    streams = [s for d in tasks for s in d["streams"]]
    assert sum(x["unresolved"] for s in streams for x in s["grid"]) == 51


def main():
    if not __debug__:
        raise RuntimeError("Keep assertions enabled")
    args = argparse.ArgumentParser(description=__doc__)
    args.add_argument("data", nargs="?")
    args.add_argument("--write", action="store_true")
    args.add_argument("--time", action="store_true", help="benchmark instead of regenerating audits")
    cfg = args.parse_args()
    if not cfg.data and (cfg.write or cfg.time):
        args.error("supply HCSN10 to generate new results")
    if cfg.data and cfg.time:
        rows = [row for name in TASKS for row in clock(prepare(cfg.data, name))]
        timing(rows)
        if cfg.write:
            with TIMES.open("w", newline="") as f:
                writer = csv.writer(f, lineterminator="\n")
                writer.writerow(("task", "round", "seed", "method", "ns"))
                writer.writerows(rows)
        return
    if cfg.data:
        generated = [audit(prepare(cfg.data, name)) for name in TASKS]
        if cfg.write:
            verify(generated)
            FILE.write_text(json.dumps(generated, indent=2, allow_nan=False)+"\n")
    saved = json.loads(FILE.read_text())
    verify(saved)
    if cfg.data:
        close(generated, saved)
    with TIMES.open() as f:
        clock_rows = csv.reader(f)
        assert next(clock_rows) == ["task", "round", "seed", "method", "ns"]
        timing(clock_rows)


if __name__ == "__main__":
    with threadpool_limits(1):
        main()
