"""Exploratory follow-up to pair_results.json. Fit just the available decision margin."""
import argparse
from hashlib import sha256
import json
from pathlib import Path

import pair_value as p
import pair_measure as m
from quartet import np, ETA, g, A, B, start, finish, ridge_predict
from fit import BLENDS, PENALTIES, inside, balanced

INDEX = np.full(len(p.MENUS), -1, int)
INDEX[p.RECOURSE] = np.arange(len(p.RECOURSE))
assert np.all(p.GROUPS[p.RECOURSE, 1:] > 0)


def augment(x, z):
    data = np.column_stack([z, x[:, :32], x[:, 142:167], z[:, 142:148] - x[:, 142:148]])
    assert data.shape[1] == 280
    return data


def observations(net, prep, row):
    _, words, _, audio, video = row
    x, h, ad, _, draft = start(net, prep, words, audio[:, :12], video[:, :3])
    z, _, _ = finish(net, prep, words, audio[:, :20], video[:, :5], h, ad, draft)
    return augment(x, z)


def ordered(ids):
    i = inside(ids, 2)
    return np.vstack([i, i[:, ::-1]])


def gaps(values):
    i, j = p.MENUS[p.RECOURSE].T
    return values[:, i] - values[:, j]


def pair_data(row, mid, inputs):
    ids, _, _, truth, _ = row
    idx = ordered(ids)
    actor = ids[idx[:, 0]]
    early = np.c_[np.zeros(len(ids)), mid][idx]
    y = p.sums(truth[idx])
    x = inputs[idx].reshape(-1, 560)
    return x, gaps(y), actor, early, y, balanced(actor)


def model(train, dev):
    x, y, ids = train[:3]
    u, t, people = dev[:3]
    system = p.factors(x, y, ids)
    scores = [balanced(people) @ ((ridge_predict(u, p.solve(system, lam)) - t) ** 2)
              for lam in PENALTIES]
    lam = PENALTIES[np.argmin(scores, axis=0)]
    fit = p.solve(system, lam)
    oof = np.zeros_like(y)
    for fold in range(6):
        keep = ids % 6 != fold
        sub = p.solve(p.factors(x[keep], y[keep], ids[keep]), lam)
        oof[~keep] = ridge_predict(x[~keep], sub)
    return fit, oof, ridge_predict(u, fit), lam.tolist()


def signed_table(gap, posterior, truth, weights):
    cuts = np.zeros((len(p.MENUS), p.BINS - 1))
    correction = np.zeros((len(p.MENUS), p.BINS))
    for j, k in enumerate(p.RECOURSE):
        reward = ((posterior[:, j] >= 0).astype(float) - (gap[:, j] >= 0)) * truth[:, j]
        cuts[k] = np.quantile(abs(gap[:, j]), np.arange(1, p.BINS) / p.BINS)
        bins = np.searchsorted(cuts[k], abs(gap[:, j]), side="right")
        base = weights @ reward
        mass = np.bincount(bins, weights=weights, minlength=p.BINS)
        numerator = np.bincount(bins, weights=weights * reward, minlength=p.BINS)
        correction[k] = (numerator + base / p.BINS) / (mass + 1. / p.BINS)
    return dict(cuts=cuts, correction=correction)


def calibrate(train, dev, z, u):
    gap = gaps(p.sums(train[3]))
    val = gaps(p.sums(dev[3]))
    records = []
    tables = []
    for level in BLENDS:
        table = signed_table(gap, gap + level * (z - gap), train[1], train[5])
        tables.append(table)
        _, options = p.first(dev[3], table, BLENDS)
        post = val + level * (u - val)
        rows = np.arange(len(val))
        scores = []
        for groups in options.T:
            # Singleton menus repeat the same route in both slots.
            choose = p.MENUS[groups, (post[rows, INDEX[groups]] < 0).astype(int)]
            scores.append(float(-.5 * (dev[5] @ dev[4][rows, choose])))
        records.append(scores)
    return records, tables


def fit(net, prep, train, dev):
    if min(train[0]) < 0 or max(train[0]) >= 48 or min(dev[0]) < 48 or max(dev[0]) >= 64:
        raise ValueError("fit or development actor boundary")
    tr, val = p.sample(net, prep, train), p.sample(net, prep, dev)
    mid, x, u, _ = p.select(tr, val, False)
    late, _, _, _ = p.select(tr, val, True)
    a = pair_data(tr, x, observations(net, prep, train))
    b = pair_data(val, u, observations(net, prep, dev))
    joint, cross, held, lam = model(a, b)
    scores, tables = calibrate(a, b, cross, held)
    policy = dict(mid=mid, late=late, joint=joint, joint_rule=recommend, tables=tables)
    return policy, dict(dev=scores, ridge=lam, generator=g.hash_model(net))


def recommend(policy, scores, group, action, active, x, z, mac):
    candidates = p.MENUS[group]
    result = candidates[:, 0].copy()
    replace = p.COUNTS[group] == 2
    both = replace[active // 2]
    if both.any():
        features = augment(x[active[both]], z[both]).reshape(-1, 560)
        model = policy["joint"]
        cols = INDEX[group[replace]]
        assert np.all(cols >= 0) and len(features) == len(cols)
        z0 = np.clip((features - model["mu"]) / model["sd"], -6., 6.)
        # One row-specific 560-vector, one scalar per request pair.
        future = np.einsum("ij,ij->i", z0, model["w"][:, cols].T) + model["b"][cols]
        mac[active[both]] += features.shape[1] // 2
        current = p.sums(np.c_[np.zeros(len(scores)), scores].reshape(-1, 2, 17))
        r = np.flatnonzero(replace)
        i, j = candidates[replace].T
        prior = current[r, i] - current[r, j]
        predicted = prior + policy["level"] * (future - prior)
        result[r] = np.where(predicted < 0., j, i)

    # Singleton menus use the original readout and mask all unavailable choices.
    late = policy["late"]
    for a in range(1, 5):
        local = (~both) & (action[active] == a)
        if local.any():
            cols = slice((a - 1) * 5, a * 5)
            model = dict(late, w=late["w"][:, cols], b=late["b"][cols])
            values = ridge_predict(z[local][:, p.LATE], model)
            assert np.isfinite(values).all()
            mac[active[local]] += model["w"].size
    return result


def select_global(policies, stats):
    grid = np.mean([stats[k]["dev"] for k in policies], axis=0)
    level = int(grid[:, 0].argmin())
    blend = int(grid[level].argmin())
    for key, policy in policies.items():
        policy["table"] = policy.pop("tables")[level]
        policy["level"] = float(BLENDS[level])
        policy["blend"] = float(BLENDS[blend])
        stats[key]["digest"] = g.hash_model({field + k: v for field in ("mid", "late", "table", "joint")
                                             for k, v in policy[field].items()})
    return dict(grid=BLENDS.tolist(), dev_minus_stop=grid.tolist(),
                late=float(BLENDS[level]), first=float(BLENDS[blend]))


def summary(row, original, outcomes, reports):
    new = m.summary(row, outcomes, reports)
    assert new["actual_linear_mac_each"] == original["actual_linear_mac_each"]
    assert new["price_counts"] == original["price_counts"]
    before = np.asarray(original["actor_moments"])
    after = np.asarray(new["actor_moments"])
    np.testing.assert_allclose(before[:, [0, 4]], after[:, [0, 4]], atol=1.e-12, rtol=0.)
    data = np.column_stack([before[:, :3], after[:, 1:3]])
    names = "ABCDE"
    mid = np.log(data.mean(0)) / ETA
    draws = np.random.default_rng(4112026).integers(len(data), size=(20000, len(data)))
    boot = np.log(data[draws].mean(1)) / ETA
    estimates = {}
    for label in ("D-B", "D-A", "E-A", "E-D", "E-C"):
        i, j = names.index(label[0]), names.index(label[-1])
        estimates[label] = [float(mid[i] - mid[j]), *np.quantile(boot[:, i] - boot[:, j], [.025,.975]).tolist()]
    counts = {k.replace("B_", "D_").replace("C_", "E_").replace("_B", "_D"): val
              for k, val in new["counts"].items() if "_U_" not in k}
    return dict(n=new["n"], actors=new["n_actors"], changes=counts,
                linear_mac_each=new["actual_linear_mac_each"], max_error=new["max_error"],
                ns=dict(zip("ADE", (new["ns"][k] for k in "ABC"))),
                CE=dict(zip(names, mid.tolist())), differences=estimates,
                actor_moments=data.tolist())


def run(cache, extra, folder, previous):
    train, dev, ref, add = m.load(cache, extra)
    models = m.frozen(folder)
    original = json.loads(previous.read_text())
    policies, stats = {}, {}
    for key, (net, prep) in models.items():
        policies[key], stats[key] = fit(net, prep, train, dev)
        assert stats[key]["generator"] == original["fitted"][key]["generator"]
    selection = select_global(policies, stats)
    result = dict(exploratory=True, calibration=selection, fitted=stats,
                  baseline_sha256=sha256(previous.read_bytes()).hexdigest())
    for label, row in (("additional", add), ("reference", ref)):
        if min(row[0]) < 64 or max(row[0]) > 90:
            raise ValueError("assessment actor boundary")
        outcomes, reports = {}, {}
        for key, (net, prep) in models.items():
            outcomes[key], reports[key] = m.replay(net, prep, policies[key], row)
        result[label] = summary(row, original[label], outcomes, reports)
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    for arg in ("cache", "extra", "folder", "out"):
        parser.add_argument(arg, type=Path)
    opt = parser.parse_args()
    report = run(opt.cache, opt.extra, opt.folder, Path(__file__).with_name("pair_results.json"))
    opt.out.write_text(json.dumps(report, allow_nan=False, separators=(",", ":")) + "\n")
    print(report["calibration"]["late"], report["calibration"]["first"])
    for label in ("additional", "reference"):
        print(label, report[label]["differences"])

