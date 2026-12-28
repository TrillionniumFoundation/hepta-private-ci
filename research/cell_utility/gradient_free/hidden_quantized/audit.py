"""Privileged independent serial reconstruction of quantization, repair, and action margins."""
import numpy as np
from scipy.linalg import eigh

import hybrid as h
from ..hidden_aggregate import reference
from ..hidden_fit import projection as p
from ..hidden_one_pass import audit as surrogate
from ..hidden_two_pass import check
from . import codec


def quant(a, fmt):
    if fmt.startswith("f"):
        return a.astype(np.float32 if fmt == "f32" else np.float64).astype(float)
    level = 127 if fmt == "i8" else 32767
    scale = np.abs(a).max(axis=0)/level
    return np.round(a/np.maximum(scale, np.finfo(float).tiny))*scale


def stats(x, y, fmt):
    gram = x.T @ x
    indices = np.triu_indices(x.shape[1])
    values = quant(gram[indices], fmt)
    gram[indices] = gram[indices[::-1]] = values
    return gram, quant((x.T @ y).ravel(), fmt).reshape(x.shape[1], y.shape[1])


def pooled(z, y, owner, fmt):
    values = [stats(z[owner == i], y[owner == i], fmt) for i in np.unique(owner)]
    return tuple(sum(v) for v in zip(*values, strict=True))


def targets(x, y, codes, seed):
    best, direction = np.inf, None
    for choice, adjusted, inputs in surrogate.directions(x, y, codes, seed):
        gram, rhs, _, _ = surrogate.moments(adjusted, inputs, 0, 64)
        _, value = surrogate.score_candidate(gram, rhs, adjusted, len(x))
        if value < best:
            best, direction, selected = value, adjusted, choice
        if choice == [48, .75]:
            fixed = adjusted
    return direction, selected, fixed


def head(gram, rhs, repair):
    values, basis = eigh(gram, driver="evd")
    raw = None
    try:
        raw = np.linalg.solve(gram+np.eye(len(gram)), rhs)
        if not np.isfinite(raw).all():
            raw = None
    except np.linalg.LinAlgError:
        pass
    z = ((basis.T @ rhs)/((np.maximum(0., values) if repair else values)+1.)[:, None])
    return basis @ z, raw


def inspect(x, y, owners, fitted, records, prior):
    refs = [{} for _ in range(5)]
    for seed in h.SEEDS:
        masks, codes = check.masks(x, y, owners, seed)
        cache = {}
        for j, keep in enumerate(masks):
            active = x[keep], y[keep], owners[keep]
            xs, ys, os = active
            b, selected, fixed = targets(xs, ys, codes[keep], seed)
            if selected != prior["records"][str(seed)]["diagnostic"][j]["choice"]["diag"]:
                raise ArithmeticError("old zero-order choice changed")
            base = {}
            results = {}
            for arm in codec.ARMS:
                method, fmt_b, fmt = codec.route(arm)
                report = records[str(seed)]["stats"][arm]["stages"][j]
                live = fitted[seed][arm][j]
                if report["n"] != len(xs):
                    raise ArithmeticError("wrong coverage")
                layer = ()
                if method == "linear":
                    if not j:
                        sums = pooled(xs, ys, os, fmt)
                    else:
                        removed = masks[j-1] & ~keep
                        term = stats(x[removed], y[removed], fmt)
                        sums = tuple(a-bb for a, bb in zip(cache[arm], term, strict=True))
                    cache[arm] = sums
                    original = xs
                    same = True
                else:
                    real_b = b if method == "one" else fixed
                    layer = (quant(real_b, fmt_b),)
                    sums = pooled(h.hidden(xs, layer[0]), ys, os, fmt)
                    original = h.hidden(xs, real_b)
                    same = report["selected"] == (selected if method == "one" else [48, .75])
                gram, rhs = sums
                pred, raw = head(gram, rhs, fmt != "f64")
                ideal_g, ideal_r = original.T @ original, original.T @ ys
                ideal_head = np.linalg.solve(ideal_g+np.eye(len(ideal_g)), ideal_r)
                desired = (*layer, pred)
                unguarded = None if raw is None else (*layer, raw)
                results[arm] = (desired, unguarded)
                actual = reference.loss(live, xs, ys)
                weight_gap = max(np.max(np.abs(v-u)) for v, u in zip(live, desired, strict=True))
                objective_gap = abs(reference.loss(desired, xs, ys)-actual)
                readout = float(np.linalg.norm(live[-1]-ideal_head))
                info = report["numeric"]
                gram_error = float(np.linalg.norm(gram-ideal_g))
                rhs_error = float(np.linalg.norm(rhs-ideal_r))
                if (gram_error > info["gram_bound"]+1e-6 or rhs_error > info["rhs_bound"]+1e-6
                        or readout > info["readout_bound"]+1e-6):
                    raise ArithmeticError("measured perturbation outside conditional bound")
                if arm.endswith("f64"):
                    base[method] = actual
                if arm == "linear_f64" and abs(actual-prior["records"][str(seed)]["stats"][
                        "linear_delta"]["stages"][j]["actual"]) > 1e-9:
                    raise ArithmeticError("linear baseline changed")
                report.update(verified=dict(max_weight=float(weight_gap), objective=objective_gap,
                              same_selection=same, passed=bool(weight_gap < 1e-7 and objective_gap < 1e-9 and same)),
                              actual=actual, excess=actual-base[method], readout_error=readout,
                              gram_error=gram_error, rhs_error=rhs_error,
                              raw=None if raw is None else reference.loss(unguarded, xs, ys))
            refs[j][seed] = results
    return refs


def margins(x, model, numeric):
    """Absolute Euclidean logit perturbation envelope, plus a small floating-point guard."""
    radius = numeric["readout_bound"]
    if len(model) == 1:
        logits = x @ model[0]
        delta = np.linalg.norm(x, axis=1)*radius
    else:
        logits = h.hidden(x, model[0]) @ model[1]
        movement = np.linalg.norm(x, axis=1)*numeric["direction"]
        delta = np.sqrt(model[1].shape[0])*radius+movement*np.linalg.norm(model[1], ord=2)
    two = np.partition(logits, -2, axis=1)[:, -2:]
    return logits.argmax(axis=1), two[:, 1]-two[:, 0] > 2*delta+1e-7


def panel(test, models, refs, records, j, historical):
    x, y, groups = test
    pred = {name: np.stack([reference.predict(x, models[s][name][j]) for s in h.SEEDS])
            for name in codec.ARMS}
    out = {}
    for name, values in pred.items():
        method = codec.route(name)[0]
        original = pred[method+"_f64"]
        changes = values != original
        acc = np.column_stack([(values[:, ids] == y[ids]).mean(axis=1) for ids in groups])
        macro = float(acc.mean(axis=0).mean())
        raw, protected = [], []
        disagreement = 0
        for idx, seed in enumerate(h.SEEDS):
            serial, direct = refs[seed][name]
            disagreement += int((values[idx] != reference.predict(x, serial)).sum())
            if direct is not None:
                raw.append(reference.predict(x, direct))
            stats = records[str(seed)]["stats"][name]["stages"][j]
            answers, stable = margins(x, models[seed][name][j], stats["numeric"])
            if not np.array_equal(answers, values[idx]):
                raise ValueError("different prediction")
            protected.append(stable)
        direct_macro, direct_changes = None, None
        if len(raw) == len(h.SEEDS):
            raw = np.stack(raw)
            direct_macro = float(np.column_stack([(raw[:, ids] == y[ids]).mean(axis=1)
                                                 for ids in groups]).mean(axis=0).mean())
            direct_changes = int((raw != original).sum())
        guarded = np.stack(protected)
        if name == "linear_f64" and macro != historical["scores"]["linear_delta"]["macro"]:
            raise ValueError("linear panel drift")
        out[name] = dict(macro=macro, per_seed=acc.mean(axis=1).tolist(),
                         gap_bp=macro-historical["scores"]["sync_bp"]["macro"],
                         gap_two=macro-historical["scores"]["normal_delta"]["macro"],
                         serial_changes=disagreement, original_changes=int(changes.sum()),
                         certified=int(guarded.sum()), violations=int((changes & guarded).sum()),
                         raw=direct_macro, raw_changes=direct_changes)
    for name, entry in out.items():
        entry["gap_original"] = entry["macro"]-out[codec.route(name)[0]+"_f64"]["macro"]
    return dict(rows=len(y), scores=out)
