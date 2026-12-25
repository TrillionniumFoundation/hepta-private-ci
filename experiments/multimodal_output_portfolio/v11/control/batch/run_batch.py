"""Replay same-price four-request decisions and cross-check all served outcomes."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
from time import perf_counter_ns
import sys

import allocation as s
from allocation import p, A, B, q, np, g, ETA, ridge_predict
from measure import frozen, load
from fit import calibrate

ARMS = ("A", "F", "G", "H", "U", "oracle")
EFFECTS = ("F-A", "G-F", "H-G", "H-F", "H-A", "U-G", "U-F", "oracle-H")


def replay(net, prep, policy, row):
    actors, words, _, audio, video = row
    batch = s.stream(actors)
    index = batch.ravel()
    inputs = np.asarray(words)[index], audio[index, :20], video[index, :5]
    outputs, plans, mac, decision, timings = {}, {}, {}, {}, {}
    for arm in ARMS[:-1]:
        now = perf_counter_ns()
        outputs[arm], plans[arm], mac[arm], decision[arm] = s.deliver(net, prep, policy, arm, *inputs)
        timings[arm] = perf_counter_ns() - now

    # Independent check following service. Neither labels nor other plans enter deliver().
    m, y = p.all_paths(net, prep, row)
    table = m[batch]
    y = [z[index] for z in y]
    x = p.sample(net, prep, row)[1]
    scores = ridge_predict(x, policy["mid"])
    early = np.c_[np.zeros(len(actors)), scores][batch]
    price = mac["A"].reshape(-1, 4).sum(1)
    ok = s.convolution(early, price)
    f = np.take_along_axis(early, plans["F"][:, :, None], axis=2).sum(1).ravel()
    a = np.take_along_axis(early, plans["A"][:, :, None], axis=2).sum(1).ravel()
    assert np.min(f - a) >= -1.e-12
    np.testing.assert_allclose(ok, f, atol=1.e-12, rtol=0.)
    assert np.array_equal(A[plans["F"]], A[plans["G"]])

    realized = []
    error = 0.
    active = {}
    for arm in ARMS[:-1]:
        chosen = plans[arm]
        value = np.exp(-g.errors(outputs[arm], y, prep["variance"], False)[0])
        loss = 1. - .15 * value.sum(1) - .4 * value.prod(1)
        loss += q.PRICE * (q.MAC[chosen.ravel()] - q.BASE)
        got = np.exp(ETA * loss).reshape(-1, 4)
        expect = m[batch, chosen]
        error = max(error, float(abs(expect - got).max()))
        assert error < 1.e-12
        np.testing.assert_array_equal(mac[arm].reshape(-1, 4).sum(1), price)
        active[arm] = int((A[chosen] > 0).sum())
        realized.append(got.mean(1))

    oracle = s.convolution(table, price, maximize=False) / 4.
    costs = np.column_stack([*realized, oracle])
    assert np.all(costs[:, :-1] >= oracle[:, None] - 1.e-12)
    people = actors[batch[:, 0]]
    assert np.all(actors[batch] == people[:, None])
    moments = np.vstack([costs[people == key].mean(0) for key in np.unique(actors)])
    a0, f0, g0, h0, u0 = (plans[k] for k in ARMS[:-1])
    pair_spending = p.COST[f0].reshape(-1, 2, 2).sum(2)
    counts = dict(groups=len(batch), F_A_changed=int(np.any(f0 != a0, axis=1).sum()),
                  F_breaks_pair_cap=int((pair_spending.max(1) > p.LIMIT).sum()),
                  F_improves_objective=int(np.sum(f > a + 1.e-12)),
                  G_F_late=int(np.sum(B[g0] != B[f0])),
                  H_G_first=int(np.sum(A[h0] != A[g0])),
                  U_G_first=int(np.sum(A[u0] != A[g0])),
                  H_G_groups=int(np.any(A[h0] != A[g0], axis=1).sum()),
                  H_better_G=int(np.sum(costs[:, 3] < costs[:, 2] - 1.e-12)),
                  H_worse_G=int(np.sum(costs[:, 3] > costs[:, 2] + 1.e-12)),
                  price_candidates=sum(len(s.MARKET[int(cost)].paths) for cost in price),
                  first_candidates=sum(len(s.MARKET[int(cost)].first) for cost in price))
    stats = dict(counts=counts, actual_linear_mac_each=int(price.sum()), decision_ns=decision,
                 elapsed_ns=timings, active=active, max_output_error=error,
                 max_frontier_error=float(abs(f - ok).max()))
    return moments, stats


def effects(m):
    ce = np.log(m) / ETA
    return {k: ce[..., ARMS.index(k.split("-")[0])] - ce[..., ARMS.index(k.split("-")[1])]
            for k in EFFECTS}


def summary(row, matrix, reports):
    means = np.mean(list(matrix.values()), axis=0)
    boot = np.random.default_rng(4112026).integers(len(means), size=(20000, len(means)))
    samples = effects(means[boot].mean(1))
    estimate = effects(means.mean(0))
    intervals = {k: [float(v), *np.quantile(samples[k], [.025, .975]).tolist()]
                 for k, v in estimate.items()}
    per_model = {k: {j: float(v) for j, v in effects(m.mean(0)).items()}
                 for k, m in matrix.items()}
    totals = {kind: {key: sum(report[kind][key] for report in reports.values())
                     for key in next(iter(reports.values()))[kind]}
              for kind in ("counts", "decision_ns", "elapsed_ns", "active")}
    return dict(n=len(row[0]), n_actors=len(means), actor_moments=means.tolist(),
                CE=dict(zip(ARMS, (np.log(means.mean(0)) / ETA).tolist())),
                differences=intervals, per_model=per_model,
                actual_linear_mac_each=sum(r["actual_linear_mac_each"] for r in reports.values()),
                max_output_error=max(r["max_output_error"] for r in reports.values()),
                max_frontier_error=max(r["max_frontier_error"] for r in reports.values()),
                **totals)


def run(cache, extra, folder):
    train, dev, ref, add = load(cache, extra)
    models = frozen(folder)
    policies, stats = {}, {}
    for key, (net, prep) in models.items():
        policies[key], stats[key] = s.fit(net, prep, train, dev)
        assert policies[key]["shocks"][0].shape == (48, 4, 17)
    calib = calibrate(policies, stats)
    result = dict(calibration=calib, fitted=stats, python=sys.version.split()[0], numpy=np.__version__,
                  design_sha256=sha256(Path(__file__).with_name("DESIGN.md").read_bytes()).hexdigest(),
                  full_routes=len(s.ALL), reachable_routes=int(s.MASK.sum()), prices=len(s.FOUR_COSTS),
                  first_menus=sum(len(market.first) for market in s.MARKET.values()))
    for label, row in (("additional", add), ("reference", ref)):
        if min(row[0]) < 64 or max(row[0]) > 90:
            raise ValueError("assessment actor boundary")
        matrix, reports = {}, {}
        for key, (net, prep) in models.items():
            matrix[key], reports[key] = replay(net, prep, policies[key], row)
        result[label] = summary(row, matrix, reports)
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

