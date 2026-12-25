"""Matched real-media assessment. Emit only aggregate diagnostics and actor moments."""
from time import perf_counter_ns
from itertools import permutations
from hashlib import sha256
import argparse
import json
import sys
from pathlib import Path

from quartet import (g, np, PRICE, ETA, MAC, BASE, PATHS, GEN, SEEDS,
                     deliver, linear_mac, stream)
from fit import fit, calibrate, all_moments
from run import CLOCKS, name, load, read_checkpoint

ARMS = ("A", "B", "C", "oracle")
CONTRASTS = ((2, 1), (2, 0), (1, 0), (3, 2))


def score(prep, y, output, chosen):
    penalty = g.errors(output, y, prep["variance"], False)[0]
    quality = np.exp(-penalty)
    loss = 1. - .15 * quality.sum(1) - .4 * quality.prod(1)
    loss += PRICE * (MAC[PATHS[chosen.ravel()]] - BASE)
    return np.exp(ETA * loss).reshape(chosen.shape)


def replay(p, prep, policy, sample):
    ids, words, _, sound, video = sample
    batches = np.vstack([stream(ids, seed) for seed in SEEDS])
    ix = batches.ravel()
    args = np.asarray(words)[ix], sound[ix, :20], video[ix, :5]
    # Score only after deployment. Wall time is descriptive, in fixed A–B–C order.
    sets = {}
    timings = {}
    for arm in ARMS[:3]:
        t0 = perf_counter_ns()
        sets[arm] = deliver(p, prep, policy, arm, *args)
        timings[arm] = perf_counter_ns() - t0
    moments, y = all_moments(p, prep, sample)
    target = [v[ix] for v in y]
    realized = []
    error = 0.
    for arm in ARMS[:3]:
        outputs, chosen, mac = sets[arm]
        value = score(prep, target, outputs, chosen)
        table = moments[batches, chosen]
        np.testing.assert_allclose(value, table, rtol=0, atol=1.e-12)
        error = max(error, float(abs(value - table).max()))
        assert mac == len(batches) * linear_mac(policy)
        realized.append(value.mean(1))

    oracle = np.min([moments[batches, perm].mean(1)
                     for perm in permutations(range(4))], axis=0)
    costs = np.column_stack([*realized, oracle])
    assert np.all(costs[:, :3] >= oracle[:, None] - 1.e-12)
    people = ids[batches[:, 0]]
    assert np.all(ids[batches] == people[:, None])
    actors = np.vstack([costs[people == a].mean(0) for a in np.unique(ids)])
    a, b, c = [sets[arm][1] for arm in ARMS[:3]]
    assert np.array_equal(a // 2, b // 2)
    changes = dict(first_C_B=int(np.sum(c // 2 != b // 2)),
                   late_B_A=int(np.sum(a != b)),
                   quartets_C_B=int(np.sum(np.any(c // 2 != b // 2, axis=1))),
                   C_better_B=int(np.sum(realized[2] < realized[1] - 1.e-12)),
                   C_worse_B=int(np.sum(realized[2] > realized[1] + 1.e-12)))
    return actors, dict(group_count=len(batches), changes=changes,
                        linear_mac_per_arm=int(mac), max_error=error, ns=timings)


def contrasts(means):
    ce = np.log(means) / ETA
    return {ARMS[a] + "-" + ARMS[b]: ce[..., a] - ce[..., b] for a, b in CONTRASTS}


def summary(sample, matrix, reports):
    # Shape models x actors x arms. Never resample rows, seeds or permutations.
    data = np.stack(list(matrix.values()))
    means = data.mean(0)
    rng = np.random.default_rng(4112026)
    boot = rng.integers(len(means), size=(20000, len(means)))
    sims = contrasts(means[boot].mean(1))
    effects = contrasts(means.mean(0))
    intervals = {k: [float(v), *np.quantile(sims[k], [.025, .975]).tolist()]
                 for k, v in effects.items()}
    group_count = sum(r["group_count"] for r in reports.values())
    changes = {k: sum(r["changes"][k] for r in reports.values())
               for k in next(iter(reports.values()))["changes"]}
    mac = sum(r["linear_mac_per_arm"] for r in reports.values())
    ns = {arm: sum(r["ns"][arm] for r in reports.values()) for arm in ARMS[:3]}
    by_model = {k: {j: float(v) for j, v in contrasts(m.mean(0)).items()}
                for k, m in matrix.items()}
    return dict(n=len(sample[0]), n_actors=len(means), quartets=group_count,
                actor_moments=means.tolist(), CE=dict(zip(ARMS, (np.log(means.mean(0))/ETA).tolist())),
                differences=intervals, per_model=by_model, changes=changes,
                actual_linear_mac_each=int(mac), ns=ns,
                max_error=max(r["max_error"] for r in reports.values()))


def frozen(folder):
    result = {}
    for clock in CLOCKS:
        path = folder / clock
        rows = json.loads((path / "training.json").read_text())
        for seed in g.SEEDS:
            key = name(clock, "event", seed, ETA)
            p, prep, mode, _ = read_checkpoint(path / ("model-" + key + ".npz"))
            assert mode == "event" and g.hash_model(p) == rows[key]["digest"]
            result[key] = p, prep
    assert len(result) == 10
    return result


def run(cache, extra, folder, development=False):
    train, dev, ref, add = load(cache, extra)
    models = frozen(folder)
    policies, stats = {}, {}
    for k, (p, prep) in models.items():
        policies[k], stats[k] = fit(p, prep, train, dev)
        stats[k]["generator"] = g.hash_model(p)
        stats[k]["preparation"] = g.hash_model(prep)
        stats[k]["controller"] = g.hash_model({part + key: val
            for part in ("mid", "late", "option") for key, val in policies[k][part].items()})
    calib = calibrate(policies, stats)
    cost = {linear_mac(v) for v in policies.values()}
    assert len(cost) == 1
    result = dict(calibration=calib, fitted=stats, linear_mac=cost.pop(),
                  generator_mac=GEN, python=sys.version.split()[0], numpy=np.__version__,
                  design_sha256=sha256(Path(__file__).with_name("DESIGN.md").read_bytes()).hexdigest())
    if development:
        return result
    for label, sample in (("additional", add), ("reference", ref)):
        if min(sample[0]) < 64 or max(sample[0]) > 90:
            raise ValueError("assessment actor boundary")
        outcomes, reports = {}, {}
        for key, (p, prep) in models.items():
            outcomes[key], reports[key] = replay(p, prep, policies[key], sample)
        result[label] = summary(sample, outcomes, reports)
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    for arg in ("cache", "extra", "folder", "out"):
        parser.add_argument(arg, type=Path)
    parser.add_argument("--development", action="store_true")
    opt = parser.parse_args()
    report = run(opt.cache, opt.extra, opt.folder, opt.development)
    opt.out.write_text(json.dumps(report, allow_nan=False, separators=(",", ":")) + "\n")
    print(report["calibration"], report["linear_mac"])
    for label in ("additional", "reference"):
        if label in report:
            print(label, report[label]["differences"], report[label]["changes"])

