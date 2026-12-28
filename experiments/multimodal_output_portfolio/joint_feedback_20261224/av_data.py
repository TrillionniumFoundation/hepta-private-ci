"""Training-only calibration, causal encoders, actor-fold proposals and gates."""
import json
import os
from hashlib import sha256
from pathlib import Path

import numpy as np
import scipy.linalg

from resource_opt import quadratic, require
from switch import phase

KINDS = ("raw", "phase", "hx")
CUTS = (0, 27, 91, 107, 171)


def dump(path, data):
    payload = json.dumps(data, sort_keys=True, indent=2, allow_nan=False) + "\n"
    path.write_text(payload)
    return payload


def digest(path):
    return sha256(Path(path).read_bytes()).hexdigest()


def identity(data):
    h = sha256()
    for k, v in sorted(data.items()):
        h.update(f"{k}|{v.shape}|{v.dtype.str}|".encode())
        h.update(v.tobytes())
    return h.hexdigest()


def load(root, group):
    d = json.loads(Path("av-prefix.json").read_bytes())
    with np.load(root / "prefix.npz", allow_pickle=False) as r:
        subset = {}
        for k in ("group", "actor", "x", "y"):
            a = r[k]
            require(sha256(a.tobytes()).hexdigest() == d["digests"][k], "panel ID")
            subset[k] = a[r["group"] == group]
    return tuple(subset[k] for k in ("actor", "x", "y"))


def weights(ids):
    labels, inverse, sizes = np.unique(ids, return_inverse=True, return_counts=True)
    p = 1. / (len(labels)*sizes[inverse])
    require(abs(p.sum() - 1.) < 1e-12, "equal-person law")
    return p


def standardize(x, w):
    m = w @ x
    scale = np.sqrt(w @ (x - m)**2)
    keep = scale > 1.e-12
    require(keep.sum() > 0, "constant matrix")

    def apply(z):
        return ((z[:, keep] - m[keep]) / scale[keep]).clip(-5., 5.) / np.sqrt(keep.sum())

    return apply


def axis(x, w, rank):
    z = (x - w @ x)*np.sqrt(w[:, None])
    values, vectors = np.linalg.eigh(z.T @ z)
    v = vectors[:, :-rank-1:-1]
    v *= np.sign(v[abs(v).argmax(0), np.arange(rank)])
    require(values[-rank] > 1e-14, "projection rank")
    return v


def simplex(a):
    ordered = np.sort(a, axis=1)[:, ::-1]
    levels = (ordered.cumsum(1) - 1) / np.arange(1, a.shape[1]+1)
    i = (ordered > levels).sum(1)
    v = np.maximum(a - levels[np.arange(len(a)), i-1, None], 0.)
    require(abs(v.sum(1)-1).max() < 1e-10, "simplex")
    return v


def experts(w, train, target, infer):
    center = w @ target
    result = [np.broadcast_to(center, (len(infer), len(center)))]
    for t in (4, 8):
        x = train[:, :t].reshape(len(train), -1)
        f = standardize(x, w)
        z = f(x)
        mean = w @ z
        u = z - mean
        cross = u.T * (w*len(x))
        beta = scipy.linalg.solve(cross @ u + np.eye(u.shape[1]),
                                  cross @ (target - center), assume_a="pos")
        test = f(infer[:, :t].reshape(len(infer), -1))
        output = center + (test - mean) @ beta
        output[:, :27] = simplex(output[:, :27])
        output[:, 27:] = output[:, 27:].clip(0., 1.)
        result.append(output)
    return np.stack(result, 1)


def crossfit(people, x, y):
    actors = list(dict.fromkeys(people.tolist()))
    require(len(actors) == 56, "training actors")
    p = np.full((len(y), 3, y.shape[1]), np.nan)
    for fold in np.array_split(actors, 7):
        held = np.isin(people, fold)
        require(len(set(people[~held])) == 48 and np.isnan(p[held]).all(), "exclusion")
        p[held] = experts(weights(people[~held]), x[~held], y[~held], x[held])
    require(np.isfinite(p).all(), "coverage")
    return p


def gram(proposals, y):
    return np.stack([quadratic(*proposals[:, :, a:b].transpose(1, 0, 2), y[:, a:b], a == 0)
                     for a, b in zip(CUTS, CUTS[1:])], 1)


def projection(x, w):
    raw = x.reshape(-1, x.shape[-1])
    mass = np.repeat(w/8, 8)
    norm = standardize(raw, mass)
    z = norm(raw)
    center = mass @ z
    v = axis(z, mass, 16)
    sigma = np.sqrt(mass @ ((z - center) @ v)**2)

    def encode(test):
        t = norm(test.reshape(-1, test.shape[-1]))
        return np.tanh((t - center) @ v / sigma).reshape(len(test), 8, 16)

    return encode


def encodings(drives):
    import torch
    from hepta_flow import BoundaryFlow
    torch.set_num_threads(1)
    seq = torch.tensor(drives, dtype=torch.float64)
    with torch.inference_mode():
        b = seq.new_full((4,), .8675)
        layer = .025*torch.eye(4, dtype=seq.dtype)
        path = []
        h = torch.zeros_like(seq[:, 0])
        for x in seq.unbind(1):
            h = phase(torch, h + .25*x, b, layer, b, steps=1)
            path.append(h)
        phase_readout = torch.stack(path, 1).numpy()
        hx = BoundaryFlow(dtype=torch.float64, whiten=False)
        boundary = []
        mismatch, mass, smallest = 0., 0., 1.
        for u in seq.split(48):
            left = hx(u[:, :4])
            right = hx(u[:, 4:], state=left.state)
            full = hx(u)
            joined = torch.cat((left.boundary, right.boundary), 1)
            mismatch = max(mismatch, float(abs(joined - full.boundary).max()))
            e = full.first_passage
            waiting = e.clone()
            waiting[:, 1:] += e[:, :-1]
            waiting[:, 2:] += e[:, :-2]
            mass = max(mass, float(abs(waiting + full.active - 1.).max()))
            smallest = min(smallest, float(e.min()), float(full.active.min()))
            boundary.append(joined.numpy())
        require(mismatch < 1e-12 and mass < 1e-12 and smallest >= -1.e-11, "flow")
    return dict(raw=drives, phase=phase_readout, hx=np.concatenate(boundary)), dict(
        rows=len(drives), min_mass=smallest, mass_error=mass, split_error=mismatch,
        torch=torch.__version__, numpy=np.__version__)


def gate(x, w, rule=None):
    h, r = [a.reshape(len(a), -1) for a in np.split(x, 2, 1)]
    if rule is None:
        u = axis(h, w, 1)[:, 0]
        v = axis(r, w, 1)[:, 0]
        cut = float(np.median(h @ u))
        z = (h @ u > cut).astype(int)
        rule = dict(u=u.tolist(), v=v.tolist(), cut=cut,
                    late=[float(np.median((r @ v)[z == j])) for j in (0, 1)])
    early = (h @ rule["u"] > rule["cut"]).astype(int)
    late = 2*early + (r @ rule["v"] > np.array(rule["late"])[early])
    require(np.array_equal(early, late // 2), "history")
    return late, rule


def distance(visible):
    require(visible.shape[1:] == (4, 2, 2), "no target entry")
    return (visible[:, :, 0, 0] + visible[:, :, 1, 1] - 2*visible[:, :, 0, 1]).sum(1)


def assemble(people, w, p, y, paths, rules=None):
    fit = rules is None
    q = gram(p, y)
    if fit:
        d = 4*(w @ q[:, :, 2, 2])
        require(d.min() > 1e-12, "scales")
        rules = dict(scale=d.tolist())
    q = q / np.asarray(rules["scale"])[None, :, None, None]
    z = distance(q[:, :, :2, :2])
    if fit:
        rules["thresholds"] = np.quantile(z, [.25, .5, .75]).tolist()
    data = dict(q=q, w=w, people=people, distance=np.searchsorted(rules["thresholds"], z))
    for kind in KINDS:
        data[kind], rule = gate(paths[kind], w, rules.get(kind))
        if fit:
            rules[kind] = rule
    return data, rules


def counts(data):
    return {k: np.bincount(data[k], minlength=4).tolist() for k in (*KINDS, "distance")}


def prepare(root):
    people, x, y = load(root, 0)
    w = weights(people)
    p = crossfit(people, x, y)
    features, check = encodings(projection(x, w)(x))
    data, rules = assemble(people, w, p, y, features)
    sizes = counts(data)
    require(min(map(min, sizes.values())) > 0, "unseen bin")
    np.savez(root / "av-train.npz", **data)
    dump(root / "rules.json", rules)
    return dict(train=identity(data), gates=digest(root / "rules.json"),
                prefixes=digest("av-prefix.json"), groups=sizes, scale=rules["scale"],
                check=check, source=digest(__file__), folds=7, actors=56)


def heldout(root, group, locked):
    require(group in (1, 2, 3) and locked["source"] == digest(__file__) and
            digest("av-prefix.json") == locked["prefixes"] and
            digest(root / "rules.json") == locked["gates"], "frozen rules")
    rules = json.loads((root / "rules.json").read_bytes())
    people, x, y = load(root, 0)
    w = weights(people)
    ids, a, b = load(root, group)
    require(not set(people) & set(ids), "independent actors")
    p = experts(w, x, y, a)
    features, check = encodings(projection(x, w)(a))
    data, _ = assemble(ids, weights(ids), p, b, features, rules)
    return data, check


if __name__ == "__main__":
    os.umask(0o077)
    root = Path(os.environ["AV_CACHE"])
    print(dump(Path("av-training.json"), prepare(root)))
