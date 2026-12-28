"""Run offline with Python 3.11+, NumPy and SciPy. Writes only aggregate results."""
import os
for var in ["OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "OMP_NUM_THREADS", "BLIS_NUM_THREADS"]:
    os.environ[var] = "1"

import csv
import json
import platform
import sys
import time
from pathlib import Path

import numpy as np
import scipy
from scipy.optimize import brentq
from scipy.special import expit, softmax

from fit import Space
from price import Archive, DIGESTS, Pairs, daily_bound, refined_bound, require, sha


def dump(path, rows):
    with path.open("w") as f:
        w = csv.DictWriter(f, list(rows[0]))
        w.writeheader()
        w.writerows(rows)


def panels(out, rows, daily):
    for number, start in enumerate(range(0, len(rows), 100), 1):
        dump(out/f"scores_{number}.csv", rows[start:start+100])
    for day in sorted({r["date"] for r in daily}):
        dump(out/f"test_by_day_{day}.csv", [r for r in daily if r["date"] == day])


def score(a, z, obs):
    y, days, zz, base = a.y[obs], a.day[obs], z[obs], a.z0[obs]
    pairs = Pairs(days, y)
    m = pairs.margin(zz)
    ans = dict(pair=pairs.loss(zz), above_flat=pairs.loss(zz)-np.log(2),
               correct_order=pairs.weights@((m > 0) + .5 * (m == 0)),
               n=int((y >= 0).sum()), pairs=len(m))
    ok = y >= 0
    p, p0 = softmax(zz, axis=1), softmax(base, axis=1)
    for prefix in ["raw", "v8"]:
        if prefix == "v8":
            p, p0 = a.beta + a.alpha*p, a.beta + a.alpha*p0
        p1, p2 = p.argmax(1), p0.argmax(1)
        metrics = dict(nll=-np.log(p[ok, y[ok]]).mean(),
                       brier=((p[ok] - np.eye(7)[y[ok]])**2).sum(1).mean(),
                       hits=int(np.sum(p1 == y)), changed=int(np.sum(p1 != p2)),
                       lost=int(np.sum((p1 != y) & (p2 == y))))
        ans.update({prefix+"_"+k: v for k, v in metrics.items()})
    return ans


def scalar(pairs, z):
    m = pairs.margin(z)
    def slope(t):
        return -(m * expit(-t*m)) @ pairs.weights
    if slope(0) >= 0:
        return 0.
    if slope(4) <= 0:
        return 4.
    return brentq(slope, 0, 4)


def records(a, cfg):
    yield ("base", "frozen", 0, 0), a.z0, {}, 0.
    yield ("flat", "frozen", 0, 0), np.zeros_like(a.z0), {}, 0.
    fit = (a.day < a.days[2]) & (a.y >= 0)
    prior = np.log(np.bincount(a.y[fit], minlength=7) + .5)
    yield ("prior", "frozen", 0, 0), np.tile(prior, (len(a.y), 1)), {}, 0.
    val = a.day == a.days[2]
    temp = scalar(Pairs(a.day[val], a.y[val]), a.z0[val])
    yield ("temperature", "frozen", 0, temp), temp*a.z0, {}, 0.
    for support in cfg["supports"]:
        for scale in cfg["row_multiples"]:
            sp = Space(a, support, scale)
            def evaluate(name, fn, lr=0):
                t0 = time.perf_counter_ns()
                u, v = fn()
                ms = (time.perf_counter_ns() - t0) / 1e6
                z, meta = a.preview(*sp.expand(u, v), a.r3*scale)
                require(np.max(abs(z[fit] - sp.forward(u, v)[0])) < 1e-5, "physical replay")
                if scale == 1:
                    for day, bound in zip(a.days, a.bounds, strict=True):
                        mask = a.day == day
                        val = Pairs(a.day[mask], a.y[mask]).loss(z[mask]) - np.log(2)
                        require(val >= bound["lower"], "proof contradiction")
                return (name, support, scale, lr), z, meta, ms
            if support != "joint1536":
                yield evaluate("direct", sp.direct)
                if support.startswith("row"):
                    yield evaluate("pgd_square", sp.pgd)
                for seed in range(12):
                    rng = np.random.default_rng(cfg["seed"] + seed)
                    y = sp.y.copy()
                    for d in np.unique(sp.day):
                        y[sp.day == d] = rng.permutation(y[sp.day == d])
                    # Null proposals use identical architecture and the same parent-centered radii.
                    def rand():
                        def draw(r, n):
                            x = rng.normal(size=n)
                            return x * r / np.linalg.norm(x) if n else x
                        return draw(sp.r1, len(sp.at)), draw(sp.r3, len(sp.bt))
                    yield evaluate("random", rand, seed)
                    if seed < 8:
                        yield evaluate("permuted", lambda: sp.direct(y), seed)
            for loss in ["square", "pair", "ce"]:
                for lr in [.05, .005]:
                    yield evaluate("adam_"+loss, lambda: sp.adam(loss, lr), lr)


def main(folder, out):
    cfg = json.loads(Path(__file__).with_name("protocol.json").read_text())
    a = Archive(folder)
    out.mkdir(parents=True, exist_ok=True)
    bounds = []
    for day in a.days:
        rough, sharp = daily_bound(a, day), refined_bound(a, day)
        require(rough["lower"] < sharp["lower"], "unexpected refinement")
        bounds.append(dict(date=rough["day"], n_pairs=rough["n_pairs"],
                           missing=rough["missing"], completions=rough["completions"],
                           coarse=rough["lower"], coarse_complete=rough["worst_completed"], **sharp))
    a.bounds = bounds
    dump(out/"bounds.csv", bounds)
    rows, daily, traces, times = [], [], [], []
    train = a.day < a.days[2]
    val = a.day == a.days[2]
    test = a.day > a.days[2]
    for which, sel in [("fit", train), ("validation", val), ("test", test)]:
        require(cfg[which] == [str(np.datetime64(int(x), "D")) for x in np.unique(a.day[sel])], "dates")
    for key, z, meta, ms in records(a, cfg):
        tag = dict(zip(("method", "support", "scale", "lr_seed_or_temp"), key, strict=True))
        if meta:
            traces.append({**tag, **meta})
            times.append({**tag, "solver_ms": ms})
        row = tag.copy()
        for phase, obs in [("fit", train), ("val", val), ("test", test)]:
            row.update({phase+"_"+k: v for k, v in score(a, z, obs).items()})
        rows.append(row)
        for day in a.days[3:]:
            x = score(a, z, a.day == day)
            daily.append(dict(**tag, date=str(np.datetime64(int(day), "D")), **x))
    require(a.nundo == len(traces), "rollback count")
    panels(out, rows, daily)
    dump(out/"edits.csv", traces)
    dump(out/"timing.csv", times)
    selected, controls = [], []
    groups = dict.fromkeys((r["method"], r["support"]) for r in rows)
    for method, support in groups:
        group = [r for r in rows if r["method"] == method and r["support"] == support]
        if method in ("permuted", "random"):
            for scale in cfg["row_multiples"]:
                vals = [r["test_pair"] for r in group if r["scale"] == scale]
                controls.append(dict(method=method, support=support, scale=scale, n=len(vals),
                                     mean=np.mean(vals), min=min(vals), max=max(vals)))
            continue
        for grid in (["frozen"] if support == "frozen" else ["cap", "stress"]):
            winner = min((r for r in group if grid != "cap" or r["scale"] == 1),
                         key=lambda r: r["val_pair"])
            eligible = (winner["scale"] == 1 and winner["test_above_flat"] < 0.
                        and all(winner[f"{p}_raw_{m}"] <= rows[0][f"{p}_raw_{m}"]
                                for p in ("val", "test") for m in ("nll", "brier")))
            selected.append(dict(grid=grid, eligible=eligible, **winner))
    dump(out/"selected.csv", selected)
    dump(out/"controls.csv", controls)
    def avg(field, start=3):
        return np.mean([r[field] for r in bounds[start:]])
    info = dict(python=platform.python_version(), numpy=np.__version__, scipy=scipy.__version__,
                data=DIGESTS, n_words=sum(v.size for v in a.cur.values()), n_tensors=len(a.cur),
                n_bytes=len(a.raw), max_raw_error=a.err, row_radius=a.r3, first_radius=a.r1,
                completed_min=avg("worst_completed"), known_min=avg("lower"),
                known_necessary_r3=a.r3+1e-6+avg("lower")/avg("row_coef"),
                completed_necessary_r3=a.r3+1e-6+avg("worst_completed")/avg("max_completed_coef"),
                n_previews=a.nundo, rollbacks=a.nundo,
                final_source=sha((folder/"latest.safetensors").read_bytes()),
                eligible=sum(bool(r["eligible"]) for r in selected),
                protocol=sha(Path(__file__).with_name("protocol.json").read_bytes()))
    require(info["final_source"] == DIGESTS["latest.safetensors"], "source changed")
    (out/"summary.json").write_text(json.dumps(info, indent=2, allow_nan=False) + "\n")
    print(json.dumps(info, indent=2))


if __name__ == "__main__":
    main(Path(sys.argv[1]), Path(sys.argv[2]))
