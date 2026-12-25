"""Four-output prefix completion on pinned CREMA-D derived events, NumPy only.

Requires the original research host's derived cache, not shipped with Git.
All policy updates use fitting actors. Selection chooses a single constant plan.
"""
import os
for name in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ[name] = "1"

import hashlib
import io
import json
import sys
import zipfile
from pathlib import Path
from itertools import product
import numpy as np

TRAIN = "6b45c7cae288bc2d7b85a09779158c9fad263275ffb429f37dce93ab687e99f3"
DEV = "7bbf62e40463f425d0ab554c32438756d4880947b033691b9e3f6a49732fa96a"
TEST = "dc0c90f9d1426316fff7aa618fcd9d4c1280f1b4c816c5f73cbf527758c12df7"
META = ["b0fe68f5aa08ec3ac9f3564767adf4860e286bbb79a9a1e4d49acfad69772d2c",
        "614f687422ada51c307d8d34f44bc110caa1057510f5a5c8440edf6903257995",
        "0affc284406c78b7eb75962580ba9f281f38602168b9c8d9e25bfc5d4bd83994"]
LABELS = ("ANG", "HAP", "SAD", "NEU")
PLANS = [(0, 0)] + list(product(range(1, 5), range(5)))
ETA = 1.5
FEE = .002
MODES = ("text", "spectrum", "image", "video")


def sha(x):
    return hashlib.sha256(x).hexdigest()


def load_cache(base, extra=None):
    if not __debug__:
        raise RuntimeError("enable checks")
    with zipfile.ZipFile(base / "input.zip") as z:
        items = [(z.read("R10/sync/" + p + "events.npz"),
                  z.read("R10/data_source/" + p + "sources.json")) for p in ("", "blind_")]
    holdout = extra if extra is not None else base
    items.append(((holdout / "events.npz").read_bytes(), (holdout / "sources.json").read_bytes()))
    datasets, seen, counts = [], set(), []
    for split, ((raw, meta), pin) in enumerate(zip(items, (TRAIN, DEV, TEST), strict=True)):
        doc = json.loads(meta)
        if split == 2 and extra is not None:
            assert doc["words"] == ["TSI","IWL"]
            assert doc["revision"] == "1658cd342dff90010aa843eaeebd53610a08b1dc"
            assert len(doc["clips"]) == 216
        else:
            assert sha(raw) == pin and sha(meta) == META[split]
        assert tuple(doc["emotions"]) == LABELS
        with np.load(io.BytesIO(raw), allow_pickle=False) as z:
            a, v, ids = (z[k] for k in ("A", "V", "labels"))
        keep = []
        for i, ((actor, phrase, emotion), row) in enumerate(zip(ids.tolist(), doc["clips"], strict=True)):
            name, h, _, na, nv, n, iv = row[:7]
            assert name == f"{actor+1001}_{doc['words'][phrase]}_{LABELS[emotion]}_XX"
            assert h not in seen and n == min(na, nv*8000//24)
            seen.add(h)
            # Non-overlapping supports for 320-sample windows, plus separate still.
            if (len(set(iv)) == 13 and max(iv[:5]) < iv[12] < min(iv[6:12])
                    and int(n*19.5/48)+160 <= min(int(n*24.5/48)-160, n/2)):
                keep.append(i)
        counts.append([len(ids), len(keep)])
        actors, phrase, emotion = ids[keep].astype(int).T
        low,high = [(0,48),(48,64),(64,91)][split]
        assert np.all((low <= actors) & (actors < high))
        text = [doc["words"][i] for i in phrase]
        datasets.append((actors, text, emotion, a[keep]/255., v[keep]/255.))
    assert all(set(x[0]).isdisjoint(y[0]) for j, x in enumerate(datasets) for y in datasets[:j])
    assert set(datasets[-1][1]).isdisjoint(datasets[0][1])
    assert set(datasets[-1][1]).isdisjoint(datasets[1][1])
    return datasets, counts


def encode(data, event):
    """No targets, actor identifiers or later frames enter these states."""
    words, a, v = data
    n = len(words)
    assert a.shape == (n, 20, 40) and v.shape == (n, 5, 10, 10)
    # Fixed vocabulary plus OOV. The phrase prompt is part of the request.
    text = np.array([[w == k for k in ("DFA", "TIE", "IOM")] for w in words], float)
    text = np.c_[text, 1 - text.sum(1)]
    rng = np.random.default_rng(17519)
    drive = rng.standard_normal((144, 48)) / 12
    h = np.zeros((n, 48))
    adapt = h.copy()
    trace = h.copy()
    states, visible = [], []
    for k in range(5):
        u = a[:, 4*k:4*k+4].mean(1)
        im = v[:, k].reshape(n, 100)
        signal = np.c_[text, u, im]
        h = .74*h + (signal-.4) @ drive
        spike = (np.abs(h) > .38 + adapt) * np.sign(h)
        h -= spike * (.38 + adapt)
        adapt = .8*adapt + .12*np.abs(spike)
        trace = .65*trace + spike
        visible.append(signal[:, 4:])
        if k in (0, 2, 4):
            # Fixed random leaky threshold features, no claim of V5 equivalence.
            base = np.c_[text, im, u]
            if k:
                base = np.c_[base, np.mean(visible, axis=0), visible[-1]-visible[0]]
            states.append(np.c_[base, h, trace, adapt] if event else base)
    return states


def ridge(x, y, train, query, reg):
    center = x[train].mean(0)
    scale = np.maximum(x[train].std(0), .035)
    z = (x-center) / scale
    m = z[train]
    mean = y[train].mean(0)
    gram = m.T @ m
    gram.flat[::len(gram)+1] += reg * len(train)
    # Project observations before multiplying by the full decoder weights.
    w = np.linalg.solve(gram, m.T @ (y[train]-mean))
    return mean + z[query] @ w


def banks(datasets, event):
    actors = np.concatenate([d[0] for d in datasets])
    a, v = [np.concatenate([d[i] for d in datasets]) for i in (3,4)]
    words = sum((d[1] for d in datasets), [])
    states = encode((words, a[:, :20], v[:, :5]), event)
    y = np.eye(4)[np.concatenate([d[2] for d in datasets])]
    targets = [y, a[:, 24:].reshape(len(y), -1), v[:, 12].reshape(len(y), -1),
               v[:, 6:12].reshape(len(y), -1)]
    fit = np.flatnonzero(actors < 48)
    weights = [1., *[max(1.e-4, np.var(t[fit], axis=0).mean()) for t in targets[1:]]]
    pred = []
    for t, x in enumerate(states):
        k = 2*t
        last = v[:, k].reshape(len(y), -1)
        offsets = [np.zeros_like(y), np.zeros_like(targets[1]), last, np.tile(last, (1,6))]
        resid = np.column_stack([l-o for l,o in zip(targets, offsets, strict=True)])
        # Honest out-of-actor predictions for continuation fitting.
        est = np.empty_like(resid)
        folds = [(fit[actors[fit]%4 != j], fit[actors[fit]%4 == j]) for j in range(4)]
        for tr, ev in folds + [(fit, np.flatnonzero(actors >= 48))]:
            est[ev] = ridge(x, resid, tr, ev, .65)
        p = [z+o for z,o in zip(np.split(est, [4,964,1064], axis=1), offsets, strict=True)]
        p[0] = np.exp(3*(p[0]-p[0].max(1,keepdims=True)))
        p[0] /= p[0].sum(1,keepdims=True)
        for j in range(1,4):
            p[j] = np.rint(np.clip(p[j],0,1)*255)/255
        pred.append(p)
    return actors, states, pred, targets, weights


def costs(pred, targets, scale):
    # All plans are scored offline. Policy features come from the permitted prefix.
    errors = np.stack([np.column_stack([np.mean((h-y)**2, 1)/w for h,y,w in
                       zip(step, targets, scale, strict=True)]) for step in pred], 1)
    errors[:,:,0] *= 2  # half squared l2 loss for the four-class posterior
    quality = np.exp(-errors)
    scores, ages = [], []
    for a,b in PLANS:
        age = [2 if b == j else 1 if a == j else 0 for j in range(1,5)]
        ages.append(age)
        g = quality[:,age,range(4)]
        loss = 1 - .6*g.mean(1) - .4*g.prod(1) + FEE*((a>0)+(b>0))
        scores.append(np.exp(ETA*loss))
    return np.column_stack(scores), np.asarray(ages), errors


def features(x, p, stage):
    def entropy(z):
        return -(z*np.log(z.clip(min=1.e-20))).sum(1)
    def norm(z):
        return np.sqrt(np.mean(z*z,1))
    out = [np.column_stack([entropy(p[stage][0]),p[stage][0].max(1)])]
    # Only the history of the shared input is visible. No unpurchased readout.
    im, u = x[stage][:,4:104], x[stage][:,104:144]
    out.extend([u.mean(1),u.std(1),im.std(1),im.mean(1)])
    if stage:
        out.extend([norm(im-x[0][:,4:104]), norm(u-x[0][:,104:144])])
    return np.column_stack(out)


def decisions(actors, x, p, m):
    fit, dev, test = [np.flatnonzero(mask) for mask in
                      (actors<48, (actors>=48)&(actors<64), actors>=64)]
    z0 = features(x, p, 0)
    # At t1 only the selected lane gets a new latent, never all four.
    z1 = features(x, [p[0], p[0]], 1)
    changes = m - m[:, :1]
    fixed = int(np.argmin(m[dev].mean(0)))
    idx = np.arange(len(m))
    q0 = ridge(z0, changes, fit, idx, .15)
    choice = dict(stop=np.zeros(len(m), int), fixed=np.full(len(m),fixed,int),
                  initial=q0.argmin(1), hindsight=m.argmin(1))
    table = np.zeros((len(m), 4, 5))
    immediate = changes[:,1::5]
    trials = []
    for j in range(4):
        start = 1 + 5*j
        delta = changes[:,start:start+5] - immediate[:,j:j+1]
        latent = p[1][j] - p[0][j]
        visible = np.c_[z1, np.sqrt((latent**2).mean(1))]
        q = ridge(visible, delta, fit, idx, .15)
        table[:,j] = q
        # Cross-fit late decisions for the first action's continuation target.
        selected = np.zeros(len(m), int)
        for fold in range(4):
            tr, ev = fit[actors[fit]%4 != fold], fit[actors[fit]%4 == fold]
            selected[ev] = ridge(visible, delta, tr, ev, .15).argmin(1)
        trials.append(changes[idx,start+selected])
    initial = ridge(z0, np.column_stack([np.zeros(len(m)), *trials]), fit, idx, .15)
    for name, first in [("feedback",initial.argmin(1)),
                        ("greedy",np.c_[np.zeros(len(m)),q0[:,1::5]].argmin(1)),
                        ("matched_first",np.array([PLANS[j][0] for j in choice["initial"]]))]:
        second = table[idx, np.maximum(0,first-1)].argmin(1)
        choice[name] = np.where(first,1+5*(first-1)+second,0)
    first = initial.argmin(1)
    static_second = q0[:,1:].reshape(-1,4,5)[idx,np.maximum(0,first-1)].argmin(1)
    choice["feedback_first_locked"] = np.where(first,1+5*(first-1)+static_second,0)
    return test, choice, initial, table


def summarize(test, actors, scores, ages, errors, choices):
    people = np.unique(actors[test])
    ix = np.array([np.flatnonzero(actors==i) for i in people],dtype=object)
    def block(v):
        return np.array([v[np.asarray(ids,int)].mean(0) for ids in ix])
    avg = {k:block(scores[np.arange(len(scores)),v]) for k,v in choices.items()}
    rng = np.random.default_rng(20261213)
    boot = rng.integers(len(people),size=(9999,len(people)))
    report = {}
    for k,v in choices.items():
        ce = np.log(avg[k].mean())/ETA
        a = ages[v]
        err = errors[np.arange(len(scores))[:,None],a,np.arange(4)]
        counts = np.bincount(v[test],minlength=21)
        report[k] = dict(ce=float(ce), mean_errors=block(err).mean(0).tolist(),
                         actions=float(sum(counts[i]*sum(t>0 for t in plan)
                                     for i,plan in enumerate(PLANS))/len(test)), plans=counts.tolist())
    pairs = {}
    for left, right in [("feedback","fixed"), ("feedback","initial"),
                        ("feedback","feedback_first_locked"), ("feedback","greedy"),
                        ("matched_first","initial"), ("feedback","stop")]:
        diff = np.log(avg[left][boot].mean(1)/avg[right][boot].mean(1))/ETA
        pairs[left+"-"+right] = dict(delta=report[left]["ce"]-report[right]["ce"],
                  interval=np.quantile(diff,[.025,.975]).tolist(),
                  wins=int((avg[left]<avg[right]).sum()),
                  mismatches=int((choices[left][test]!=choices[right][test]).sum()))
    return dict(people=len(people), rows=len(test), results=report, contrasts=pairs)


def run(base, native=None):
    datasets, counts = load_cache(base)
    record = dict(counts=counts, eta=ETA, fee=FEE, numpy=np.__version__)
    for event in (True,False):
        a,x,p,y,w = banks(datasets,event)
        m,ages,errors = costs(p,y,w)
        test, choices, first, second = decisions(a,x,p,m)
        key = "event" if event else "plain"
        record[key] = summarize(test,a,m,ages,errors,choices)
        if event and native is not None:
            from media_wire import replay
            record["replay"] = replay(test,p,choices["feedback"],first,second,native)
    return record


if __name__ == "__main__":
    print(json.dumps(run(Path(sys.argv[1]),*sys.argv[2:]),allow_nan=False,indent=2))
