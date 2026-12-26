"""Post hoc stress diagnostics only. Does not alter the frozen decision rule."""
from stress import (mp, np, s, case_input, store, weights, inverse, forward, replace,
                    equal, PROFILES, SEED, STRIDE, HERE, json, add, digest, ARM)
from challenge import detectability
from storage import encode, decode


def matched_tangent(q, x, y, kind, obs):
    raw, h, _ = forward(q, x, kind)
    err = y.astype(float) - store(raw, obs)
    if not np.any(err):
        return q
    h = h.astype(float)
    best = 0.0
    proposal = None
    for h_layer in (False, True):
        feature = np.column_stack([x if h_layer else h, np.ones(len(x))])
        basis = q["w2"].astype(float) if h_layer else np.eye(err.shape[1])
        dh = (1-h*h) if h_layer else np.ones_like(err)
        num = feature.T @ ((err @ basis)*dh)
        den = ((feature**2).T @ (dh**2)) * np.sum(basis*basis, axis=0)
        delta = np.clip(num / np.maximum(den, 1.e-30), -.12, .12)
        gain = 2 * num * delta - den * delta**2
        j, u = np.unravel_index(np.argmax(gain), gain.shape)
        if gain[j, u] > best:
            best = gain[j, u]
            bias = j == feature.shape[1]-1
            name = ("b" if bias else "w") + ("1" if h_layer else "2")
            idx = (u,) if bias else (u, j)
            proposal = (name, idx, float(q[name][idx])+delta[j, u])
    return replace(q, proposal, kind)


def witness(candidate, fitted, x, kind, obs):
    """Seek one explicit alternative word with a legal forward dose.

    Failure to produce a witness is not proof that none exists.
    """
    raw, h, _ = forward(candidate, x, kind)
    goal = store(raw, obs)
    for first in (True, False):
        group = inverse.Search(candidate, x, kind, obs, goal, h, first)
        n_in = group.inputs.shape[1]
        uu, jj = np.indices(group.w.shape).reshape(2, -1)
        ok = np.where(jj == n_in, group.bias, group.key) != fitted
        u, j = np.tile(uu[ok], 2), np.tile(jj[ok], 2)
        q = group.w[u, j]
        start = np.full_like(u, int(encode(-1.25, kind)))
        signs = np.repeat([1, -1], len(u)//2)
        def boundary(c):
            out = inverse.corrupt(decode(c, kind), signs*inverse.A, kind)
            return np.where(signs > 0, out > q, out >= q)
        edge = inverse.lower_bound(start, -start, boundary) - (signs > 0)
        r = decode(edge, kind)
        order = np.argsort(-(group.i != 0).sum(1), kind="stable")
        for row in order:
            if not len(u):
                break
            val = group.changed(np.array([row]), u, j, r)
            target = goal[row] if first else goal[row, u, None, None]
            same = (val == target).all((1, 2))
            u, j, q, r, signs = [z[same] for z in (u, j, q, r, signs)]
        if not len(u):
            continue
        for d in (inverse.A, 65536, 81920, 98304):
            orig = np.where(d == inverse.A, r, store(q.astype(float)-signs*d/inverse.S, kind))
            valid = inverse.corrupt(orig, signs*d, kind) == q
            for ix in np.flatnonzero(valid):
                key = group.bias if j[ix] == n_in else group.key
                loc = (u[ix],) if key == group.bias else (u[ix], j[ix])
                alt = replace(candidate, (key, loc, orig[ix]), kind)
                assert not equal(candidate, alt)
                if np.array_equal(store(forward(alt, x, kind)[0], obs), goal):
                    assert inverse.corrupt(alt[key][loc], signs[ix]*d, kind) == candidate[key][loc]
                    return alt


def replay(i):
    label = s.CLASSES[i % 6]
    seed = SEED+STRIDE*(i+1)
    p, _, loc, doses, x, mask = case_input(seed, label)
    answer = {}
    for kind, obs in PROFILES:
        clean = weights(p, kind)
        q = {k: inverse.corrupt(clean[k], doses[k], kind) for k in clean}
        z = store(x, kind)
        truth = forward(clean, z, kind)[0]
        y = store(truth, obs)
        tan = matched_tangent(q, z[:32], y[:32], kind, obs)
        pred = forward(tan, z, kind)[0]
        changed = not equal(q, tan)
        fit = np.array_equal(store(pred[:96], obs), y[:96])
        val = dict(n=1, tangent_edits=int(changed), tangent_exact=int(equal(clean, tan)),
                   tangent_wrong_pass=int(changed and fit and not equal(clean, tan)),
                   tangent_mse=float(np.mean((pred[96:].astype(float)-truth[96:])**2)),
                   tangent_miss=int(np.sum(s.action(pred[96:].astype(float), mask[96:]) !=
                                           s.action(truth[96:].astype(float), mask[96:]))),
                   rejected=0, proved_extra=0, diff_test=0)
        if len(loc) == 1:
            status, repairs = inverse.solve(q, z[:32], y[:32], kind, obs)
            if status == "unique":
                prop = repairs[0][0]
                candidate = replace(q, prop, kind)
                assert equal(clean, candidate)
                why = detectability(candidate, z[:96], kind, obs, prop[0])
                if why != "clear":
                    val["rejected"] = 1
                    alternative = witness(candidate, prop[0], z[:96], kind, obs)
                    if alternative is not None:
                        val["proved_extra"] = 1
                        diff = store(forward(alternative, z[96:], kind)[0], obs) != y[96:]
                        val["diff_test"] = int(diff.any())
        answer[kind+"_"+obs] = val
    return ARM[label], answer


def extra_probe(i):
    """One new point from a separate, unlabelled pool. No challenge test rows."""
    seed = 70193721 + 52433*i
    j = 4+(i-1) % 4
    p, _, _, _, x, _ = case_input(seed, "clean")
    idx = np.arange(len(x))
    roots = np.r_[idx[:16], idx[32:64], idx[96:192]]
    later = np.r_[idx[16:32], idx[64:96], idx[192:]]
    roots = roots[x[roots, j] == 0][:48]
    later = later[x[later, j] == 0][:48]
    seen = x[np.r_[roots[:16], later[:16], roots[16:], later[16:]]]
    assert len(seen) == 96
    # The selector sees only the uncovered input dimensions, not j or the planted site.
    pool = case_input(seed+280003, "clean")[4]
    scores = np.count_nonzero(pool[:, (seen == 0).all(0)], axis=1)
    active = int(np.argmax(scores))
    random = int(np.random.default_rng(seed+565).integers(len(pool)))
    val = {}
    for kind, obs in PROFILES:
        clean = weights(p, kind)
        for double in (False, True):
            q = {k: w.copy() for k, w in clean.items()}
            q["b2"][3] += 2**-4
            if double:
                q["w1"][0, j] += 2**-4
            q = weights(q, kind)
            goal = store(forward(clean, seen, kind)[0], obs)
            status, choices = inverse.solve(q, seen[:32], goal[:32], kind, obs)
            assert status == "unique"
            candidate = replace(q, choices[0][0], kind)
            assert np.array_equal(goal, store(forward(candidate, seen, kind)[0], obs))
            for method, choice in (("random", random), ("active", active)):
                probe = pool[[choice]]
                ok = np.array_equal(store(forward(clean, probe, kind)[0], obs),
                                    store(forward(candidate, probe, kind)[0], obs))
                val[f"{kind}_{obs}_{method}_" + ("bad_pass" if double else "good_pass")] = int(ok)
    return val


if __name__ == "__main__":
    with mp.get_context("fork").Pool(3) as workers:
        base = workers.map(replay, range(96))
        points = workers.map(extra_probe, range(1, 17))
    saved = json.loads((HERE / "challenge.json").read_text())
    out = {}
    for group in ("single", "clean", "double"):
        out[group] = {}
        for kind, obs in PROFILES:
            key = kind+"_"+obs
            row = add(r[key] for g, r in base if g == group)
            row["tangent_mse"] /= row["n"]
            if group == "single":
                c = saved["confirmation"][key]
                assert row["rejected"] == c["reviewed"] - c["clear"]
                for branch in ("single", "double"):
                    assert saved["challenge"][key+"_"+branch]["accepted"] == 16
            out[group][key] = row
    print(json.dumps(dict(replay=out, challenge_extra_probe=add(points),
        hashes={f:digest(HERE/f) for f in ("diagnose.py", "challenge.py", "stress.py")}),
        indent=1))
