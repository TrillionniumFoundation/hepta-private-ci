"""Post-registration compression and independent word-level verification."""
from basis import (HERE, P, S, DOSES, KIND, np, inverse, catalog, digest, json,
                   activate, forward, margin, worlds, pending, primitives,
                   exact_support, restore, hash_array, time)
from scipy.optimize import Bounds, LinearConstraint, milp, linprog
from scipy.sparse import csr_matrix
import warnings


def minimum_effects(events):
    return np.array([[min(abs(int(d)) for j,d,_ in events if j==k and d*sign>0)*sign
                      for k in range(48)] for sign in (-1,1)], dtype=np.int64)


def sensitivity(x, limits):
    """For the 96 smallest signed effects, compare actual vs robust support."""
    post, tails, h, total = primitives(x)
    base = forward(P, x, KIND)[0]
    actual, strong = [], []
    for shifts in limits:
        z = post + shifts.astype(np.float32)/np.float32(S)
        u = z.copy()
        for j in range(78):
            u += tails[:,:,j]
        trial = activate(u+P["b1"], KIND)
        signal = margin(trial.astype(float)-h, P["w2"].T, total[:,None,:]) > 0
        hit = np.zeros((len(x),48), dtype=bool)
        for k in range(48):
            out = np.zeros((len(x),4), dtype=np.float32)
            for j in range(48):
                active = trial[:,j] if j==k else h[:,j]
                out += active[:,None]*P["w2"][:,j]
            hit[:,k] = ((out+P["b2"]) != base).any(1)
        assert not (signal & ~hit).any()
        actual.append(hit)
        strong.append(signal)
    return np.hstack(actual), np.hstack(strong)


def solve_cover(support):
    """Integer search supplies a witness only; a separate check verifies coverage."""
    rows, idx = np.unique(support, axis=0, return_index=True)
    use = rows.any(1)
    rows, idx = rows[use], idx[use]
    n = len(idx)
    A = csr_matrix(rows.T, dtype=float)
    with warnings.catch_warnings():
        warnings.filterwarnings("ignore", message="Unrecognized options")
        res = milp(c=np.ones(n), integrality=np.ones(n), bounds=Bounds(0.,1.),
                   constraints=LinearConstraint(A, 1., np.inf),
                   options=dict(time_limit=20., mip_rel_gap=0., threads=1))
    if res.x is None:
        raise RuntimeError(res.message)
    selected = idx[np.flatnonzero(res.x > .5)]
    assert support[selected].any(0).all()
    return selected


def dual_lower(support):
    """A nonnegative integer-weight certificate independent of optimizer tolerance."""
    with warnings.catch_warnings():
        warnings.filterwarnings("ignore", message="Unrecognized options")
        lp = linprog(-np.ones(support.shape[1]), A_ub=csr_matrix(support, dtype=float),
                     b_ub=np.ones(len(support)), bounds=(0,None), options=dict(threads=1))
    assert lp.success
    w = np.maximum(0, np.rint(lp.x*10**7)).astype(np.int64)
    bound = int((support @ w).max())
    total = int(w.sum())
    assert 0 < bound <= total
    return dict(integer_weights=w.tolist(), max_per_state=bound, total=total,
                min_queries=(total+bound-1)//bound)


def direct_all(x, n):
    """Recompute 85 products and 48-term logits for every stored pair.

    The check uses real changed BF16 words, not a post-prefix shift. It covers
    both the predeclared library and the new compressed library in one pass.
    """
    goal, hidden, _ = forward(P, x, KIND)
    totals = np.zeros(len(x), dtype=np.int64)
    seen = 0
    equal_count = 0
    replay_count = 0
    for k,w in enumerate(P["w1"]):
        q5 = inverse.corrupt(w[5], DOSES, KIND)
        q6 = inverse.corrupt(w[6], -2*DOSES, KIND)
        pairs, counts = np.unique(np.column_stack((q5,q6)), axis=0, return_counts=True)
        same = ((pairs[:,0].astype(float)-w[5])+.5*(pairs[:,1].astype(float)-w[6])) == 0
        equal_count += int(counts[same].sum())
        replay_count += len(pairs)
        for a in range(0,len(pairs),128):
            sl = slice(a,a+128)
            trial = pairs[sl]
            u = np.zeros((len(trial),len(x)), dtype=np.float32)
            for j in range(85):
                value = trial[:,j-5,None] if j in (5,6) else w[j]
                u += value*x[None,:,j]
            h = activate(u+P["b1"][k], KIND)
            # Only the kth output product can change; preserve addition order.
            y = np.zeros((*h.shape,4), dtype=np.float32)
            for j in range(48):
                v = h if j == k else hidden[None,:,j]
                y += v[...,None]*P["w2"][:,j]
            hit = ((y+P["b2"]) != goal).any(2)
            assert np.array_equal(hit[:,:n].any(1), ~same[sl])
            assert np.array_equal(hit[:,n:].any(1), ~same[sl])
            for b in (slice(0,n),slice(n,None)):
                totals[b] += counts[sl] @ np.logical_or.accumulate(hit[:,b], axis=1)
            seen += int(counts[sl].sum())
    return dict(word_pairs=replay_count, original_doses=seen, equivalent=equal_count,
                first_cover_counts=totals[:n].tolist(), compressed_counts=totals[n:].tolist())


def build():
    t = time.process_time()
    ref = json.loads((HERE/"basis.json").read_text())
    events, cat = catalog()
    assert cat == ref["catalog"]
    lib = ref["library"]
    ids, rows, full, strong = [], [], [], []
    limits = minimum_effects(events)
    for batch in range(lib["batches"]):
        cohort = []
        for pos, world in enumerate(worlds(batch)):
            x = pending(world)
            if x is not None:
                cohort.append(x)
                ids.append((batch,pos))
        actual, robust = sensitivity(np.array(cohort), limits)
        full.append(actual)
        strong.append(robust)
        rows.extend(cohort)
    states = np.array(rows)
    full = np.vstack(full)
    strong = np.vstack(strong)
    assert len(states) == lib["legal_states"]
    saved = solve_cover(strong)
    canonical = solve_cover(full)
    cert = dual_lower(full)
    robust_cert = dual_lower(strong)
    # Recheck every effect even when the smallest-effect support suffices.
    gaps = exact_support(states[saved], events)
    worst = gaps.max(1).min()
    assert worst > 0
    selected = [ids[i] for i in saved]
    assert np.array_equal(restore(selected), states[saved])
    n = lib["coverage_len"]
    data = np.vstack([restore(lib["pool_ids"][:n]), states[saved]])
    audit = direct_all(data, n)
    assert audit["equivalent"] == cat["equivalent"]
    check = direct_all(np.vstack((states[canonical], states[saved])), len(canonical))
    assert check["first_cover_counts"][-1] == cat["observable_candidates"]
    for key in ("first_cover_counts","compressed_counts"):
        assert audit[key][-1] == cat["observable_candidates"]
    return dict(states=len(rows), sturdy_minimum_loci=int(strong.sum()),
        canonical_size=len(canonical), canonical_selected=[ids[i] for i in canonical],
        canonical_counts=check["first_cover_counts"],
        lower_for_actual=cert, lower_for_robust_threshold=robust_cert,
        upper_for_both=len(saved), selected=selected, min_separation_margin=float(worst),
        selected_sha256=hash_array(states[saved], "<f4"),
        occurrence_sha256=hash_array(full,"u1"), robust_sha256=hash_array(strong,"u1"),
        direct_audit=audit, pins={v:digest(HERE/v) for v in ("compact.py","basis.json")},
        cpu_seconds=round(time.process_time()-t,3))


if __name__ == "__main__":
    print(json.dumps(build(),indent=1))
