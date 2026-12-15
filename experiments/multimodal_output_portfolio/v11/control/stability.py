"""Exact finite-population averaging over all within-actor ordered pairs.

Offline sensitivity after seeing V11 results, not an independent test split.
No additional weights or selection rules are fitted beyond the frozen protocols.
"""
import argparse
from hashlib import sha256
from pathlib import Path
import json
import joint_margin as j
from joint_margin import p, m, g, np, ETA, ridge_predict

NAMES = ("A", "B", "C", "D", "E", "lateA", "lateC", "lateE", "locked", "cap")
PAIRS = ("B-A", "C-A", "C-B", "D-A", "D-B", "E-A", "E-D", "E-C",
         "lateA-A", "lateC-C", "lateE-E", "locked-lateE", "cap-locked")
ROOT = Path(__file__).resolve().parent


def exact_moments(table):
    """Mean and covariance of a uniform oriented perfect matching of one actor."""
    n, k, width = table.shape
    if n != k or n < 4 or n % 2 or np.any(table[np.arange(n), np.arange(n)]):
        raise ValueError("zero diagonal, at least four rows, and even sample required")
    total = table.sum((0, 1))
    touch = table.sum(1) + table.sum(0)
    nest = total - touch[:, None] - touch[None, :] + table + table.transpose(1, 0, 2)
    data = table.reshape(-1, width)
    mu = total / (n * (n - 1))
    # Center before accumulating the second moment for numerical stability.
    centered = table - mu
    centered[np.arange(n), np.arange(n)] = 0.
    d = centered.reshape(-1, width)
    same = d.T @ d / (n * (n - 1))
    rest = nest.reshape(-1, width) - (n - 2) * (n - 3) * mu
    disjoint = d.T @ rest / (n * (n - 1) * (n - 2) * (n - 3))
    count = n // 2
    return mu, (same + (count - 1) * disjoint) / count


def completed(groups, late):
    rows = np.arange(len(groups))
    menu = p.MENUS[groups]
    return menu[rows, late[rows[:, None], menu].argmax(1)]


def joint(groups, early, obs, policy):
    r = np.flatnonzero(p.COUNTS[groups] == 2)
    choice = p.MENUS[groups, 0].copy()
    if len(r):
        col = j.INDEX[groups[r]]
        model = policy["joint"]
        # Offline full candidates. Deployment in joint_margin.py uses one column only.
        contrast = ridge_predict(obs[r], model)[np.arange(len(r)), col]
        i, k = p.MENUS[groups[r]].T
        old = early[r, i] - early[r, k]
        post = old + policy["level"] * (contrast - old)
        choice[r] = np.where(post < 0., k, i)
    return choice


def offline(net, prep, policy, revised, row, idx):
    data = p.sample(net, prep, row)
    mid = ridge_predict(data[1], policy["mid"])
    late = ridge_predict(data[2], policy["late"])
    np.testing.assert_array_equal(policy["mid"]["w"], revised["mid"]["w"])
    early, future, _, _ = p.pair_data(data, mid, late)
    prices, later = p.sums(early), p.sums(future)
    assert np.array_equal(idx, j.ordered(data[0]))
    table, _ = p.all_paths(net, prep, row)
    real = .5 * p.sums(table[idx])
    a, plan = p.first(early, policy["table"], [policy["blend"]])
    ref, altered = p.first(early, revised["table"], [revised["blend"]])
    np.testing.assert_array_equal(a, ref)
    b = completed(p.GROUP[a], later)
    c = completed(plan[:, 0], later)
    features = j.observations(net, prep, row)[idx].reshape(-1, 560)
    d = joint(p.GROUP[a], prices, features, revised)
    e = joint(altered[:, 0], prices, features, revised)
    selected = np.column_stack([a, b, c, d, e])
    bucket = p.BUCKET[a]
    assert np.all(p.BUCKET[selected] == bucket[:, None])
    locked = np.empty(len(a))
    for k in np.unique(bucket):
        rows = bucket == k
        locked[rows] = real[rows][:, p.BUCKET == k].min(1)
    late_min = [real[np.arange(len(a))[:, None], p.MENUS[p.GROUP[choice]]].min(1)
                for choice in (a, c, e)]
    out = np.column_stack([real[np.arange(len(a))[:, None], selected], *late_min,
                           locked, real.min(1)])
    assert np.all(out[:, :8] >= locked[:, None] - 1.e-12)
    assert np.all(locked >= out[:, -1] - 1.e-12)
    return out


def estimates(actors, covariance):
    mean = actors.mean(0)
    agg = np.log(mean) / ETA
    draws = np.random.default_rng(4112026).integers(len(actors), size=(20000, len(actors)))
    boot = np.log(actors[draws].mean(1)) / ETA
    noise = {}
    effects = {}
    for pair in PAIRS:
        a, b = [NAMES.index(s) for s in pair.split("-")]
        effects[pair] = [float(agg[a] - agg[b]),
                         *np.quantile(boot[:, a] - boot[:, b], [.025, .975]).tolist()]
        grad = np.zeros(len(mean))
        grad[a], grad[b] = 1. / (ETA * mean[a]), -1. / (ETA * mean[b])
        noise[pair] = float(np.sqrt(max(0., grad @ covariance @ grad)))
    return dict(CE=dict(zip(NAMES, agg.tolist())), differences=effects,
                pairing_sd_delta_method=noise, actor_moments=actors.tolist())


def aggregate(row, data, idx, baseline):
    ids = row[0]
    lookup = np.zeros((len(ids), len(ids), len(NAMES)))
    lookup[idx[:, 0], idx[:, 1]] = data
    sample = m.stream(ids)
    selected = lookup[sample[:, 0], sample[:, 1], :5]
    recovered = []
    means = []
    cov = []
    for actor in np.unique(ids):
        keep = np.flatnonzero(ids == actor)
        block = lookup[keep[:, None], keep]
        est, var = exact_moments(block)
        means.append(est)
        cov.append(var)
        recovered.append(selected[ids[sample[:, 0]] == actor].mean(0))
    mismatch = float(abs(np.asarray(baseline["actor_moments"]) - recovered).max())
    assert mismatch < 1.e-11
    # Independent permutations across actors, averaged over three pairing seeds.
    cov = np.sum(cov, axis=0) / (len(means)**2 * len(m.SEEDS))
    return dict(n=len(ids), ordered_pairs=len(idx), max_replay_error=mismatch,
                **estimates(np.asarray(means), cov))


def run(cache, extra, folder):
    train, dev, ref, add = m.load(cache, extra)
    models = m.frozen(folder)
    source = json.loads((ROOT / "pair_results.json").read_text())
    revised = json.loads((ROOT / "margin_results.json").read_text())
    policies, other, stats = {}, {}, {}
    for key, (net, prep) in models.items():
        policy, _ = p.fit(net, prep, train, dev)
        digest = g.hash_model({kind + name: val for kind in ("mid", "late", "table")
                               for name, val in policy[kind].items()})
        if digest != source["fitted"][key]["controller"]:
            raise ValueError("pair controller changed")
        policy["blend"] = source["calibration"]["selected"]
        policies[key] = policy
        other[key], stats[key] = j.fit(net, prep, train, dev)
    j.select_global(other, stats)
    for key in models:
        if stats[key]["digest"] != revised["fitted"][key]["digest"]:
            raise ValueError("joint controller changed")
    result = dict(exploratory=True, reference_sha256={
        name: sha256((ROOT / name).read_bytes()).hexdigest()
        for name in ("pair_results.json", "margin_results.json")})
    for label, row in (("additional", add), ("reference", ref)):
        idx = j.ordered(row[0])
        data = np.mean([offline(net, prep, policies[key], other[key], row, idx)
                        for key, (net, prep) in models.items()], axis=0)
        result[label] = aggregate(row, data, idx, revised[label])
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    for arg in ("cache", "extra", "folder", "out"):
        parser.add_argument(arg, type=Path)
    opt = parser.parse_args()
    report = run(opt.cache, opt.extra, opt.folder)
    opt.out.write_text(json.dumps(report, allow_nan=False, separators=(",", ":")) + "\n")
    for label in ("additional", "reference"):
        print(label, report[label]["differences"]["E-A"], report[label]["max_replay_error"])

