"""Verify both finite-bank lower bounds using concrete paired weight edits.

No optimization or prefix-shift replay is used to reconstruct the two incidence
matrices. All active columns are modified, then each hidden output is isolated.
"""
from basis import (np, inverse, KIND, forward, P, DOSES, S, HERE, json, hash_array,
                   pending, worlds, digest, weights)


def representatives():
    minus, plus = weights(P, KIND), weights(P, KIND)
    for unit, w in enumerate(P["w1"]):
        left = inverse.corrupt(w[5], DOSES, KIND)
        right = inverse.corrupt(w[6], -2*DOSES, KIND)
        units = ((left.astype(float)-w[5])+.5*(right.astype(float)-w[6]))*S
        for sign, variant in ((-1,minus),(1,plus)):
            magnitude = np.where(units*sign > 0, units*sign, np.inf)
            winner = int(np.argmin(magnitude))
            assert np.isfinite(magnitude[winner])
            variant["w1"][unit,5:7] = [left[winner], right[winner]]
    return minus, plus


def incidence(x, pairs):
    y, h, _ = forward(P, x, KIND)
    terms = h[:,None,:]*P["w2"]
    scale = np.abs(h.astype(float)) @ abs(P["w2"].astype(float)).T + abs(P["b2"])
    observed, robust = [], []
    for perturbed in pairs:
        candidate = forward(perturbed, x, KIND)[1]
        for unit in range(48):
            old = terms[:,:,unit].copy()
            terms[:,:,unit] = candidate[:,unit,None]*P["w2"][:,unit]
            logits = np.add.accumulate(terms,axis=2)[:,:,-1]+P["b2"]
            observed.append((logits != y).any(1))
            gap = abs(candidate[:,unit,None].astype(float)-h[:,unit,None])*abs(P["w2"][:,unit])
            robust.append(((1.-2**-18)*gap > 2**-17*scale+1e-10).any(1))
            terms[:,:,unit] = old
    return np.column_stack(observed), np.column_stack(robust)


def verify():
    comp = json.loads((HERE/"compact.json").read_text())
    design = json.loads((HERE/"basis.json").read_text())["library"]
    pairs = representatives()
    ids, observed, robust = [], [], []
    for batch in range(design["batches"]):
        chunk = []
        for i, world in enumerate(worlds(batch)):
            x = pending(world)
            if x is not None:
                ids.append((batch,i))
                chunk.append(x)
        direct, certain = incidence(np.asarray(chunk), pairs)
        observed.append(direct)
        robust.append(certain)
    assert len(ids) == design["legal_states"]
    results = {}
    for name, matrix, key, field, digest_key in (
            ("canonical", np.vstack(observed), "lower_for_actual", "canonical_selected",
             "occurrence_sha256"),
            ("robust", np.vstack(robust), "lower_for_robust_threshold", "selected",
             "robust_sha256")):
        assert hash_array(matrix,"u1") == comp[digest_key]
        witness = [ids.index(tuple(k)) for k in comp[field]]
        assert matrix[witness].any(axis=0).all()
        cert = comp[key]
        z = np.asarray(cert["integer_weights"],dtype=np.int64)
        assert np.all(z >= 0)
        bound = int((matrix @ z).max())
        hits = int(z.sum())
        assert (bound, hits) == (cert["max_per_state"],cert["total"])
        assert hits > (len(witness)-1)*bound
        results[name] = dict(minimum=len(witness), cap=bound,
                             weight=hits, excess=hits-(len(witness)-1)*bound)
    return dict(legal_states=len(ids), mandatory_events=96, checks=results, pins={
        f:digest(HERE/f) for f in ("verify.py","compact.json","basis.json")})


if __name__ == "__main__":
    print(json.dumps(verify(),indent=1))
