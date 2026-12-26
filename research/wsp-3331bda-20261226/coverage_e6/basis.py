"""Compile an exact E6 paired-dose classification and legal separating states."""
from pathlib import Path
import sys
import json
import hashlib
import time

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent/"blind_e6"))
from experiment_blind import s, digest, np, inverse, KIND, weights, forward, store
from storage import serial, activate

PIN = "9e33154185c8a5cfb2c7e4b052b30506bce7825ca59382038d9641f04f29bed9"
S = 1 << 20
STEP = 1024
SOURCE_SEED = 1147523
P = weights(s.BASE.network, KIND)
D = np.arange(inverse.A, inverse.B//2+1, dtype=np.int64)
DOSES = np.r_[D, -D]
DOMAIN = s.worlds.DOMAIN
assert np.all(P["w1"][:, 3] == 0)
assert sorted(DOMAIN["duration"]) == sorted({dt for dt, _ in s.BASE.tables})
assert DOMAIN["read_delay"] == [1, 2]


def hash_array(a, dtype):
    return hashlib.sha256(np.ascontiguousarray(a, dtype=dtype).tobytes()).hexdigest()


def feature(public, state):
    if state["pending"] is None or state["pending"]["due_tick"] != state["tick"]+1:
        raise ValueError("expected reachable pending request")
    m, b, f = s.BASE.represent(public, state)
    x = store(np.r_[f, m, b], KIND)
    assert np.array_equal(x[4:7], [0., 1., .5]) and np.isfinite(x).all()
    return x


def prefixes():
    """Exhibit one validated world/history per possible effective prefix triple."""
    elapsed = {0: []}
    seed_world = s.worlds.sample(SOURCE_SEED-1, 1, "prefix")[0]
    rows, triples = [], []
    for t in range(1, 6):
        elapsed = {old+int(4*dt): seq+[dt] for old, seq in elapsed.items()
                   for dt in DOMAIN["duration"]}
        for reads in range(1, min(3,t)+1):
            for total, durations in sorted(elapsed.items()):
                world = dict(seed_world, duration=durations+[.5]*(6-t),
                             read_delay=[1]*(t-1)+[2]+[1]*(6-t))
                state = s.CTX.initial(world)
                for k in range(t-1):
                    if k < reads-1:
                        state = s.CTX.successor(world, state, 2,
                            dict(observation=1, observation_tick=k+1))
                    else:
                        state = s.CTX.successor(world, state, 1)
                state = s.CTX.successor(world, state, 2)
                x = feature(world, state)
                assert np.array_equal(x[:3], store([t/6, (3-reads)/3, total/36], KIND))
                rows.append(x[:7])
                triples.append((t, reads, total))
    assert len(triples) == len(set(triples))
    return np.array(rows), triples


def catalog():
    x, triples = prefixes()
    u = np.add.accumulate(x[:,None,:5]*P["w1"][None,:,:5], axis=2)[:,:,-1]
    events = []
    equivalent, word_counts = [], []
    for k, w in enumerate(P["w1"]):
        q5 = inverse.corrupt(w[5], DOSES, KIND)
        q6 = inverse.corrupt(w[6], -2*DOSES, KIND)
        assert not np.any(q5 == w[5]) and not np.any(q6 == w[6])
        pairs, count = np.unique(np.column_stack([q5,q6]), return_counts=True, axis=0)
        word_counts.append(int(len(pairs)))
        exact = (pairs[:,0].astype(float)-w[5]) + .5*(pairs[:,1].astype(float)-w[6])
        ticks = np.rint(exact*S).astype(np.int64)
        assert np.array_equal(ticks/S, exact)
        # Verify ordered FP32 prefix additions for *all* possible words and all
        # reachable effective prefixes. This is stronger than real cancellation.
        pre = u[:,k]
        for sign in (1, -1):
            signed = pre*sign
            base = (signed + sign*w[5]) + np.float32(.5)*sign*w[6]
            changed = ((signed + sign*pairs[:,0,None]) +
                       sign*np.float32(.5)*pairs[:,1,None])
            assert base.dtype == changed.dtype == np.float32
            assert np.all(changed.astype(float)-base == sign*exact[:,None])
        equivalent.append(int(count[ticks == 0].sum()))
        for e in np.unique(ticks[ticks != 0]):
            events.append((k, int(e), int(count[ticks == e].sum())))
    events = np.array(events, dtype=np.int64)
    assert int(events[:,2].sum()) + sum(equivalent) == len(P["w1"])*len(DOSES)
    return events, dict(triples=len(triples), prefixes_sha256=hash_array(x, "<f4"),
        per_unit_equivalent=equivalent, equivalent=sum(equivalent),
        distinct_stored_pairs=sum(word_counts), nonzero_classes=len(events),
        all_injections=len(P["w1"])*len(DOSES), observable_candidates=int(events[:,2].sum()),
        events_sha256=hash_array(events, "<i8"))


def pending(world):
    """No state edits. Wait until the earliest delay-2 slot and issue a read."""
    state = s.CTX.initial(world)
    for tick in range(5):
        if world["read_delay"][tick] == 2:
            state = s.CTX.successor(world, state, 2)
            return feature(world, state)
        state = s.CTX.successor(world, state, 1)
    return None


def worlds(batch):
    return s.worlds.sample(SOURCE_SEED+batch, STEP, "pending")


def restore(ids):
    cache = {}
    rows = []
    for batch, pos in ids:
        if batch not in cache:
            cache[batch] = worlds(batch)
        x = pending(cache[batch][pos])
        assert x is not None
        rows.append(x)
    return np.asarray(rows)


def primitives(x):
    p = P["w1"]
    prod = x[:,None,:] * p
    post = np.add.accumulate(prod[:,:,:7], axis=2)[:,:,-1]
    tails = prod[:,:,7:]
    u = serial(np.concatenate([post[:,:,None], tails], axis=2), P["b1"])
    h = activate(u, KIND)
    assert np.array_equal(h, forward(P, x, KIND)[1])
    assert np.array_equal(h, -activate(-u, KIND))
    total = abs(h.astype(float)) @ abs(P["w2"].astype(float)).T + abs(P["b2"])
    return post, tails, h, total


def margin(delta_h, w, total):
    """A sufficient final-output separation margin for every reduction order."""
    gamma = 2.**-18
    gap = abs(delta_h.astype(float)[..., None]*w)
    return ((1-gamma)*gap - 2*gamma*total - 1.e-10).max(axis=-1)


def probe(prim, shifts):
    post, tails, h, total = prim
    r = post + np.asarray(shifts, dtype=np.float32)/np.float32(S)
    u = serial(np.concatenate((r[:,:,None], tails), axis=-1), P["b1"])
    new = activate(u, KIND)
    return margin(new.astype(float)-h, P["w2"].T, total[:,None,:]) > 0


def exact_support(x, events):
    """Enumerate every distinct nonzero post-prefix effect, including signs."""
    post, tails, h, total = primitives(x)
    gap = np.zeros((len(events), len(x)), dtype=float)
    for a in range(0, len(events), 32):
        ix = slice(a,a+32)
        k, d, _ = events[ix].T
        z = post[:,k] + d.astype(np.float32)/np.float32(S)
        assert np.all(z.astype(float)-post[:,k] == d/S)
        prod = np.concatenate((z[:,:,None], tails[:,k,:]), axis=2)
        u = serial(prod, P["b1"][k])
        new = activate(u, KIND)
        assert np.array_equal(new, -activate(-u, KIND))
        gap[ix] = margin(new.astype(float)-h[:,k], P["w2"][:,k].T, total[:,None,:]).T
    return gap


def design(events):
    mins = np.array([[min(abs(int(d)) for j,d,_ in events if j == k and d*sign > 0)*sign
                      for k in range(48)] for sign in (-1,1)])
    first = np.full((2,48), -1, dtype=int)
    bank, ids, scores = [], [], []
    for batch in range(64):
        chunk = []
        for pos, world in enumerate(worlds(batch)):
            x = pending(world)
            if x is not None:
                chunk.append(x)
                ids.append((batch,pos))
        x = np.array(chunk)
        prim = primitives(x)
        for branch in range(2):
            good = probe(prim, mins[branch])
            needs = (first[branch] < 0) & good.any(0)
            first[branch, needs] = len(bank) + np.argmax(good[:,needs], axis=0)
        scores.extend(probe(prim, 256).sum(1)+probe(prim, -256).sum(1))
        bank.extend(chunk)
        if batch >= 7 and (first >= 0).all():
            break
    # Keep all rows that witness minimum signed shifts, plus a fixed-size shortlist.
    nfirst = sorted(set(first[first>=0].tolist()))
    prior = list(dict.fromkeys(nfirst+np.argsort(-np.asarray(scores),kind="stable")[:256].tolist()))
    bank = np.asarray(bank)
    gaps = exact_support(bank[prior], events)
    support = gaps > 0
    remaining = events[:,2].copy()
    chosen = []
    guaranteed = []
    while remaining.sum() and len(chosen) < 104:
        gains = remaining @ support
        if len(chosen) >= 8:
            gains[len(nfirst):] = 0
        if not gains.max():
            break
        best = int(np.argmax(gains))
        chosen.append(best)
        remaining[support[:,best]] = 0
        guaranteed.append(int(events[:,2].sum()-remaining.sum()))
    selected = [prior[i] for i in chosen]
    pool = (selected + [i for i in range(len(ids)) if i not in selected])[:128]
    assert len(set(pool)) == 128
    assert np.array_equal(restore([ids[i] for i in pool]), bank[pool])
    covered = gaps[:, chosen].max(1)
    return dict(batches=batch+1, sampled=(batch+1)*STEP, legal_states=len(bank),
                smallest_signed_events_found=int((first>=0).sum()),
                first_witness_count=len(nfirst), shortlisted=len(prior),
                coverage_len=len(chosen), certified_by_prefix=guaranteed,
                min_max_separation_margin=float(covered.min()),
                unresolved_injections=int(remaining.sum()),
                unresolved_classes=int(np.count_nonzero(remaining)),
                pool_sha256=hash_array(bank[pool], "<f4"),
                support_sha256=hash_array(support[:,chosen], "u1"),
                pool_ids=[ids[i] for i in pool])


def build():
    assert digest(HERE/"PROTOCOL.md") == PIN
    files = ["PROTOCOL.md", "basis.py", "../blind_e6/experiment_blind.py",
             "../blind_e6/planner.py", "../numeric_e6/storage.py", "../numeric_e6/inverse.py",
             "../numeric_e6/stress.py", "../circuit_e6/study.py", "../neuron_evidence/experiment.py",
             "../neuron_evidence/guard.py", "../neuron_evidence/pinned.sha256"]
    pins = {v:digest(HERE/v) for v in files}
    t = time.process_time()
    events, cls = catalog()
    library = design(events)
    return dict(catalog=cls, library=library, sha256=pins, numpy=np.__version__,
                compiler_cpu_seconds=round(time.process_time()-t,3))


if __name__ == "__main__":
    print(json.dumps(build(), indent=1, allow_nan=False))
