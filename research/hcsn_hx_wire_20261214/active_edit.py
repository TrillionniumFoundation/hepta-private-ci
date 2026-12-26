"""Direct, selective mode design for the existing HX cell, no backpropagation."""

import json
from pathlib import Path
from time import perf_counter, thread_time

import numpy as np
from scipy.optimize import minimize_scalar
from threadpoolctl import threadpool_limits

import flow
from paired import Native, forward, bench, exp, edit


def minimum(m):
    """Minimum margin by sample and pair. Native wire includes m_0."""
    x = flow.D + (m[:, 1:] - (1 - flow.RHO)*m[:, :-1]) * (flow.SCALE/flow.RHO)
    return x.reshape(len(x), x.shape[1], 8, 2).min((1, 3))


def bias_search(engine, W, steps, guard=0.006):
    """Bracket a silent response near contact separately for every pair."""
    directions = np.tile([[-1., 0.], [0., -1.]], (1, 8))
    lo, hi = np.zeros((2, 8)), np.full((2, 8), 12.)
    for i in range(17):
        radius = (lo+hi)*0.5
        b = directions*np.repeat(radius, 2, axis=1)
        pre = np.repeat(b[:, None], steps, axis=1)
        near = minimum(engine.forward(pre, W)[0]) < guard
        hi = np.where(near, radius, hi)
        lo = np.where(near, lo, radius)
    return directions*np.repeat(lo, 2, axis=1)


def paired_design(engine, X, Y, *, scales=(0.125, 0.4, 1.25), horizon=64):
    """Choose a channel pair, sign, amplitude and bias on training rows only."""
    n = len(X)
    win, W, modes = edit.synthesize(X, Y)
    B = bias_search(engine, W, horizon)
    b0 = np.zeros(16)
    probes = []
    p = bench.initial(X.shape[-1], 13)
    p['w'] = W
    for bias in B:
        for sign in (-1., 1.):
            for scale in scales:
                cand = dict(p, b=bias, win=win*(sign*scale))
                _, (_, m, _, F), _ = forward(engine, cand, X)
                rate = (minimum(m) <= 0).mean(0)
                standardized = ((F-F.mean(0))/(F.std(0)+1e-10)).reshape(n, 2, 8, 2)
                probes.append((cand, rate, standardized))
    Z = np.zeros((n, 0))
    details = []
    centered = Y-Y.mean(0)
    p["b"] = b0
    for j in range(8):
        best = None
        for cand, rate, F in probes:
            if not (0.05 <= rate[j] <= 0.95):
                continue
            Q = np.column_stack((Z, F[:, :, j].reshape(n, 4)))
            C = Q.T @ centered
            score = np.sum(C * np.linalg.solve(Q.T@Q + 0.003*n*np.eye(Q.shape[1]), C))
            if best is None or score > best[0]:
                best = score, cand, Q, rate[j]
        if best is None:
            raise RuntimeError(f"No eligible pair {j}, {[rate[j] for _,rate,_ in probes]}")
        _, q, Z, fraction = best
        s = slice(2*j, 2*j+2)
        p['win'][:, s] = q['win'][:, s]
        p['b'][s] = q['b'][s]
        details.append(dict(mode=modes[j], train_fraction=float(fraction),
                            signed_scale=float(win[:, 2*j]@q['win'][:, 2*j]), offset=q['b'][s].tolist()))
    _, (_, m, _, F), _ = forward(engine, p, X)
    np.testing.assert_array_equal((minimum(m) <= 0).mean(0), [a['train_fraction'] for a in details])
    return p, F, details


def readout(F, Y, lam, method):
    """Standardized linear regression or regularized shared-covariance LDA."""
    sd, mean = F.std(0)+1e-10, F.mean(0)
    Z = (F-mean)/sd
    reg = lam*len(F)*np.eye(Z.shape[1])
    if method == "ridge":
        weight = np.linalg.solve(Z.T@Z+reg, Z.T@Y)/sd[:, None]
        bias = Y.mean(0)-mean@weight
    elif method == "lda":
        M = (Y.T@Z)/Y.sum(0)[:, None]
        E = Z-Y@M
        B = np.linalg.solve(E.T@E + reg, M.T*len(F))
        weight = B/sd[:, None]
        bias = np.log(Y.mean(0)) - 0.5*(B*M.T).sum(0) - mean@weight
    else:
        raise ValueError(method)
    return weight, bias


def temperature(task, kind, logits, labels):
    if task == "audio":
        # Fixed on training-speaker leave-one-out exploratory calibration.
        return {"adam": 1., "direct": 0.22, "flat": 0.113}[kind]
    return float(minimize_scalar(lambda t: exp.ce(t*logits, labels),
                                 bounds=(0, 100), method="bounded").x)


def infer(engine, p, x):
    if "win" in p:
        return forward(engine, p, x)[0]
    return x.reshape(len(x), -1) @ p["out"] + p["bias"]


def timed(engine, task, kind, data, seed):
    (x, y, _), (v, labels, _), (t, target, speaker) = data
    wall, cpu = perf_counter(), thread_time()
    details = []
    if kind == "adam":
        _, p, _, (valid, raw, _) = bench.fit(engine, task, data, seed)
    else:
        if kind == "flat":
            p, features = {}, x.reshape(len(x), -1)
        elif kind == "direct":
            p, features, details = paired_design(engine, x, np.eye(10)[y])
        else:
            raise ValueError(kind)
        p["out"], p["bias"] = readout(features, np.eye(10)[y], 0.002, "lda")
        valid = infer(engine, p, v)
        raw = infer(engine, p, t)
    scale = temperature(task, kind, valid, labels)
    p["out"] *= scale
    p["bias"] *= scale
    out = scale*raw
    elapsed, thread = perf_counter() - wall, thread_time() - cpu
    check = infer(engine, p, t)
    np.testing.assert_allclose(check, out, rtol=0, atol=2e-8)
    result = dict(seed=seed, kind=kind, s=elapsed, cpu=thread, parameters=sum(a.size for a in p.values()),
                  scale=scale, test=exp.metrics(check, target, speaker),
                  error=float(abs(check-out).max()))
    return result, p, details


def rates(engine, p, x):
    _, (_, m, _, _), counts = forward(engine, p, x)
    hits = minimum(m) <= 0
    return dict(pair=hits.mean(0).tolist(), any=float(hits.any(1).mean()),
                cell_step=float(counts[0]/(len(x)*16*x.shape[1])),
                repeat=float(counts[2]/(len(x)*16)), low=float(counts[3]), high=float(counts[4]))


def controls(engine, p, task, data):
    (x, y, _), (v, labels, _), (t, target, speaker) = data
    silent = np.zeros((1, 64, x.shape[-1]))
    control = dict(train=rates(engine, p, x), test=rates(engine, p, t),
                   zero_min=minimum(forward(engine, p, silent)[1][1])[0].tolist())
    if min(control["zero_min"]) < 0.006 or min(control["train"]["pair"]) < 0.05:
        raise AssertionError("Selective firing failed")
    ref = flow.run("hx", p, t, kernel=flow.exact)[0]
    actual = infer(engine, p, t)
    control.update(exact_max=float(abs(ref-actual).max()),
                   exact_disagreements=int(np.sum(ref.argmax(1) != actual.argmax(1))))
    for mode in ("linear", "no_panic", "events"):
        batches = []
        for rows in [x, v, t]:
            if mode == "events":
                m = forward(engine, p, rows)[1][1]
                u = flow.D+(m[:, 1:]-(1-flow.RHO)*m[:, :-1])*(flow.SCALE/flow.RHO)
                down = (u <= 0) & (np.concatenate([np.full_like(u[:, :1], flow.D), u[:, :-1]], 1)>0)
                batches.append(np.column_stack((down.mean(1), down[:, -1])))
            else:
                batches.append(flow.run(mode, p, rows)[1])
        w, b = readout(batches[0], np.eye(10)[y], 0.002, "lda")
        z = temperature(task, "direct", batches[1] @ w + b, labels)
        control[mode] = exp.metrics(z * (batches[2] @ w + b), target, speaker)
    return control


def paired_summary(blocks, kind, task):
    times = np.array([r[kind]["s"] for r in blocks])
    ratios = np.array([r["adam"]["s"]/r[kind]["s"] for r in blocks])
    cpu = np.array([r["adam"]["cpu"]/r[kind]["cpu"] for r in blocks])
    tests = [r[kind]["test"] for r in blocks]
    def vector(m):
        if task == "audio":
            return np.array([m["speaker"][s] for s in sorted(m["speaker"])])
        return np.unpackbits(np.frombuffer(bytes.fromhex(m["correct"]), "uint8"))[:m["n"]].astype(float)
    differences = np.mean([vector(r[kind]["test"])-vector(r["adam"]["test"]) for r in blocks], axis=0)
    resampled = np.random.default_rng(2809).choice(differences, size=(10000, len(differences))).mean(1)
    return dict(mean_acc=float(np.mean([t["acc"] for t in tests])),
                mean_ce=float(np.mean([t["ce"] for t in tests])),
                median_s=float(np.median(times)), median_speed=float(np.median(ratios)),
                speed_range=[float(ratios.min()), float(ratios.max())], median_cpu=float(np.median(cpu)),
                delta_acc=float(differences.mean()), paired_interval=np.quantile(resampled, [0.025, 0.975]).tolist())


def compare(engine, task):
    data = exp.load_data(task, Path(__file__).resolve().parent.parent/"audio")
    kinds = ["adam", "direct", "flat"]
    blocks = []
    for seed in (7, *exp.SEEDS):
        block = {}
        for kind in np.random.default_rng(seed+9013).permutation(kinds).tolist():
            block[kind], weights, details = timed(engine, task, kind, data, seed)
            if kind == "direct":
                selected, modes = weights, details
        if seed != 7:
            blocks.append(block)
    for kind in ["direct", "flat"]:
        if len(set(b[kind]["test"]["correct"] for b in blocks)) != 1:
            raise AssertionError("Deterministic designs differ across timing runs")
    summary = {k:paired_summary(blocks, k, task) for k in kinds}
    print(task, summary, flush=True)
    return dict(blocks=blocks, summary=summary, modes=modes,
                weights={k:v.tolist() for k,v in selected.items()},
                controls=controls(engine, selected, task, data))


if __name__ == "__main__":
    with threadpool_limits(limits=1):
        start = perf_counter()
        native = Native()
        results = dict(compile_s=perf_counter()-start)
        for name in ["digits", "audio"]:
            results[name] = compare(native, name)
    Path(__file__).with_suffix(".json").write_text(
        json.dumps(results, indent=2, allow_nan=False)+"\n", encoding="utf-8")
