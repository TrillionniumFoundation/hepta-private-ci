"""Counterfactual refits from original surviving rows, with independent integer weighting."""
from hashlib import sha256

import numpy as np
from scipy.linalg import cho_factor, cho_solve

from ..hidden_kernel import audit as reference
from ..hidden_packed import codec as q
from . import shares as s


def refit(feature, x, label):
    cfg = feature.cfg
    z = feature.transform(x)
    full = q.encode(z, label, cfg)
    scales = np.frombuffer(full, "<f4", cfg.d, offset=1).astype(float)
    raw = np.frombuffer(full, np.uint8, offset=1+4*cfg.d)
    planes = np.unpackbits(raw, bitorder="little")[:cfg.n*cfg.bits].reshape(-1, cfg.bits)
    top = 2**(cfg.bits-1)-1
    signed = planes.astype(float) @ (2.**np.arange(cfg.bits))-top
    rows, columns = np.triu_indices(cfg.d)
    r = np.zeros((cfg.d, cfg.d))
    r[rows, columns] = signed/top*scales[columns]
    return np.rint((r.T @ r)[rows, columns]*2.**32).astype(np.int64)


def weight(values, n):
    a = np.abs(values)*3369
    result = (a+5*n)//(10*n)
    result -= ((a % (10*n)) == 5*n) & ((result & 1) == 1)
    return result*np.sign(values)


def build(parts, domains, cfg, stale=None):
    g = np.zeros((cfg.d, cfg.d), np.int64)
    b = np.zeros((cfg.d, 10), np.int64)
    i, j = np.triu_indices(cfg.d)
    for t, (value, count) in sorted(parts.items()):
        upper = weight(value, stale[t] if stale is not None else count)
        full = np.empty_like(g)
        full[i, j] = full[j, i] = upper
        g += full
        b[:, domains[t]] += full[:, -1]
    check = sha256(g[i, j].tobytes()+b.tobytes())
    for t, (v, n) in sorted(parts.items()):
        check.update(s.PART.pack(t, domains[t], n))
        check.update(v.tobytes())
    solution = cho_solve(cho_factor(g.astype(float)*2.**-32+cfg.ridge*np.eye(cfg.d)),
                         b.astype(float)*2.**-32)
    return solution, check.digest()


def inspect(reverse, raw, indices, domains, feature, test, heads, digests, logs):
    cfg = feature.cfg
    arms = ("shares", "pooled", "float", "stale")
    pred = {a: {tag: [] for tag in test} for a in arms}
    truth = {t: np.eye(10)[np.full(len(x), domains[t])] for t, x in raw.items()}
    for phase, (live, _, gone) in enumerate(s.schedule(reverse)):
        # Every retained share is re-encoded from rows. No receipt packets or past sums are reused.
        tasks = sorted({t for t, m in live})
        parts, pooled = {}, {}
        matrix, target, weights = [], [], []
        for t in tasks:
            portions = [indices[key] for key in live if key[0] == t]
            ids = np.sort(np.concatenate(portions))
            if len(np.unique(ids)) != len(ids):
                raise ArithmeticError("overlapping allocation")
            subtotal = sum(refit(feature, raw[t][rows], domains[t]) for rows in portions)
            parts[t] = subtotal, len(ids)
            pooled[t] = ((subtotal if len(portions) == 1 else refit(feature, raw[t][ids], domains[t])),
                         len(ids))
            matrix.append(feature.transform(raw[t][ids]))
            target.append(truth[t][ids])
            weights.append(np.full(len(ids), 336.9/len(ids)))
        inputs = np.vstack(matrix), np.vstack(target), np.concatenate(weights), cfg.ridge
        serial, check = build(parts, domains, cfg)
        combined, _ = build(pooled, domains, cfg)
        stale, _ = build(parts, domains, cfg, {t: len(raw[t]) for t in tasks})
        oracle = reference.batch(*inputs)
        models = dict(shares=heads[phase], pooled=combined, float=oracle, stale=stale)
        comparison, mismatches = {}, 0
        for tag, (test_x, _, _) in test.items():
            for arm, model in models.items():
                pred[arm][tag].append((test_x @ model).argmax(axis=1))
            current = pred["shares"][tag][-1]
            mismatches += int(np.sum(current != (test_x @ serial).argmax(axis=1)))
            comparison[tag] = {a: int(np.sum(current != pred[a][tag][-1])) for a in arms[1:]}
            if gone:
                comparison[tag]["unchanged"] = int(np.sum(current != pred["shares"][tag][-2]))
        objective = {a: reference.loss(*inputs, model) for a, model in models.items()}
        loss_gap = abs(objective["shares"]-reference.loss(*inputs, serial))
        diff = float(np.abs(heads[phase]-serial).max())
        same = check == digests[phase]
        logs[phase].update(verified=(same and diff < 1e-7 and loss_gap < 1e-9 and not mismatches),
            integer=same, difference=diff, loss_error=loss_gap, serial_changes=mismatches,
            pooled_difference=float(np.linalg.norm(combined-heads[phase])),
            comparison=comparison, objective=objective,
            excess={a: v-objective["float"] for a, v in objective.items() if a != "float"})
    return pred
