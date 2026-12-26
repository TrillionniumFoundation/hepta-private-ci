"""Independent prospective matched-budget confirmation on the mixed alias family."""
import json
import hashlib
import multiprocessing as mp
import math
import time
from collections import Counter

from basis import (HERE, PIN, S, P, np, digest, restore, hash_array, KIND,
                   weights, store, forward)
from experiment_blind import (s, case_input, hide_pair, GROUPS, inverse, plan, equal)

SEED, STRIDE, COUNT = 928156307, 21929, 96
LABELS = ("random", "old_joint", "filtered", "new_joint", "constructed")
BUDGETS = (1, 2, 4, 8)
MATCHES = [("old_joint", "filtered"), ("new_joint", "constructed")]


def read_bank():
    archive = json.loads((HERE/"basis.json").read_text())
    for f, h in archive["sha256"].items():
        assert digest(HERE/f) == h
    info = archive["library"]
    bank = restore(info["pool_ids"])
    assert hash_array(bank, "<f4") == info["pool_sha256"]
    assert np.all(bank[:,5] == 1) and np.all(bank[:,6] == .5)
    assert 0 < info["coverage_len"] <= len(bank) == 128
    return bank, info["coverage_len"]


def prioritize(pool, prior, order):
    if not np.array_equal(pool[:,5], 2*pool[:,6]):
        raise ValueError("violated request invariant")
    used = np.zeros(len(order), dtype=bool)
    used[prior] = True
    full = np.r_[prior, order[~used[order]]]
    active = pool[full,5] != 0
    result = np.r_[full[active], full[~active]]
    assert np.array_equal(np.sort(result), np.arange(len(pool)))
    return result


def orders(q, x0, pool, bank, seed):
    """Inputs are candidate weights, calibration states and unlabeled features only."""
    perm = np.random.default_rng(seed+40321).permutation(128)
    ref, _ = plan(q, x0, pool, perm)
    custom, _ = plan(q, x0, bank, perm)
    return dict(random=perm[:8], old_joint=ref["joint"],
                filtered=prioritize(pool, ref["joint"], perm)[:8],
                new_joint=custom["joint"], constructed=np.arange(8))


def claim(p, q, trace, seed):
    """Scoring only. Map an injected signed permutation to its canonical class."""
    (u,i), di, (v,j), dj = trace
    assert u == v and i == 5 and j == 6 and dj == -2*di
    rng = np.random.default_rng(seed)
    idx = rng.permutation(48)
    signs = rng.choice([-1., 1.], 48)
    k, sign = int(idx[u]), int(signs[u])
    assert np.array_equal(p["w1"], P["w1"][idx]*signs[:,None])
    assert np.array_equal(p["w2"], P["w2"][:,idx]*signs)
    assert np.array_equal(p["b1"], P["b1"][idx]*signs)
    assert np.array_equal(p["b2"], P["b2"])
    assert sum(np.count_nonzero(p[a] != q[a]) for a in p) == 2
    diff = (q["w1"][u].astype(float)-p["w1"][u])*sign
    tick = (diff[5]+diff[6]/2)*S
    assert tick == int(tick)
    return k, sign*di, int(tick)


def run_one(seed):
    raw, _, _, _, x, mask = case_input(seed, "clean")
    p = weights(raw, KIND)
    states = store(x, KIND)
    calibration, held, pool = states[:32], states[32:96], states[96:]
    assert np.array_equal(states[:,5], 2*states[:,6])
    rng = np.random.default_rng(seed+97*(GROUPS.index("mixed_alias")+1))
    damaged = hide_pair(p, calibration, rng)
    truth = forward(p, calibration, KIND)[0]
    assert inverse.solve(p, calibration, truth, KIND, "f32")[0] == "silent"
    if damaged is None:
        return dict(seed=seed, status="absent")
    q, trace = damaged
    if (trace[0][1], trace[2][1]) != (5, 6):
        return dict(seed=seed, status="other_pair")
    assert inverse.solve(q, calibration, truth, KIND, "f32")[0] == "silent"
    start = time.process_time()
    choices = orders(q, calibration, pool, BANK, seed)
    cpu = time.process_time()-start
    # Only now unseal the reference labels and the witness class.
    k, dose, tick = claim(p, q, trace, seed)
    pred, target = {}, {}
    for name, data in (("old",pool), ("new",BANK), ("held",held)):
        pred[name] = forward(q, data, KIND)[0]
        target[name] = forward(p, data, KIND)[0]
        assert np.array_equal(forward(weights(p, KIND), data, KIND)[0], target[name])
    z = {name:np.any(pred[name] != target[name],axis=1) for name in pred}
    assert not np.any(z["old"] & (pool[:,5] == 0))
    if tick == 0:
        assert not any(b.any() for b in z.values())
    else:
        assert z["new"][:COVER].any()
    first = {}
    for method, ids in choices.items():
        key = "new" if method in ("new_joint", "constructed") else "old"
        hit = np.flatnonzero(z[key][ids])
        first[method] = 1+int(hit[0]) if len(hit) else 0
    for b in BUDGETS:
        if 0 < first["old_joint"] <= b:
            assert 0 < first["filtered"] <= b
        if np.count_nonzero(pool[:,5]) <= b:
            assert (0 < first["filtered"] <= b) == bool(z["old"].any())
    act = s.action(pred["held"].astype(float), mask[32:96])
    true_act = s.action(target["held"].astype(float), mask[32:96])
    return dict(seed=seed, status="equivalent" if tick==0 else "separable",
        canonical_unit=k, canonical_dose=dose, effect=tick, first=first,
        old_pending=int(np.count_nonzero(pool[:,5])), old_hits=int(z["old"].sum()),
        new_hits=int(z["new"].sum()), cover_hits=int(z["new"][:COVER].sum()),
        held_hits=int(z["held"].sum()), held_action_miss=int(np.count_nonzero(act != true_act)),
        cpu_ms=cpu*1e3)


def summarize(rows):
    eligible = [r for r in rows if "first" in r]
    visible = [r for r in eligible if r["status"]=="separable"]
    ans = dict(counts=Counter(r["status"] for r in rows), eligible=len(eligible),
        planning_both_pools_ms=round(sum(r["cpu_ms"] for r in eligible)/len(eligible), 3),
        old_pool_blind_separable=sum(r["old_hits"]==0 for r in visible),
        cover_blind_separable=sum(r["cover_hits"]==0 for r in visible),
        held_visible=sum(r["held_hits"]>0 for r in visible),
        held_action_differing=sum(r["held_action_miss"] > 0 for r in visible),
        old_pool_blind_held_visible=sum(r["old_hits"]==0 and r["held_hits"]>0 for r in visible),
        negative_controls=len(eligible), false_alarms=0, budgets={})
    for b in BUDGETS:
        seen = lambda r, m: 0 < r["first"][m] <= b
        record = {}
        for method in LABELS:
            missed = [r for r in visible if not seen(r, method)]
            record[method] = dict(detected=len(visible)-len(missed),
                missed_separable=len(missed), missed_all=len(eligible)-len(visible)+len(missed),
                missed_held_visible=sum(r["held_hits"]>0 for r in missed))
        record["paired"] = {}
        for ref, alt in MATCHES:
            wins = sum(seen(r, alt) and not seen(r, ref) for r in visible)
            losses = sum(seen(r, ref) and not seen(r, alt) for r in visible)
            n = wins+losses
            p = sum(math.comb(n,k) for k in range(wins,n+1))/2**n
            record["paired"][alt] = dict(only_new=wins, only_reference=losses, one_sided=p)
            if b == 4:
                record["paired"][alt]["adjusted_two_claims"] = min(1., 2*p)
        ans["budgets"][b] = record
    return ans


def main():
    global BANK, COVER
    assert digest(HERE/"PROTOCOL.md") == PIN
    BANK, COVER = read_bank()
    seeds = [SEED+i*STRIDE for i in range(1, COUNT+1)]
    with mp.get_context("fork").Pool(2) as pool:
        rows = list(pool.imap(run_one, seeds))
    results = summarize(rows)
    for row in rows:
        row.pop("cpu_ms", None)
    data = json.dumps(rows, sort_keys=True, separators=(",",":"))
    compact = {k:[row.get(k) for row in rows] for k in ("status","canonical_unit",
               "canonical_dose","effect","old_pending","old_hits","new_hits",
               "cover_hits","held_hits","held_action_miss")}
    compact["first"] = {m:"".join(str(r["first"][m]) if "first" in r else "-"
                                  for r in rows) for m in LABELS}
    print(json.dumps(dict(seed=SEED, stride=STRIDE, cases=COUNT, coverage=COVER,
        pins={f:digest(HERE/f) for f in ("PROTOCOL.md","basis.json","confirmation.py")},
        rows_sha256=hashlib.sha256(data.encode()).hexdigest(), summary=results,
        compact=compact), indent=1))


if __name__ == "__main__":
    main()
