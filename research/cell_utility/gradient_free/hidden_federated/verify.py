"""Independent serial shadows and filtered decision checks. Excluded from training clocks."""
import numpy as np
from scipy.linalg import cho_factor, cho_solve
from sklearn.preprocessing import normalize

import hybrid as h
from .. import clinc as c, g1
from ..hidden_fit import projection as p
from ..hidden_transfer import corpus


def maximum(x, y):
    if x.shape != y.shape:
        raise ValueError("wrong shape")
    result = float(np.max(np.abs(x-y)))
    if not np.isfinite(result):
        raise ArithmeticError("nonfinite comparison")
    return result


def projection(x, y, seed, trace, selected):
    if len(trace["hidden"]) != 49 or len(trace["candidates"]) != 12:
        raise ValueError("incomplete projected trace")
    sign, _ = p.codes(x, y, seed)
    lo, hi = p.bounds(sign)
    target = sign
    factor = cho_factor(x.T @ x+np.eye(x.shape[1]), lower=True)
    hidden, heads, loss, surrogate, expected = [], [], [], [], []
    for step, actual in enumerate(trace["hidden"]):
        b = cho_solve(factor, x.T @ target)
        hidden.append(maximum(actual, b))
        pre = x @ b
        target = np.clip(pre, lo, hi)
        energy = float((np.sum((pre-target)**2)+np.sum(b*b))/(2*len(x)))
        surrogate.append(abs(energy-trace["surrogate"][step]))
        if step in p.ROUNDS:
            for scale in p.SCALES:
                adjusted = scale*b
                z = h.hidden(x, adjusted)
                head = h.readout(z, y)
                fit = h.loss(z, y, adjusted, head)
                t, alpha, observed, weights = trace["candidates"][len(expected)]
                if t != step or scale != alpha:
                    raise ValueError("wrong grid")
                expected.append(fit)
                heads.append(maximum(weights, head))
                loss.append(abs(fit-observed))
    same_selection = trace["selected"] == selected == int(np.argmin(expected))
    return dict(hidden_max_by_step=hidden, readout_max_by_candidate=heads,
                max_hidden=max(hidden), max_readout=max(heads), max_objective=max(loss),
                max_surrogate=max(surrogate), same_selection=bool(same_selection),
                passed=bool(max(hidden+heads) < 1e-7 and max(loss+surrogate) < 1e-9 and same_selection))


def gradients(x, y, seed, trace):
    if len(trace) != 120:
        raise ValueError("incomplete BP trace")
    _, b, w = g1.init(x, y, seed)
    z = h.hidden(x, b)
    opt = [(np.zeros_like(v), np.zeros_like(v)) for v in (b, w)]
    hidden, heads, objective = [], [], []
    for step, (actual_b, actual_w) in enumerate(trace, start=1):
        grad = h.gradients(x, z, y, b, w)
        h.adam((b, w), grad, opt, step)
        z = h.hidden(x, b)
        hidden.append(maximum(actual_b, b))
        heads.append(maximum(actual_w, w))
        updated = h.hidden(x, actual_b)
        objective.append(abs(h.loss(z, y, b, w)-h.loss(updated, y, actual_b, actual_w)))
    return dict(hidden_max_by_step=hidden, readout_max_by_step=heads,
                max_hidden=max(hidden), max_readout=max(heads), max_objective=max(objective),
                passed=max(hidden+heads) < 1e-7 and max(objective) < 1e-9)


def panel(test, labels, held, templates, state, models, historical, novel):
    rows = corpus.select(test, labels, held, novel)
    texts = [text for text, _ in rows]
    intents = np.asarray([label for _, label in rows])
    truth = np.asarray([labels[i] for i in intents])
    keep, removed = templates.indices(texts)
    if removed != historical["removed"]:
        raise ValueError("different template exclusions")
    groups = [keep[intents[keep] == key] for key in historical["intents"]]
    if list(map(len, groups)) != historical["filtered"]["counts"]:
        raise ValueError("different evaluation split")
    vectors, _, svd, mean, sd = state
    x = h.augment((svd.transform(normalize(vectors.transform(texts)))-mean)/sd)
    scores = {}
    for method in models[h.SEEDS[0]]:
        logits = []
        for seed in h.SEEDS:
            b, w = models[seed][method]
            logits.append(h.hidden(x, b) @ w)
        scores[method] = np.stack(logits)
    predictions = {key: value.argmax(axis=2) for key, value in scores.items()}
    comparisons = {}
    for name, base in (("full", "projection"), ("sync_bp", "bp"), ("short", "projection"),
                       ("sparse", "short"), ("local_bp", "bp")):
        delta = predictions[name][:, keep] != predictions[base][:, keep]
        comparisons[name] = dict(reference=base, different_by_seed=delta.sum(axis=1).tolist(),
                                 total=int(delta.sum()),
                                 max_score=maximum(scores[name][:, keep], scores[base][:, keep]))
    acc = {method: np.column_stack([(values[:, g] == truth[g]).mean(axis=1) for g in groups])
           for method, values in predictions.items()}
    domains = np.array([labels[key] for key in historical["intents"]])
    results = c.aggregate(groups, acc, domains)
    for method in ("bp", "projection"):
        if results[method] != historical["filtered"]["scores"][method]:
            raise ArithmeticError("original serial metrics changed")
    return dict(rows=len(keep), comparisons=comparisons, scores={k: dict(macro=v["macro"],
                by_seed=v["per_seed"], delta_bp=v["delta_bp"]) for k, v in results.items()})
