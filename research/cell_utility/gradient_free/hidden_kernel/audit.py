"""Independent all-live-row normal equations and task-level comparisons."""
import numpy as np
from scipy.linalg import cho_factor, cho_solve

import hybrid as h
from ..hidden_stream import audit as prior, protocol as p
from . import kernel as k


def batch(x, y, weights, ridge):
    wx = x*np.sqrt(weights)[:, None]
    wy = y*np.sqrt(weights)[:, None]
    gram = wx.T @ wx+ridge*np.eye(wx.shape[1])
    return cho_solve(cho_factor(gram), wx.T @ wy)


def loss(x, y, weights, ridge, b):
    return float((np.sum((x @ b-y)**2*weights[:, None])+ridge*np.square(b).sum())/(2*weights.sum()))


def inspect(raw, domains, reverse, name, options, centers, trials, models, panels):
    accepted = sorted(raw)
    x = np.vstack([raw[t] for t in accepted])
    task = np.repeat(accepted, [len(raw[t]) for t in accepted])
    y = np.eye(10)[[domains[t] for t in task]]
    weights = np.ones(len(x)) if options["rule"] == "row" else 336.9/np.bincount(task)[task]
    ridge = options["ridge"]
    forecasts = {tag: [] for tag in panels}
    for seed in h.SEEDS:
        feature = k.Features(name, seed, options["sigma2"], centers.get(name))
        z = feature.transform(x)
        design = {tag: feature.transform(row[0]) for tag, row in panels.items()}
        pred = {tag: [] for tag in panels}
        for stage, (live, _, _) in enumerate(p.stages(reverse)):
            keep = np.isin(task, live)
            inputs = z[keep], y[keep], weights[keep], ridge
            reference = batch(*inputs)
            b = models[seed][stage][name]
            gap = float(np.abs(b-reference).max())
            obj = loss(*inputs, b)
            delta = abs(obj-loss(*inputs, reference))
            changes = {}
            for tag, u in design.items():
                choice = np.argmax(u @ b, axis=1)
                pred[tag].append(choice)
                changes[tag] = int((np.argmax(u @ reference, axis=1) != choice).sum())
            trials[str(seed)]["stages"][stage]["stats"][name].update(
                fit=obj, difference=gap, loss_error=delta, serial_changes=changes,
                verified=(gap < 1e-7 and delta < 1e-9 and not any(changes.values())))
        for tag in panels:
            forecasts[tag].append(pred[tag])
    return {tag: np.array(values) for tag, values in forecasts.items()}, feature.storage()


def score(pred, labels, groups, tag, reverse, history):
    accuracy = prior.accuracies(pred, labels, groups)
    output = []
    for stage, (live, new, gone) in enumerate(p.stages(reverse)):
        def macro(step, ids):
            return float(accuracy[:, step, list(ids)].mean())
        ids = live if tag == "known" else range(len(groups))
        mean = macro(stage, ids)
        point = dict(macro=mean, delta={arm: mean-history[arm][stage]["macro"]
                            for arm in ("linear", "replay_bp", "fresh_bp")})
        if tag == "known":
            point["initial"] = macro(stage, p.INITIAL)
            if stage in range(1, 5):
                old = [i for i in live if i not in new]
                shift = (accuracy[:, stage, old]-accuracy[:, stage-1, old]).mean(axis=0)
                point.update(before=macro(stage-1, new), after=macro(stage, new),
                    gain=macro(stage, new)-macro(stage-1, new), backward=float(shift.mean()),
                    negative=int((shift < -1e-12).sum()), old_tasks=len(old), worst_prior=float(shift.min()))
            if gone:
                point.update(dropped_before=macro(4, gone), dropped_after=macro(5, gone),
                             surviving_before=macro(4, live))
        if gone:
            point["unchanged_changes"] = int((pred[:, 4] != pred[:, 5]).sum())
        output.append(point)
    return output
