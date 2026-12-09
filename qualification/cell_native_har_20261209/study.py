"""Subject-isolated human activity transfer with the retained Hepta research implementation."""
import gzip
import hashlib
import json
import sys
import time
from collections import Counter
from pathlib import Path

import numpy as np

PAIRS = [(1, 3), (2, 5), (4, 6)]
PENALTIES = [0.0, 0.001, 0.01, 0.1, 1.0]
NAMES = ["legacy", "positive", "optional", "shared_zero", "shared_grid", "private_zero", "private_grid", "svd_pca", "svd_raw", "centroid"]
ROOT = Path.cwd()


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def dump(name, item):
    raw = json.dumps(item, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()
    (ROOT / name).write_bytes(gzip.compress(raw, compresslevel=6, mtime=0))


def load(name):
    return json.loads(gzip.decompress((ROOT / name).read_bytes()))


def rng(*tag):
    data = json.dumps(["har-043f-20261209", *tag], separators=(",", ":")).encode()
    return np.random.default_rng(int.from_bytes(hashlib.sha256(data).digest()[:8], "big"))


def intake(name):
    d = np.load(ROOT / (name + ".npz"), allow_pickle=False)
    x, y, person = d["x"], d["y"], d["person"]
    assert x.shape == (len(y), 561) and y.shape == person.shape
    assert np.isfinite(x).all() and set(y) == set(range(1, 7))
    # Start a new sequence when subject or activity changes in the authors' row order.
    change = np.r_[True, (y[1:] != y[:-1]) | (person[1:] != person[:-1])]
    origin = np.maximum.accumulate(np.where(change, np.arange(len(y)), 0))
    allowed = np.flatnonzero((np.arange(len(y)) - origin) % 2 == 0)
    return x, y, person, allowed


def select(person, y, pool, pair, each, tag):
    out = []
    for label in pair:
        gen = rng(*tag, int(label))
        ids = pool[y[pool] == label]
        people = gen.permutation(np.unique(person[ids])).tolist()
        stacks = [list(gen.permutation(ids[person[ids] == k])) for k in people]
        rows = []
        while len(rows) < each:
            prev = len(rows)
            for group in stacks:
                if group and len(rows) < each:
                    rows.append(int(group.pop()))
            assert len(rows) > prev
        out.append(rows)
    return np.column_stack(out).reshape(-1)


def target(y, ids, pair):
    assert np.all(np.isin(y[ids], pair))
    return np.where(y[ids] == pair[1], 1.0, -1.0).reshape(-1, 1)


def design(x):
    return np.column_stack([x, np.ones(len(x))])


def stats(y, pred, persons):
    y, pred = y.reshape(-1), pred.reshape(-1)
    assert np.isfinite(pred).all()
    s = {}
    for who in np.unique(persons):
        group = []
        for label in [-1., 1.]:
            mask = (persons == who) & (y == label)
            assert mask.any()
            group.append([float(np.mean(((pred[mask] >= 0) != (label == 1.)))),
                          float(np.mean((pred[mask] - label)**2)), int(mask.sum())])
        s[str(who)] = group
    return s


def loss(y, out, who):
    return float(np.mean([a[1] for vals in stats(y, out, who).values() for a in vals]))


def head(model, task):
    h = model.head(task)
    return [h.first.copy(), h.second.copy(), h.bias.copy()]


def forward(parts, x):
    u, v, b = parts
    return (x @ u) @ v + b


def svd_fit(x, y, penalty):
    u, s, vt = np.linalg.svd(x, full_matrices=False)
    if penalty > 0:
        scale = s / (s**2 + len(x) * penalty)
    else:
        cutoff = max(x.shape) * np.finfo(float).eps * s[0]
        scale = np.divide(1., s, out=np.zeros_like(s), where=s > cutoff)
    return (vt.T * scale) @ (u.T @ y)


def train():
    from hepta_cells.improvement_program import Program, apply_program, predicted
    from hepta_cells.retention import MacBudget
    from hepta_cells.subspace_retention import learned_prior

    x, y, person, usable = intake("train")
    assert len(x) == 7352 and len(np.unique(person)) == 21
    cp, log, counts = {}, [], Counter()
    start, cpu = time.monotonic(), time.process_time()
    maxerr, maxcal = 0., 0.
    for seed in range(12):
        roster = rng("people", seed).permutation(np.unique(person))
        roles = [roster[:12], roster[12:16], roster[16:]]
        fitids, devids, calids = [usable[np.isin(person[usable], r)] for r in roles]
        for task, pair in enumerate(PAIRS):
            oldpairs = [p for p in PAIRS if p != pair]
            old = [select(person, y, fitids, p, 32, ["old", seed, task, k]) for k, p in enumerate(oldpairs)]
            base = np.concatenate(old)
            mean = x[base].mean(axis=0)
            _, singular, vt = np.linalg.svd(x[base] - mean, full_matrices=False)
            counts["pca_svds"] += 1
            comp = vt[:16].copy()
            sign = np.sign(comp[np.arange(16), np.argmax(np.abs(comp), axis=1)])
            transform = (comp * sign[:, None]).T * (np.sqrt(len(base)-1) / singular[:16])
            def encoded(ids):
                return design((x[ids]-mean) @ transform)
            old_xy = {f"A{k}": (encoded(rows), target(y, rows, oldpairs[k])) for k, rows in enumerate(old)}
            bill = MacBudget(20000000)
            prior, receipt = learned_prior(old_xy, seed, bill)
            counts["old_native_fits"] += len(receipt["solves"])
            counts["old_native_mac"] += bill.used
            old_heads = [head(prior, k) for k in old_xy]
            tag = f"s{seed}-t{task}"
            cp[tag+"-mean"], cp[tag+"-transform"] = mean, transform
            trainids = select(person,y,fitids,pair,8,["new",seed,task])
            inner = select(person,y,devids,pair,16,["inside",seed,task])
            cal = calids[np.isin(y[calids],pair)]
            a, dy = encoded(inner), target(y,inner,pair)
            cx, cy = encoded(cal), target(y,cal,pair)
            rawcal = design(x[cal])
            for size in [8,16]:
                idx = trainids[:size]
                tx, ty = encoded(idx), target(y,idx,pair)
                rawx = design(x[idx])
                tag_n = tag+"-n"+str(size)
                table = []
                for j, penalty in enumerate(PENALTIES):
                    program = Program(shared_rows=size, private_rows=size, development_rows=32,
                                      ridge=penalty, private_scale=1.0)
                    cost = MacBudget(20000000)
                    chosen, proposals, rec = apply_program(prior,(tx,ty),(a,dy),program,cost,parameter_price=0.0001)
                    assert rec["selected_digest"] == chosen.digest and len(proposals) == 2
                    row = dict(strength=penalty, selected=rec["selected_organization"], digests={},
                               calibration={}, program=rec["program_digest"], fit_and_inner_mac=cost.used,
                               inner_scores=rec["scores"], calibration_mac=0,
                               positive_diagonal_adds=0, positive_scalar_multiplies=0)
                    for record in rec["fits"]:
                        reg = record["solve"].get("regularization",{})
                        row["positive_diagonal_adds"] += reg.get("diagonal_additions",0)
                        row["positive_scalar_multiplies"] += reg.get("scalar_multiplies",0)
                    for arm, model in proposals:
                        for k, stored in zip(old_xy, old_heads):
                            assert all(np.array_equal(v,w) for v,w in zip(head(model,k), stored))
                        mdl = head(model,"B")
                        pref = tag_n+"-j"+str(j)+"-"+arm
                        for i,part in enumerate(mdl):
                            cp[pref+"-"+str(i)] = part
                        bill = MacBudget(20000000)
                        score = predicted(model,"B",cx,bill,kind="validation")
                        assert np.allclose(score,forward(mdl,cx),rtol=1e-11,atol=1e-11)
                        row["calibration"][arm] = loss(cy,score,person[cal])
                        row["calibration_mac"] += bill.used
                        row["digests"][arm] = model.digest
                        counts["native_proposal_fits"] += 1
                    for arm, feature, val in [("svd_pca",tx,cx),("svd_raw",rawx,rawcal)]:
                        w = svd_fit(feature,ty,penalty)
                        cp[tag_n+"-j"+str(j)+"-"+arm] = w
                        pred = val @ w
                        row["calibration"][arm] = loss(cy,pred,person[cal])
                        counts[arm+"_svd_fits"] += 1
                        if arm == "svd_pca":
                            pm = next(m for k,m in proposals if k == "private")
                            weights = head(pm,"B")[0]
                            maxerr = max(maxerr,float(np.max(np.abs(weights-w))))
                            maxcal = max(maxcal,float(np.max(np.abs(forward(head(pm,"B"),cx)-pred))))
                            assert np.allclose(weights,w,rtol=1e-6,atol=1e-7)
                    table.append(row)
                    counts["native_program_trials"] += 1
                c = np.stack([x[idx][ty[:,0] == label].mean(axis=0) for label in [-1.,1.]])
                cp[tag_n+"-centers"] = c
                counts["centroid_fits"] += 1
                def best(arm, start=0):
                    return min(range(start,len(table)),key=lambda j:table[j]["calibration"][table[j]["selected"] if arm=="chosen" else arm])
                picked = {}
                for nm, arm, k in [("legacy","chosen",0),("positive","chosen",best("chosen",1)),
                    ("optional","chosen",best("chosen")),("shared_zero","shared",0),("shared_grid","shared",best("shared")),
                    ("private_zero","private",0),("private_grid","private",best("private")),
                    ("svd_pca","svd_pca",best("svd_pca")),("svd_raw","svd_raw",best("svd_raw"))]:
                    picked[nm] = [k,table[k]["selected"] if arm=="chosen" else arm]
                log.append(dict(seed=seed,task=task,pair=list(pair),size=size,roles=[r.tolist() for r in roles],
                    allocations=dict(old=[k.tolist() for k in old],fit=idx.tolist(),inner=inner.tolist(),cal=cal.tolist()),
                    prior_digest=prior.digest,prior_basis_sha256=receipt["basis_sha256"],
                    candidates=table,picked=picked))
    assert len(log)==72 and counts["native_proposal_fits"]==720
    np.savez_compressed("trained.npz",**cp)
    dump("train.json.gz",dict(conditions=log,counts=dict(counts),max_private_weight_abs_error=maxerr,
         max_private_cal_prediction_abs_error=maxcal,eligible_windows=len(usable),train_subjects=np.unique(person).tolist(),
         checkpoint_sha256=sha(Path("trained.npz").read_bytes()),wall=time.monotonic()-start,cpu=time.process_time()-cpu))
    print("TRAIN",dict(counts),maxerr,maxcal,flush=True)


if __name__=="__main__":
    if sys.argv[1]=="train":
        train()
    else:
        from held import test
        test()
