"""Paired unseen-column control. Detect a second fault extending a fitted edit."""
from collections import Counter
from stress import (HERE, digest, SEED, STRIDE, PROFILES, s, quantized, case_input,
                    np, json, time, mp, inverse, store, weights, forward, replace,
                    equal, add)
from storage import encode, decode


def detectability(p, x, kind, obs, fitted):
    """Conservative sufficient condition against silent extra-tensor edits.

    Return reason for rejection, or 'clear'. Assumes a validated candidate p.
    """
    x = store(x, kind)
    if fitted != "w1" and (x == 0).all(0).any():
        return "zero_feature"
    raw, h, _ = forward(p, x, kind)
    goal = store(raw, obs)
    for first in (False, True):
        group = inverse.Search(p, x, kind, obs, goal, h, first)
        n_in = group.inputs.shape[1]
        units, cols = np.indices(group.w.shape).reshape(2, -1)
        use = np.where(cols == n_in, group.bias, group.key) != fitted
        units, cols = np.tile(units[use], 2), np.tile(cols[use], 2)
        q = group.w[units, cols]
        # Forward dose +A allows no r above max{r: R(r+A/S) <= q}.
        # Forward dose -A allows no r below min{r: R(r-A/S) >= q}.
        start = np.full_like(units, int(encode(-1.25, kind)))
        signs = np.repeat([1, -1], len(units)//2)
        def boundary(c):
            out = inverse.corrupt(decode(c, kind), signs*inverse.A, kind)
            return np.where(signs > 0, out > q, out >= q)
        edge = inverse.lower_bound(start, -start, boundary) - (signs > 0)
        r = decode(edge, kind)
        assert np.all((q-r)*signs > 0)
        # Test the nearest relaxed word, first on points covering many inputs.
        remaining = np.ones(len(x), dtype=bool)
        while len(units) and remaining.any():
            counts = np.bincount(cols, minlength=n_in+1)
            score = (group.i != 0) @ counts
            row = int(np.argmax(np.where(remaining, score, -1)))
            if score[row] == 0:
                return "zero_support"
            remaining[row] = False
            actual = group.changed(np.array([row]), units, cols, r)
            target = goal[row] if first else goal[row, units, None, None]
            same = (actual == target).all((1, 2))
            units, cols, r = units[same], cols[same], r[same]
        if len(units):
            return "undistinguished"
    return "clear"


def standard(i):
    label = s.CLASSES[i % 6]
    if label in ("clean", "double"):
        return {}
    p, _, _, doses, x, _ = case_input(SEED+STRIDE*(i+1), label)
    out = {}
    for kind, obs in PROFILES:
        mode = f"{kind}_{obs}"
        clean = weights(p, kind)
        q = {k: inverse.corrupt(clean[k], doses[k], kind) for k in clean}
        goal = store(forward(clean, x[:96], kind)[0], obs)
        status, repairs = inverse.solve(q, x[:32], goal[:32], kind, obs)
        if status != "unique":
            continue
        prop = repairs[0][0]
        candidate = replace(q, prop, kind)
        assert np.array_equal(store(forward(candidate, x[:96], kind)[0], obs), goal)
        t = time.process_time_ns()
        reason = detectability(candidate, x[:96], kind, obs, prop[0])
        out[mode] = {reason: 1, "reviewed": 1, "cpu_ms": (time.process_time_ns()-t)/1e6}
    return out


def control(i):
    seed = 70193721 + 52433*i
    j = 4+(i-1) % 4
    base, _, _, _, x, _ = case_input(seed, "clean")
    idx = np.arange(len(x))
    # Reconstitute the source groups from stress.case_input.
    roots = np.r_[idx[:16], idx[32:64], idx[96:192]]
    later = np.r_[idx[16:32], idx[64:96], idx[192:]]
    roots = roots[x[roots, j] == 0][:48]
    later = later[x[later, j] == 0][:48]
    seen = x[np.r_[roots[:16], later[:16], roots[16:], later[16:]]]
    unseen = x[x[:, j] != 0]
    if len(roots) < 48 or len(later) < 48 or len(unseen) == 0:
        return dict(seed=seed, col=j, skipped=1, test_rows=len(unseen))
    out = dict(seed=seed, col=j, skipped=0, test_rows=len(unseen), arms={})
    for kind, obs in [("f64", "f32")] + PROFILES:
        key = f"{kind}_{obs}"
        ideal = kind == "f64"
        p = base if ideal else weights(base, kind)
        def output(t, xx):
            y = s.net(t, xx) if ideal else forward(t, xx, kind)[0]
            return store(y, obs)
        y = output(p, seen)
        for double in (False, True):
            q = {k: w.copy() for k, w in p.items()}
            q["b2"][3] += 2**-4
            if double:
                q["w1"][0, j] += 2**-4
            if ideal:
                sol, _ = quantized.solve(q, seen[:32], y[:32])
                candidate, _ = s.apply(q, sol)
            else:
                q = weights(q, kind)
                status, fits = inverse.solve(q, seen[:32], y[:32], kind, obs)
                sol = fits[0][0] if status == "unique" else None
                candidate = replace(q, sol, kind)
            accepted = sol is not None and np.array_equal(output(candidate, seen), y)
            if accepted:
                clear = ((seen != 0).any(0).all() if ideal else
                         detectability(candidate, seen, kind, obs, sol[0]) == "clear")
                bad = (any(np.max(abs(candidate[k]-p[k])) > 1.e-9 for k in p)
                       if ideal else not equal(candidate, p))
                diff = abs(output(candidate, unseen).astype(float)-output(p, unseen))
                drift_rows = int(np.any(diff != 0, axis=1).sum())
            else:
                clear, bad, drift_rows = False, False, 0
            out["arms"][key+("_double" if double else "_single")] = dict(
                accepted=int(accepted), incorrect=int(bad), guard_pass=int(clear),
                guard_incorrect=int(clear and bad), drift_rows=drift_rows)
    return out


if __name__ == "__main__":
    assert digest(HERE / "CHALLENGE.md") == "9ea0186372f695fbe2eca5e741990ccb0630ab4c7c0d6c1d38b5b3fa4a9a649e"
    with mp.get_context("fork").Pool(3) as workers:
        special = workers.map(control, range(1, 17))
        routine = workers.map(standard, range(96))
    summary = {}
    saved = json.loads((HERE / "results.json").read_text())
    for kind, obs in PROFILES:
        key = kind+"_"+obs
        row = add(r[key] for r in routine if key in r)
        assert row["reviewed"] == saved["results"]["single"]["modes"][key]["methods"]["word"]["edits"]
        assert not any(saved["results"][g]["modes"][key]["methods"]["word"]["edits"]
                       for g in ["clean", "double"])
        row["mean_cpu_ms"] = round(row.pop("cpu_ms")/row["reviewed"], 4)
        summary[key] = row
    valid = [r for r in special if not r["skipped"]]
    paired = {k: add(row["arms"][k] for row in valid) for k in valid[0]["arms"]}
    print(json.dumps(dict(confirmation=summary, challenge=paired, pairs=len(valid),
        unseen=sum(row["test_rows"] for row in valid), control_rows=[
            {k:v for k,v in row.items() if k != "arms"} for row in special],
        sha256={f:digest(HERE / f) for f in ["CHALLENGE.md", "challenge.py", "inverse.py"]}),
        indent=1))
