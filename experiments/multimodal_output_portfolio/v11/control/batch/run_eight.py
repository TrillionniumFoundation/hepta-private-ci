"""Exact empirical eight-request evaluation, with a separate label-free planner."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
from time import perf_counter_ns

import eight as e
from eight import s, p, q, A, B, g, np
from measure import frozen, load

ARMS = ("A", "Q", "F", "G", "H", "oracle")
EFFECTS = ("Q-A", "F-Q", "F-A", "G-F", "H-G", "H-F", "H-A", "oracle-H")


def replay(engine, net, prep, policy, row):
    actors, words, _, audio, video = row
    batch = e.stream(actors)
    ix = batch.ravel()
    inputs = np.asarray(words)[ix], audio[ix, :20], video[ix, :5]
    # Plan from A's own middle projection. Other arms rebuild that projection
    # and verify equality. Exactly one forward pass per arm, including A.
    info = e.prepare(engine, net, prep, policy, inputs[0], inputs[1][:, :12], inputs[2][:, :3])
    output, paths, mac, late_ns, wall_ns = {}, {}, {}, {}, {}
    for arm in ARMS[:-1]:
        t = perf_counter_ns()
        cache = info.pop("cached", None)
        output[arm], paths[arm], mac[arm], late_ns[arm] = e.deliver(
            net, prep, policy, info, arm, *inputs, cached=cache)
        wall_ns[arm] = perf_counter_ns() - t + (info["prefix_ns"] if cache else 0)

    all_m, y = p.all_paths(net, prep, row)
    y = [v[ix] for v in y]
    price = info["price"]
    served = []
    max_error = 0.
    for arm in ARMS[:-1]:
        np.testing.assert_array_equal(mac[arm].reshape(-1, 8).sum(1), price)
        quality = np.exp(-g.errors(output[arm], y, prep["variance"], False)[0])
        loss = 1. - .15 * quality.sum(1) - .4 * quality.prod(1)
        loss += q.PRICE * (q.MAC[paths[arm].ravel()] - q.BASE)
        value = np.exp(q.ETA * loss).reshape(-1, 8)
        max_error = max(max_error, float(abs(value - all_m[batch, paths[arm]]).max()))
        assert max_error < 1.e-12
        served.append(value.mean(1))
    oracle = e.convolution(all_m[batch], price, maximize=False) / 8.
    costs = np.column_stack([*served, oracle])
    assert np.all(costs[:, :-1] >= oracle[:, None] - 1.e-12)
    who = actors[batch[:, 0]]
    assert np.all(actors[batch] == who[:, None])
    means = np.vstack([costs[who == actor].mean(0) for actor in np.unique(actors)])
    a, four, f, post, h = [paths[arm] for arm in ARMS[:-1]]
    assert np.array_equal(A[f], A[post])
    charges = mac["F"].reshape(-1, 2, 4).sum(2)
    before = mac["A"].reshape(-1, 2, 4).sum(2)
    counts = dict(groups=len(batch), F_A_changed=int(np.sum(np.any(f != a, axis=1))),
                  F_Q_changed=int(np.sum(np.any(f != four, axis=1))),
                  F_moved_between_halves=int(np.sum(charges[:, 0] != before[:, 0])),
                  F_over_four_cap=int(np.sum(charges.max(1) > 320000)),
                  G_F_late=int(np.sum(B[post] != B[f])),
                  H_G_first=int(np.sum(A[h] != A[post])),
                  H_G_groups=int(np.sum(np.any(A[h] != A[post], axis=1))),
                  H_better_G=int(np.sum(costs[:, 4] < costs[:, 3] - 1.e-12)),
                  H_worse_G=int(np.sum(costs[:, 4] > costs[:, 3] + 1.e-12)),
                  full_candidates=int(info["counts"][:, 0].sum()),
                  split_candidates=int(info["counts"][:, 1].sum()),
                  first_candidates=int(info["counts"][:, 2].sum()))
    return means, dict(counts=counts, linear_mac=int(price.sum()), planning_ns=info["plan_ns"],
                       late_ns=late_ns, wall_ns=wall_ns, max_output_error=max_error,
                       max_frontier_error=info["error"])


def effects(matrix):
    ce = np.log(matrix) / q.ETA
    return {k: ce[..., ARMS.index(k.split("-")[0])] - ce[..., ARMS.index(k.split("-")[1])]
            for k in EFFECTS}


def summary(row, matrix, reports):
    means = np.mean(list(matrix.values()), axis=0)
    indices = np.random.default_rng(4112026).integers(len(means), size=(20000, len(means)))
    samples = effects(means[indices].mean(1))
    estimate = effects(means.mean(0))
    intervals = {k: [float(v), *np.quantile(samples[k], [.025, .975]).tolist()]
                 for k, v in estimate.items()}
    per_model = {k: {j: float(v) for j, v in effects(data.mean(0)).items()}
                 for k, data in matrix.items()}
    totals = {kind: {key: sum(r[kind][key] for r in reports.values())
                     for key in next(iter(reports.values()))[kind]}
              for kind in ("counts", "late_ns", "wall_ns")}
    return dict(n=len(row[0]), n_actors=len(means), actor_moments=means.tolist(),
                CE=dict(zip(ARMS, (np.log(means.mean(0)) / q.ETA).tolist())),
                differences=intervals, per_model=per_model,
                actual_linear_mac_each=sum(r["linear_mac"] for r in reports.values()),
                planning_ns=sum(r["planning_ns"] for r in reports.values()),
                max_output_error=max(r["max_output_error"] for r in reports.values()),
                max_frontier_error=max(r["max_frontier_error"] for r in reports.values()),
                **totals)


def run(engine, cache, extra, folder):
    train, dev, ref, add = load(cache, extra)
    models = frozen(folder)
    policies, stats = {}, {}
    for key, (net, prep) in models.items():
        policy = e.fit(net, prep, train, dev)
        policies[key] = policy
        stats[key] = dict(generator=g.hash_model(net), digest=g.hash_model({
            **{"mid" + k: v for k, v in policy["mid"].items()},
            **{"late" + k: v for k, v in policy["late"].items()},
            "signal": policy["shocks"][0], "outcome": policy["shocks"][1]}))
    result = dict(calibration=dict(inherited=1.), fitted=stats, numpy=np.__version__,
                  design_sha256=sha256(Path(__file__).with_name("EIGHT_DESIGN.md").read_bytes()).hexdigest())
    for label, row in (("additional", add), ("reference", ref)):
        if min(row[0]) < 64 or max(row[0]) > 90:
            raise ValueError("assessment actor boundary")
        matrix, reports = {}, {}
        for key, (net, prep) in models.items():
            matrix[key], reports[key] = replay(engine, net, prep, policies[key], row)
        result[label] = summary(row, matrix, reports)
        print(label, result[label]["differences"], flush=True)
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    for arg in ("cache", "extra", "folder", "out"):
        parser.add_argument(arg, type=Path)
    opt = parser.parse_args()
    with e.compile_solver() as engine:
        report = run(engine, opt.cache, opt.extra, opt.folder)
    opt.out.write_text(json.dumps(report, allow_nan=False, separators=(",", ":")) + "\n")

