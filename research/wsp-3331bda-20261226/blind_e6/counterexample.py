"""Post hoc reconstruction, never used by the blind planner."""
from experiment_blind import (np, json, weights, KIND, store, forward, SEED, STRIDE,
                              HERE, digest, GROUPS, case_input, inject, proposal, shift,
                              s, equal, hashlib)


def graph(p, t, x, legal, trace):
    ix = trace[0]
    idxs = [ix[1]] if len(trace) == 2 else [ix[1], trace[2][1]]
    u = ix[0]
    stage_a, act_a, pre_a = forward(p, x, KIND)
    stage_b, act_b, pre_b = forward(t, x, KIND)
    exact_in = x[:, idxs].astype(float) @ (p["w1"][u, idxs].astype(float)-t["w1"][u, idxs])
    diff = (stage_a != stage_b).any(1)
    action = s.action(stage_a.astype(float), legal) != s.action(stage_b.astype(float), legal)
    return dict(n=len(x), excited=int((x[:, idxs] != 0).any(1).sum()),
        ideal_preactivation_different=int(np.count_nonzero(exact_in)),
        fp32_preactivation_different=int((pre_a[:,u] != pre_b[:,u]).sum()),
        stored_hidden_different=int((act_a[:,u] != act_b[:,u]).sum()),
        raw_different=int(diff.sum()), action_different=int(action.sum()),
        max_response_delta=float(abs(stage_a.astype(float)-stage_b).max()))


def reconstruct(label, i, rows):
    seed = SEED+STRIDE*(i+1)
    base, _, _, _, x, legal = case_input(seed, "clean")
    x = store(x, KIND)
    p = weights(base, KIND)
    cal = x[:32]
    rng = np.random.default_rng(seed+97*(GROUPS.index(label)+1))
    q, trace = inject(p, cal, label, rng)
    assert json.loads(json.dumps(trace)) == rows["planted"][i]
    status, t = proposal(q, cal, forward(p, cal, KIND)[0])
    assert status in ("unique", "silent") and not equal(t, p)
    # Two distinct possible parents, one common observed damaged network q.
    alternative = t if label == "mixed_alias" else shift(t, "b2", (3,), 1 << 16)
    assert equal(q, alternative)
    labels = ("calibration", "candidate_pool", "held")
    stages = {tag:graph(p, t, x[sl], legal[sl], trace) for tag, sl in zip(
        labels, (slice(0, 32), slice(96, None), slice(32, 96)))}
    assert stages["calibration"]["raw_different"] == 0
    assert stages["candidate_pool"]["raw_different"] == rows["pool_hits"][i]
    assert stages["held"]["raw_different"] == rows["held_drift"][i]
    assert stages["held"]["action_different"] == rows["held_actions"][i]
    digest_words = lambda a: hashlib.sha256(b"".join(a[key].astype("<f4").tobytes()
                                                    for key in ("w1","b1","w2","b2"))).hexdigest()
    return dict(seed=seed, case=i+1, hidden=trace, status=status,
                parents_sha256=[digest_words(p), digest_words(t)], q_sha256=digest_words(q),
                joint_first_hit=int(rows["first_hit"]["joint"][i]),
                random_first_hit=int(rows["first_hit"]["random"][i]), stages=stages)


if __name__ == "__main__":
    cases = json.loads((HERE/"cases.json").read_text())
    out = {}
    for group in ("flat", "mixed_alias", "zero", "random_double"):
        a = cases[group]
        if group in ("flat", "mixed_alias"):
            i = next(i for i, n in enumerate(a["pool_hits"]) if n == 0 and a["held_drift"][i] > 0)
        elif group == "zero":
            i = next(i for i, n in enumerate(a["held_actions"]) if n > 0)
        else:
            i = next(i for i, n in enumerate(a["held_drift"]) if n > 0)
        out[group] = reconstruct(group, i, a)
    print(json.dumps(dict(witnesses=out,
        hashes={k:digest(HERE/k) for k in ("counterexample.py", "results.json", "cases.json")}),
        indent=1))
