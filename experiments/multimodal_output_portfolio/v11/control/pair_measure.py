"""Matched spending on the original two-request conditional action set."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import sys
from time import perf_counter_ns

from measure import frozen, load
from quartet import np, ETA, g, PRICE, MAC, BASE, A, B, SEEDS
from fit import calibrate, BLENDS
from pair_value import (fit, deliver, all_paths, ROUTES, PRICES, BUCKET, EXPOSED,
                        GROUPS, GROUP, COUNTS, AVAILABLE, MENUS, START, LIMIT)

ARMS = ("A", "B", "C", "U", "oracle")
CONTRASTS = ((2, 1), (2, 0), (1, 0), (3, 1), (3, 0), (4, 2))


def stream(actors):
    batches = []
    for seed in SEEDS:
        rng = np.random.default_rng(seed)
        for actor in np.unique(actors):
            rows = np.flatnonzero(actors == actor)
            if len(rows) % 2:
                raise ValueError("even number of requests per actor required")
            batches.append(rng.permutation(rows).reshape(-1, 2))
    return np.vstack(batches)


def score(prep, y, output, chosen):
    quality = np.exp(-g.errors(output, y, prep["variance"], False)[0])
    loss = 1. - .15 * quality.sum(1) - .4 * quality.prod(1)
    loss += PRICE * (MAC[ROUTES[chosen].ravel()] - BASE)
    return np.exp(ETA * loss).reshape(-1, 2)


def replay(p, prep, policy, row):
    ids, words, _, sound, video = row
    pairs = stream(ids)
    ix = pairs.ravel()
    args = np.asarray(words)[ix], sound[ix, :20], video[ix, :5]
    outputs, plans, counts, ns = {}, {}, {}, {}
    for arm in ARMS[:-1]:
        t = perf_counter_ns()
        outputs[arm], plans[arm], counts[arm] = deliver(p, prep, policy, arm, *args)
        ns[arm] = perf_counter_ns() - t

    table, target = all_paths(p, prep, row)
    y = [t[ix] for t in target]
    bucket = BUCKET[plans["A"]]
    result, active = [], []
    max_error = 0.
    for arm in ARMS[:-1]:
        chosen = plans[arm]
        actual = score(prep, y, outputs[arm], chosen)
        truth = table[pairs, ROUTES[chosen]]
        np.testing.assert_allclose(actual, truth, atol=1.e-12, rtol=0.)
        np.testing.assert_array_equal(counts[arm].reshape(-1, 2).sum(1), PRICES[bucket])
        max_error = max(max_error, float(abs(truth - actual).max()))
        result.append(actual.mean(1))
        active.append(int(np.sum(A[ROUTES[chosen]] > 0)))
    oracle = np.empty(len(pairs))
    for b in np.unique(bucket):
        rows = pairs[bucket == b]
        costs = [table[rows, route].mean(1) for route in ROUTES[BUCKET == b]]
        oracle[bucket == b] = np.min(costs, axis=0)
    moments = np.column_stack([*result, oracle])
    assert np.all(moments[:, :-1] >= oracle[:, None] - 1.e-12)
    actors = ids[pairs[:, 0]]
    assert np.all(actors == ids[pairs[:, 1]])
    per_actor = np.vstack([moments[actors == k].mean(0) for k in np.unique(ids)])
    a, b, c, u = [plans[key] for key in ARMS[:-1]]
    np.testing.assert_array_equal(GROUP[a], GROUP[b])
    assert np.all(EXPOSED[bucket[GROUP[c] != GROUP[b]]])
    assert np.all(EXPOSED[bucket[GROUP[u] != GROUP[b]]])
    counts_by_case = dict(pairs=len(a), exposed=int(np.sum(EXPOSED[bucket])),
        B_has_recourse=int(np.sum(COUNTS[GROUP[b]] == 2)),
        C_has_recourse=int(np.sum(COUNTS[GROUP[c]] == 2)),
        first_pairs_C_B=int(np.sum(GROUP[c] != GROUP[b])),
        first_pairs_U_B=int(np.sum(GROUP[u] != GROUP[b])),
        first_requests_C_B=int(np.sum(A[ROUTES[c]] != A[ROUTES[b]])),
        first_requests_U_B=int(np.sum(A[ROUTES[u]] != A[ROUTES[b]])),
        late_requests_B_A=int(np.sum(B[ROUTES[b]] != B[ROUTES[a]])),
        C_better_B=int(np.sum(result[2] < result[1] - 1.e-12)),
        C_worse_B=int(np.sum(result[2] > result[1] + 1.e-12)))
    return per_actor, dict(counts=counts_by_case, active=active, ns=ns, max_error=max_error,
                           prices=np.bincount(bucket, minlength=len(PRICES)),
                           mac=int(PRICES[bucket].sum()))


def difference(m):
    ce = np.log(m) / ETA
    return {ARMS[i] + "-" + ARMS[j]: ce[..., i] - ce[..., j] for i, j in CONTRASTS}


def summary(row, matrix, reports):
    means = np.stack(list(matrix.values())).mean(0)
    avg = means.mean(0)
    rng = np.random.default_rng(4112026)
    boot = rng.integers(len(means), size=(20000, len(means)))
    samples = difference(means[boot].mean(1))
    effects = {k: [float(v), *np.quantile(samples[k], [.025, .975]).tolist()]
               for k, v in difference(avg).items()}
    per_model = {k: {j: float(v) for j, v in difference(m.mean(0)).items()}
                 for k, m in matrix.items()}
    counts = {k: sum(r["counts"][k] for r in reports.values())
              for k in next(iter(reports.values()))["counts"]}
    active = np.sum([r["active"] for r in reports.values()], axis=0).tolist()
    ns = {k: sum(r["ns"][k] for r in reports.values()) for k in ARMS[:-1]}
    prices = np.sum([r["prices"] for r in reports.values()], axis=0)
    spend = sum(r["mac"] for r in reports.values())
    assert spend == int(PRICES @ prices)
    assert int(prices.sum()) == counts["pairs"]
    assert int(prices @ EXPOSED) == counts["exposed"]
    return dict(n=len(row[0]), n_actors=len(means), counts=counts,
                active=dict(zip(ARMS[:-1], active)), ns=ns, price_counts=prices.tolist(),
                actor_moments=means.tolist(), CE=dict(zip(ARMS, (np.log(avg) / ETA).tolist())),
                differences=effects, per_model=per_model, actual_linear_mac_each=spend,
                max_error=max(r["max_error"] for r in reports.values()))


def run(cache, extra, folder):
    train, dev, ref, add = load(cache, extra)
    models = frozen(folder)
    policies, stats = {}, {}
    for key, (p, prep) in models.items():
        policies[key], stats[key] = fit(p, prep, train, dev)
        stats[key]["generator"] = g.hash_model(p)
        stats[key]["preparation"] = g.hash_model(prep)
        stats[key]["controller"] = g.hash_model({
            kind + name: val for kind in ("mid", "late", "table")
            for name, val in policies[key][kind].items()})
    # Development cost is mean chosen moment minus stop-all moment.
    calib = calibrate(policies, stats)
    calib["dev_minus_stop"] = calib.pop("moments")
    result = dict(calibration=calib, fitted=stats, prices=PRICES.tolist(), active_start=START,
                  limit=LIMIT, menus_per_price=[len(k) for k in AVAILABLE],
                  routes=len(ROUTES), menus=len(MENUS), exposed=EXPOSED.tolist(),
                  python=sys.version.split()[0], numpy=np.__version__,
                  design_sha256=sha256(Path(__file__).with_name("PAIR_DESIGN.md").read_bytes()).hexdigest())
    for label, row in (("additional", add), ("reference", ref)):
        if min(row[0]) < 64 or max(row[0]) > 90:
            raise ValueError("assessment actor boundary")
        outcomes, reports = {}, {}
        for key, (p, prep) in models.items():
            outcomes[key], reports[key] = replay(p, prep, policies[key], row)
        result[label] = summary(row, outcomes, reports)
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    for arg in ("cache", "extra", "folder", "out"):
        parser.add_argument(arg, type=Path)
    opt = parser.parse_args()
    report = run(opt.cache, opt.extra, opt.folder)
    opt.out.write_text(json.dumps(report, allow_nan=False, separators=(",", ":")) + "\n")
    print(report["calibration"])
    for label in ("additional", "reference"):
        print(label, report[label]["differences"], report[label]["counts"])

