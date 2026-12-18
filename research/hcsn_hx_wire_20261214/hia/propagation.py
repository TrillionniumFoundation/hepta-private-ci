"""Evaluate sufficient class-retention inequalities for fixed Q24 networks.

This is float64 evaluation of the analytic bounds in HIA_RUNTIME.md. It
does not enclose the roundoff of the floating-point reference trajectories.
"""
import argparse
import json
from pathlib import Path

import numpy as np

import experiment
import flow
from .gate import Q


def constants():
    h = flow.HX0
    a = h.a
    z = h._z(h.r)
    u = max(1., (h.K + h.D - h.Q) / (h.r * h.B))
    v = (h.D - h.Q) / (h.B * h.sigma**2 * z)
    t = (np.sqrt((a*h.s)**2 + 4) - a*h.s) / 2
    lp = 4 * t * np.exp(-.5 * (t + a*h.s)**2) / (np.pi * h.s)
    if not (h.D >= 0 and h.Q <= 0 and a < 0 and v < 1.6 and u + v < 5.1 and lp < 1.88):
        raise ValueError("default HX bounds no longer apply")
    return dict(U=u, V=v, Cx_bound=u+v, Px_bound=lp)


def pair_bound(kind, steps, weights):
    g = {"hx": .65, "excitable": 1.8}[kind]
    h = flow.DT
    eps = flow.RATE
    j = max(abs(1-h*(1+.8*5.1)), abs(1-h+h*g*1.88))
    b = 1.5 / Q
    w = np.abs(weights["w"])
    x = a = m = np.zeros(w.shape[0])
    history = []
    for _ in range(steps):
        x, a = (j*x + h*a + h*flow.DRIVE*(m @ w) + h*g*b,
                abs(1-h*eps)*a + h*eps*g*(1.88*x+b))
        m = abs(1-flow.RHO)*m + flow.RHO/flow.SCALE*x
        history.append(m)
    radii = np.concatenate((np.mean(history, axis=0), m))
    out = weights["out"]
    return np.einsum("f,fij->ij", radii, np.abs(out[:, :, None] - out[:, None, :]))


def local_pair_bound(kind, data, weights):
    """Tighten the same bounds along each nominal trajectory."""
    h, eps, rho = flow.DT, flow.RATE, flow.RHO
    g, k = (.65 if kind == "hx" else 1.8), .8
    w, model = weights["w"], flow.HX0
    x = np.full((len(data), len(w)), flow.D)
    a = m = dx = da = dm = np.zeros_like(x)
    b = 1.5 / Q
    pre = data @ weights["win"] + weights["b"]
    history = []
    for j in range(pre.shape[1]):
        z = pre[:, j] + m @ w
        c, p, dc, dp = flow.exact(x)
        # Lipschitz bounds on C' and P' using the ODE for E and the
        # differentiated image formula for F. Valid across x = 0 by C1.
        u = np.maximum(0., x + dx)
        eu = np.exp(u)
        ex = eu + 1.6
        src = model.delta * eu + (model.K + model.D - model.Q) / model.B
        exx = 2 * ((model.r * eu + src) / model.sigma**2 + abs(model.a)*ex)
        lc = exx + 2 * ex**2
        fx = np.sqrt(2 / np.pi)/model.s
        fxx = fx * (u / model.s**2 + 2 * abs(model.a))
        lp = 2 * (fxx + fx**2)
        jc = np.abs(1-h*(1+k*dc+g*dp)) + h*(k*lc+g*lp)*dx
        jp = np.minimum(1.88, np.abs(dp) + lp * dx)
        dz = dm @ np.abs(w)
        dv = dz / np.cosh(np.maximum(0., np.abs(z) - dz))**2
        dx, da = (jc*dx + h*da + h*flow.DRIVE*dv + h*g*b,
                  abs(1-h*eps)*da + h*eps*g*(jp*dx+b))
        dm = abs(1-rho)*dm + rho/flow.SCALE*dx
        history.append(dm)
        run = g * (p-flow.P0)
        x, a = (x + h*(-(x-flow.D)-k*(c-flow.C0)-run+a+flow.DRIVE*np.tanh(z)),
                a + h*eps*(run-a))
        m = (1-rho)*m + rho*(x-flow.D)/flow.SCALE
    radius = np.concatenate((np.mean(history, axis=0), dm), axis=1)
    out = weights["out"]
    return np.einsum("nf,fij->nij", radius, np.abs(out[:, :, None] - out[:, None, :]))


def results(folder, audio):
    summary = []
    for dataset in ("audio", "digits"):
        x, _, _ = experiment.load_data(dataset, audio)[-1]
        for kind in ("hx", "excitable"):
            rows = []
            for seed in experiment.SEEDS:
                with np.load(folder / f"{dataset}_{seed}_{kind}.npz", allow_pickle=False) as a:
                    p = dict(a)
                bound = pair_bound(kind, x.shape[1], p)
                logits = flow.run(kind, p, x, kernel=flow.exact)[0]
                pred = logits.argmax(1)
                gap = logits.max(1, keepdims=True) - logits
                gap[np.arange(len(pred)), pred] = np.inf
                slack = (gap - bound[pred]).min(1)
                missing = np.flatnonzero(slack <= 0)
                refined = slack.copy()
                if len(missing):
                    alt = local_pair_bound(kind, x[missing], p)
                    local = np.minimum(alt[np.arange(len(missing)), pred[missing]], bound[pred[missing]])
                    refined[missing] = (gap[missing]-local).min(axis=1)
                rows.append(dict(seed=seed, refined_count=int((refined > 0).sum()),
                                 min_refined_slack=float(refined.min()), samples=len(pred), pass_count=int((slack > 0).sum()),
                                 max_pair_bound=float(bound.max()), min_slack=float(slack.min())))
            summary.append(dict(dataset=dataset, kind=kind, rows=rows,
                                total=sum(r["samples"] for r in rows),
                                refined=sum(r["refined_count"] for r in rows),
                                passed=sum(r["pass_count"] for r in rows)))
    return summary


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--checkpoints", type=Path, default=Path("../ckpts"))
    p.add_argument("--audio", default="../audio")
    args = p.parse_args()
    data = dict(profile=constants(), comparisons=results(args.checkpoints, args.audio))
    print(json.dumps(data, allow_nan=False, indent=2))
