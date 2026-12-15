"""Curvature and contrast-pair test with manually differentiated recurrent cells."""
import os
import sys
from pathlib import Path

for key in ("OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "OMP_NUM_THREADS"):
    os.environ[key] = "1"
sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import argparse
import json
import numpy as np
from scipy.special import softmax
import flow
import baselines
import experiment as exp

D, C1, P1 = flow.D, flow.DC0, flow.DP0
C2, P2 = float(flow._CALL(D, 2)), float(flow._PANIC(D, 2))
METHODS = ("hx", "linear", "leak", "tanh", "hx_gate", "odd_hx", "odd_linear",
           "odd_leak", "odd_tanh", "quadratic", "learn_curve", "even_pool")
OFFSET = {"hx", "linear", "leak", "tanh"}
GAIN = {"odd_linear", "odd_leak", "odd_tanh", "even_pool"}


def init(kind, d, seed, h=16):
    p = flow.init("hx", d, h, 10, np.random.default_rng(seed))
    if kind in ("tanh", "odd_tanh"):
        p["w"] *= 1.8
    return p


def forces(kind, s, gate):
    """Centered forces, state derivatives and derivatives with respect to gate."""
    if kind in ("linear", "odd_linear", "even_pool"):
        return C1*s, P1*s, C1, P1, 0., 0.
    if kind in ("leak", "odd_leak"):
        return (0.,)*6
    if kind in ("hx", "hx_gate", "odd_hx"):
        c, p, dc, dp = flow.forces(D+s)
        if kind == "odd_hx":
            cn, pn, dcn, dpn = flow.forces(D-s)
            c, p, dc, dp = .5*(c-cn), .5*(p-pn), .5*(dc+dcn), .5*(dp+dpn)
        else:
            c, p = c-flow.C0, p-flow.P0
        if kind == "hx":
            return c, p, dc, dp, 0., 0.
        rc, rp, drc, drp = c-C1*s, p-P1*s, dc-C1, dp-P1
    elif kind in ("quadratic", "learn_curve"):
        # Saturate the Taylor remainder to avoid unbounded quadratic feedback.
        den = 1.+(s/D)**2
        q, dq = s*s/den, 2*s/den**2
        kc, kp = (.5*C2, .5*P2) if kind == "quadratic" else (0., -1.)
        rc, rp, drc, drp = kc*q, kp*q, kc*dq, kp*dq
    else:
        raise ValueError(kind)
    return C1*s+gate*rc, P1*s+gate*rp, C1+gate*drc, P1+gate*drp, rc, rp


def run(kind, p, x, *, y=None, dy=None):
    """Backpropagate CE or a supplied linear probe. Return logits, grads, wire."""
    if kind not in METHODS:
        raise ValueError(kind)
    b, w = p["b"], p["w"]
    n, t, d = x.shape
    h = len(b)
    offset = b if kind in OFFSET else 0.
    gate = 1.+np.tanh(b)
    gain = gate if kind in GAIN else 1.
    tanh = kind in ("tanh", "odd_tanh")
    pre = x @ p["win"] + offset
    m = np.zeros((n, t+1, h))
    s = a = np.zeros((n, h))
    hist = []
    for j in range(t):
        v = np.tanh(pre[:, j]+m[:, j]@w)
        if tanh:
            m[:, j+1] = gain*v
            hist.append((v,))
        else:
            c, r, dc, dr, gc, gr = forces(kind, s, gate)
            hist.append((v, dc, dr, gc, gr))
            s, a = (.62*s + .38*(-.8*c-.65*r+a+.45*gain*v),
                    .848*a+.152*.65*r)
            m[:, j+1] = .35*m[:, j]+2.6*s
    wire = m[:, 1:]
    z = np.sqrt(.01+wire**2)-.1 if kind == "even_pool" else wire
    f = np.concatenate((z.mean(axis=1), z[:, -1]), axis=1)
    logits = f@p["out"]+p["bias"]
    if y is not None:
        if dy is not None:
            raise ValueError("ambiguous derivative")
        dy = softmax(logits, axis=1)
        dy[np.arange(n), y] -= 1.
        dy /= n
    if dy is None:
        return logits, None, wire
    grad = dict(out=f.T@dy, bias=dy.sum(axis=0))
    dmean, dlast = np.split(dy@p["out"].T, 2, axis=1)
    dz = np.broadcast_to((dmean/t)[:, None], wire.shape).copy()
    dz[:, -1] += dlast
    if kind == "even_pool":
        dz *= wire/np.sqrt(.01+wire**2)
    dm = ds = da = np.zeros_like(s)
    dg = np.zeros_like(b)
    du = np.empty_like(wire)
    for j in reversed(range(t)):
        dm = dm+dz[:, j]
        if tanh:
            v, = hist[j]
            du[:, j] = dm*gain*(1.-v*v)
            dg += (dm*v).sum(0)
            dm = du[:, j]@w.T
        else:
            v, dc, dr, gc, gr = hist[j]
            ds = ds+2.6*dm
            du[:, j] = .171*gain*ds*(1.-v*v)
            dm = .35*dm+du[:, j]@w.T
            if kind in GAIN:
                dg += (.171*ds*v).sum(0)
            elif kind not in OFFSET:
                dg += (-.304*ds*gc+.65*(.152*da-.38*ds)*gr).sum(0)
            ds, da = ((.62-.304*dc-.247*dr)*ds+.152*.65*dr*da,
                      .38*ds+.848*da)
    flat = du.reshape(-1, h)
    grad.update(win=x.reshape(-1, d).T@flat, w=m[:, :-1].reshape(-1, h).T@flat,
                b=flat.sum(0) if kind in OFFSET else dg*(1.-np.tanh(b)**2))
    return logits, grad, wire


def transform(x, y, pair):
    return (np.concatenate((x, -x)), np.tile(y, 2)) if pair else (x, y)


def train(name, data, kind, seed, pair, epochs=30):
    (x, y, _), (dev, yd, _), (test, yt, _) = data
    p = init(kind, x.shape[-1], seed)
    rng = np.random.default_rng(1000+seed)
    mom, vel = [{k: np.zeros_like(v) for k, v in p.items()} for _ in range(2)]
    dev, yd = transform(dev, yd, pair)
    best, selected = np.inf, None
    step, chosen = 0, epochs
    for epoch in range(1, epochs+1):
        idx = rng.permutation(len(y))
        for block in range(0, len(y), 48):
            sel = idx[block:block+48]
            xb, yb = transform(x[sel], y[sel], pair)
            _, grad, _ = run(kind, p, xb, y=yb)
            step += 1
            exp.adam(p, grad, mom, vel, step)
        if name == "digits":
            val = exp.ce(run(kind, p, dev)[0], yd)
            if val < best:
                selected = {k: v.copy() for k, v in p.items()}
                best, chosen = val, epoch
    if selected is not None:
        p = selected
    dev_logits = run(kind, p, dev)[0]
    test, yt = transform(test, yt, pair)
    logits, _, wire = run(kind, p, test)
    if not np.isfinite(logits).all() or not np.isfinite(dev_logits).all():
        raise FloatingPointError((kind, seed))
    res = dict(kind=kind, seed=seed, params=sum(a.size for a in p.values()),
               epoch=chosen, dev_ce=exp.ce(dev_logits, yd),
               dev_acc=float(np.mean(dev_logits.argmax(1)==yd)), **exp.metrics(logits, yt, None))
    if kind not in OFFSET:
        res["gate"] = [float(v) for v in (1.+np.tanh(p["b"]))]
    if pair:
        left, right = np.split(wire, 2)
        res["even_wire_ratio"] = float(np.linalg.norm((left+right)/2)/np.linalg.norm(left))
    return res, p


def save(path, obj):
    path.write_text(json.dumps(obj, allow_nan=False, ensure_ascii=False,
                               separators=(",", ":"))+"\n")


def main():
    arg = argparse.ArgumentParser()
    arg.add_argument("--datasets", nargs="+", default=("audio","digits"))
    arg.add_argument("--seeds", nargs="+", default=exp.SEEDS, type=int)
    arg.add_argument("--methods", nargs="+", default=METHODS, choices=METHODS)
    arg.add_argument("--tasks", nargs="+", default=("pair", "clean"), choices=("pair", "clean"))
    arg.add_argument("--out", type=Path, default=HERE)
    args = arg.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    for task in args.tasks:
        for name in args.datasets:
            data = exp.load_data(name, HERE.parents[1]/"audio")
            rows = []
            for seed in args.seeds:
                for kind in args.methods:
                    r, _ = train(name, data, kind, seed, pair=(task=="pair"))
                    print(name, task, seed, kind, round(r["acc"], 5), flush=True)
                    rows.append(r)
            save(args.out/f"{name}_{task}.json", rows)


if __name__ == "__main__":
    main()
