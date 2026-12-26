"""Frozen finite-pool challenge on unmodified E6 worlds."""
import hashlib
import json
import math
import multiprocessing as mp
import time
import sys
from collections import Counter
from pathlib import Path
from planner import (HERE, np, store, KIND, OBS, forward, BUDGETS, METHODS, make_search,
                     silent_subset, plan, aliases, nearest)
import inverse
from storage import replace, weights
from stress import s, case_input, equal, digest

SEED, STRIDE, N = 838211573, 35603, 64
GROUPS = ("clean", "single", "random_double", "zero", "flat", "root_alias", "mixed_alias")
PIN = "185603c30ab3230f734e78c105629d4252b8c4b77c038b4eaab636904b00b0be"


def dose(rng, n):
    return rng.choice([-1, 1], n)*rng.integers(inverse.A, inverse.B+1, n)


def shift(p, key, ix, d):
    assert inverse.A <= abs(d) <= inverse.B
    return replace(p, (key, ix, inverse.corrupt(p[key][ix], d, KIND)), KIND)


def hide_one(p, cal, label, rng):
    """Injection generator. Access limited to the clean copy and its calibration."""
    if label == "zero":
        possible = np.flatnonzero((cal == 0).all(0))
        if not len(possible):
            return
        ix = int(rng.integers(len(p["b1"]))), int(rng.choice(possible))
        return ix, int(dose(rng, 1)[0])
    if label == "random_double":
        ix = tuple(int(rng.integers(k)) for k in p["w1"].shape)
        return ix, int(dose(rng, 1)[0])
    assert label == "flat"
    u, j = np.indices(p["w1"].shape).reshape(2, -1)
    use = np.count_nonzero(cal, axis=0)[j] >= 4
    u, j = u[use], j[use]
    d = dose(rng, len(u))
    r = inverse.corrupt(p["w1"][u, j], d, KIND)
    active = silent_subset(make_search(p, cal), u, j, r)
    if not len(active):
        return
    v = int(rng.choice(active))
    return (int(u[v]), int(j[v])), int(d[v])


def hide_pair(p, cal, rng):
    """Find an excited, proportional alias by calibration alone. No pool inputs."""
    pairs = aliases(cal)
    target = forward(p, cal, KIND)[0]
    n = len(p["b1"])
    for flat in rng.permutation(len(pairs)*n):
        pair, u = divmod(int(flat), n)
        i, j, alpha = pairs[pair]
        # x_j=alpha*x_i. Need d_i + alpha*d_j = 0.
        lo = max(inverse.A, math.ceil(inverse.A/abs(alpha)))
        hi = min(inverse.B, math.floor(inverse.B/abs(alpha)))
        step = 2 if abs(alpha) == .5 else 1
        dj = int(rng.integers(math.ceil(lo/step), hi//step+1))*step*int(rng.choice([-1, 1]))
        di = int(-alpha*dj)
        assert di + alpha*dj == 0
        q = shift(shift(p, "w1", (u, i), di), "w1", (u, j), dj)
        if np.array_equal(forward(q, cal, KIND)[0], target):
            return q, ((u, i), di, (u, j), dj)


def inject(p, cal, label, rng):
    if label == "clean":
        return p, ()
    if label.endswith("_alias"):
        return hide_pair(p, cal, rng)
    visible = shift(p, "b2", (3,), 1 << 16)
    if label == "single":
        return visible, ()
    extra = hide_one(p, cal, label, rng)
    if extra is None:
        return
    ix, d = extra
    q = shift(visible, "w1", ix, d)
    if label != "random_double":
        assert np.array_equal(forward(q, cal, KIND)[0], forward(visible, cal, KIND)[0])
    return q, extra


def proposal(q, cal, observed):
    status, choices = inverse.solve(q, cal, observed, KIND, OBS)
    if status == "silent":
        return status, q
    if status != "unique":
        return status, None
    t = replace(q, choices[0][0], KIND)
    assert np.array_equal(forward(t, cal, KIND)[0], observed)
    return status, t


def prepare(seed, p, x):
    """All policy choices for all arms are frozen before scoring held-out outputs."""
    pool = x[96:]
    order = np.random.default_rng(seed+40321).permutation(len(pool))
    result = {}
    for g, label in enumerate(GROUPS):
        cal = x[:16] if label == "root_alias" else x[:32]
        case = inject(p, cal, label, np.random.default_rng(seed+97*(g+1)))
        if case is None:
            result[label] = ("absent", None)
            continue
        q, trace = case
        status, t = proposal(q, cal, forward(p, cal, KIND)[0])
        if t is None:
            result[label] = (status, None)
            continue
        start = time.process_time_ns()
        choices, stats = plan(t, cal, pool, order)
        cpu = (time.process_time_ns()-start)/1e6
        result[label] = status, (t, choices, trace, stats, cpu)
    return result


def score(label, record, p, pool, truth, test, held, legal):
    status, run = record
    if run is None:
        return dict(status=status)
    t, choices, trace, stats, cpu = run
    wrong = not equal(t, p)
    if label in ("clean", "single"):
        assert not wrong
    else:
        assert wrong
    changed = (forward(t, pool, KIND)[0] != truth).any(1)
    test_pred = forward(t, test, KIND)[0]
    drift = (test_pred != held).any(1)
    action_miss = s.action(test_pred.astype(float), legal) != s.action(held.astype(float), legal)
    assert wrong or not (changed.any() or drift.any())
    # Evaluation-only certificate for the *actual* additional direction.
    certified = np.zeros(len(pool), dtype=bool)
    if len(trace) == 2 and status == "unique":
        (u, j), d = trace
        fixed = t["w1"][u, j]
        if inverse.corrupt(p["w1"][u, j], d, KIND) == fixed:
            r = nearest(np.array([fixed]), np.array([np.sign(d)]))[0]
            trial = replace(t, ("w1", (u, j), r), KIND)
            actual = replace(t, ("w1", (u, j), p["w1"][u, j]), KIND)
            if equal(actual, p):
                certified = (forward(trial, pool, KIND)[0] != forward(t, pool, KIND)[0]).any(1)
                assert not np.any(certified & ~changed)
    first_hit = lambda mask, ids: next((i+1 for i, j in enumerate(ids) if mask[j]), 0)
    return dict(status=status, wrong=wrong, hits={k:first_hit(changed, v) for k,v in choices.items()},
                certified=first_hit(certified, choices["joint"]), available=int(changed.sum()),
                test_rows=int(drift.sum()), test_actions=int(action_miss.sum()), stats=stats,
                cpu=cpu, trace=trace, orders={k:a.tolist() for k,a in choices.items()})


def run_one(seed):
    base, _, _, _, x, mask = case_input(seed, "clean")
    p = weights(base, KIND)
    x = store(x, KIND)
    records = prepare(seed, p, x)
    pool, test = x[96:], x[32:96]
    assert len(pool) == 128 and len(test) == 64
    truth = forward(p, pool, KIND)[0]
    held = forward(p, test, KIND)[0]
    return dict(seed=seed, input_hash=hashlib.sha256(x.astype("<f4").tobytes()).hexdigest(),
                groups={k:score(k, v, p, pool, truth, test, held, mask[32:96])
                        for k,v in records.items()})


def summarize(rows, label):
    group = [r["groups"][label] for r in rows]
    valid = [r for r in group if "wrong" in r]
    total = Counter()
    for r in valid:
        total.update(r["stats"])
    challenge = [r for r in valid if r["wrong"]]
    summary = dict(n=len(group), status=dict(Counter(r["status"] for r in group)),
        submitted=len(valid), wrong_before_probe=len(challenge),
        pool_blind=sum(r["available"] == 0 for r in challenge),
        test_visible=sum(r["test_rows"] > 0 for r in challenge),
        blind_test_visible=sum(r["available"] == 0 and r["test_rows"] > 0 for r in challenge),
        action_visible=sum(r["test_actions"] > 0 for r in challenge),
        mean_cpu_ms=round(sum(r["cpu"] for r in valid)/len(valid), 4) if valid else None,
        events_total=total, budgets={})
    for b in BUDGETS:
        hit = lambda r, name: 0 < r["hits"][name] <= b
        methods = {}
        for name in METHODS:
            misses = [r for r in challenge if not hit(r, name)]
            methods[name] = dict(miss=len(misses),
                test_visible_miss=sum(r["test_rows"] > 0 for r in misses),
                test_drift_rows=sum(r["test_rows"] for r in misses),
                test_action_miss=sum(r["test_actions"] for r in misses),
                false_alarm=sum(not r["wrong"] and hit(r, name) for r in valid))
        wins = sum(hit(r, "joint") and not hit(r, "random") for r in challenge)
        losses = sum(not hit(r, "joint") and hit(r, "random") for r in challenge)
        pvalue = sum(math.comb(wins+losses, k) for k in range(wins, wins+losses+1)) / 2**(wins+losses)
        expected = sum(math.comb(128-r["available"], b)/math.comb(128, b) for r in challenge)
        summary["budgets"][b] = dict(methods=methods, random_expected_miss=round(expected, 5),
            joint_only=wins, random_only=losses, paired_p_one_sided=pvalue,
            endpoint_certified_hits=sum(0 < r["certified"] <= b for r in challenge))
    return summary


def pack(rows, filename):
    """Compact per-seed verification record. No raw checkpoint words or labels."""
    out = {}
    for label in GROUPS:
        group = [row["groups"][label] for row in rows]
        out[label] = dict(status="".join("n" if r["status"] == "absent" else r["status"][0] for r in group),
            planted=[r.get("trace", None) for r in group],
            joint_plan=[r["orders"]["joint"] if "orders" in r else None for r in group],
            pool_hits=[r.get("available", -1) for r in group],
            held_drift=[r.get("test_rows", -1) for r in group],
            held_actions=[r.get("test_actions", -1) for r in group],
            first_hit={k:"".join(str(r["hits"][k]) if "hits" in r else "-" for r in group)
                       for k in METHODS})
    filename.write(json.dumps(out, separators=(",", ":"))+"\n")


def main():
    assert digest(HERE / "PROTOCOL.md") == PIN
    files = ["PROTOCOL.md", "planner.py", "experiment_blind.py",
             "../numeric_e6/inverse.py", "../numeric_e6/storage.py", "../numeric_e6/stress.py",
             "../circuit_e6/study.py", "../neuron_evidence/experiment.py",
             "../neuron_evidence/guard.py", "../neuron_evidence/pinned.sha256"]
    hashes = {f:digest(HERE/f) for f in files}
    seeds = [SEED+STRIDE*(i+1) for i in range(N)]
    with mp.get_context("fork").Pool(2) as workers:
        rows = list(workers.imap(run_one, seeds))
    result = {g:summarize(rows, g) for g in GROUPS}
    for row in rows:
        for r in row["groups"].values():
            r.pop("cpu", None)
    if len(sys.argv) == 2:
        with (HERE / sys.argv[1]).open("x") as f:
            pack(rows, f)
    print(json.dumps(dict(seed=SEED, stride=STRIDE, cases=N, hashes=hashes, numpy=np.__version__,
        deterministic_sha256=hashlib.sha256(json.dumps(rows, sort_keys=True).encode()).hexdigest(),
        results=result), indent=1, allow_nan=False))


if __name__ == "__main__":
    main()
