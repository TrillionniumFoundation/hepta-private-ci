"""Calibrate with training and validation actors. Audit locked laws externally."""
from history import (c, np, m, Path, sys, json, V10, augment, residual_bank, PARAM,
                     scale, weights, LIMIT, batches, score_batch, grid, fit, predict,
                     references, read_history)
import affine
from itertools import chain


def observed(cache, extra, folder=None, expected=None):
    bags = augment(cache, extra)
    sources, _ = m.load_cache(cache)
    plus, _ = m.load_cache(cache, extra)
    more, ident = read_history(folder, expected)
    both = {}
    coverage = {}
    for mode in ("neutral", "original", "archive"):
        if mode == "archive" and not more:
            continue
        both[mode], coverage[mode] = [], []
        for k, (a, x, _, _) in enumerate(bags):
            source = sources[min(k, 2)]
            extra_words = set(plus[-1][1]) if k > 1 else set()
            refs, cov = references(source, a, mode, more, extra_words)
            np.testing.assert_allclose([v[0, 3, :5].mean(0).ravel() for _, v in refs],
                                       x[:, 182:282], atol=1.e-12)
            np.testing.assert_allclose([s[0, 3, :20].mean(0) for s, _ in refs],
                                       x[:, 142:182], atol=1.e-12)
            both[mode].append(refs)
            coverage[mode].append(cov)
    return bags, both, coverage, ident


def profile(scores, actor, base=None):
    h = scores[:, 0]
    above = h > LIMIT
    residual = np.maximum(h - LIMIT, 0.)
    grouped = c.average(np.column_stack([scores, above, residual]), actor)
    avg = grouped.mean(0)
    stats = dict(n=len(actor), actors=len(grouped), H=float(avg[0]), R=float(np.log(avg[1])/m.ETA),
                 above=int(above.sum()), actors_above=int((grouped[:, 2]>0).sum()),
                 rate=float(avg[2]), excess=float(avg[3]), worst=float(h.max()))
    if base is not None:
        old = c.average(np.column_stack([base, base[:, 0]>LIMIT,
                                         np.maximum(base[:, 0]-LIMIT, 0.)]), actor)
        ids = np.random.default_rng(314177).integers(len(grouped), size=(9999,len(grouped)))
        def bootstrap(v):
            means = v[ids].mean(1)
            means[:, 1] = np.log(means[:, 1])/m.ETA
            return means
        dif = bootstrap(grouped)-bootstrap(old)
        stats.update(fixed=int((~above & (base[:, 0]>LIMIT)).sum()),
                     regressed=int((above & (base[:, 0]<=LIMIT)).sum()),
                     paired_delta_ci95=dict(zip(("H","R","rate","excess"),
                                                np.quantile(dif,[.025,.975],axis=0).T.tolist(),
                                                strict=True)))
    return stats


def scores(train, centers, bank, spec, seen, target):
    out = []
    w = scale(train)
    for s in batches(seen):
        law = predict(centers, seen[s], bank, spec)
        out.append(score_batch(law, [h[s] for h in target], w))
    return np.concatenate(out)


def select(bags, both, digest):
    tr, dev = bags[:2]
    bank = residual_bank(tr, PARAM)
    lock = dict(history=digest, rules={})
    for mode, (seen, val, *_) in both.items():
        options = []
        for spec in grid():
            center = fit(tr, seen, spec)
            rows = scores(tr, center, bank, spec, val, dev[2])
            stats = profile(rows, dev[0])
            # Locked price of mean overshoot, actor-weighted failure probability
            # and a small variance/entropic tie breaker.
            cost = stats["excess"] + .04*stats["rate"] + .05*(stats["R"]+stats["H"])
            options.append(dict(spec=spec, development=stats, cost=cost))
        lock["rules"][mode] = min(options, key=lambda d:d["cost"])
    return lock


def prior(bags):
    lock = json.loads((V10 / "cap_lock.json").read_text())
    plan = json.loads((V10 / "affine_lock.json").read_text())["plans"]["camera_gated"]
    models = affine.train_gate(bags[0]), affine.train_direction(bags[0])
    rows = []
    for group, count in zip(bags[2:], [37,15], strict=True):
        raw = affine.build(bags[0], group, lock, models)
        x = affine.use(raw, plan["expand"], plan["gated"])
        record, _, scores_ = affine.measure(x, np.array(plan["weights"]))
        assert record["above"] == count
        rows.append(scores_)
    return np.concatenate(rows)


def aggregate(scores, actors, base=None):
    records = {}
    for name, ix in (("reference", slice(133)), ("additional", slice(133,None)),
                     ("all", slice(None))):
        ref = None if base is None else base[ix]
        records[name] = profile(scores[ix], actors[ix], ref)
    return records


def assess(bags, both, lock):
    tr, dev = bags[:2]
    bank = residual_bank(tr, PARAM)
    actor = np.concatenate([b[0] for b in bags[2:]])
    y = [np.concatenate(g) for g in zip(bags[2][2],bags[3][2],strict=True)]
    predictions = {}
    for mode, plan in lock["rules"].items():
        seen = both[mode]
        spec = plan["spec"]
        center = fit(tr, seen[0], spec)
        val = scores(tr, center, bank, spec, seen[1], dev[2])
        observed_dev = profile(val, dev[0])
        for k, v in plan["development"].items():
            assert abs(v-observed_dev[k]) < 1.e-10
        context = list(chain(*seen[2:]))
        predictions[mode] = scores(tr, center, bank, spec, context, y)
    baseline = prior(bags)
    results = dict(camera_gated=aggregate(baseline,actor))
    for mode, values in predictions.items():
        results[mode] = aggregate(values, actor, baseline)
    return results


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("cache", type=Path)
    parser.add_argument("extra", type=Path)
    parser.add_argument("--history", type=Path)
    parser.add_argument("--lock", type=Path)
    args = parser.parse_args()
    lock = json.loads(args.lock.read_text()) if args.lock else None
    bags, both, coverage, digest = observed(args.cache,args.extra,args.history,
                                           lock and lock["history"])
    if lock:
        assert lock["history"] == digest
        report = dict(coverage=coverage, results=assess(bags, both, lock))
    else:
        report = select(bags, both, digest)
    print(json.dumps(report, allow_nan=False))
