"""Independent full-row reference. All true-label comparisons happen after model selection."""
from functools import lru_cache
from math import factorial, sqrt

import numpy as np
from scipy.linalg import cho_factor, cho_solve
from scipy.special import eval_hermitenorm, ndtr

import hybrid as h
from .. import clinc, g1
from ..hidden_aggregate import reference as old
from ..hidden_clustering import reference
from ..hidden_federated import verify
from ..hidden_fit import projection as p
from ..hidden_two_pass import check
from . import hermite as e


def local_bp(x, y, owners, seed):
    _, b, w = g1.init(x, y, seed)
    blocks = [np.flatnonzero(owners == k) for k in np.unique(owners)]
    states = [[(np.zeros_like(v), np.zeros_like(v)) for v in (b, w)] for _ in blocks]
    for k in range(15):
        total_b, total_w = np.zeros_like(b), np.zeros_like(w)
        for ids, state in zip(blocks, states, strict=True):
            xb, yb = x[ids], y[ids]
            body, head = b.copy(), w.copy()
            for step in range(1, 9):
                z = h.hidden(xb, body)
                grads = h.gradients(xb, z, yb, body, head)
                correction = 1/len(x)-1/len(ids)
                adjusted = (grads[0]+correction*body, grads[1]+correction*head)
                h.adam((body, head), adjusted, state, 8*k+step)
            total_b += body*(len(ids)/len(x))
            total_w += head*(len(ids)/len(x))
        b, w = total_b, total_w
    return b, w


def directions(x, y, member, seed):
    code = reference.public_code(y, member, seed)
    keys = y.argmax(axis=1)*3+member
    classes, first, labels, size = np.unique(keys, return_index=True, return_inverse=True, return_counts=True)
    means = np.stack([x[keys == v].mean(axis=0) for v in classes])
    residual = x-means[labels]
    cov = residual.T @ residual/len(x)
    gram = x.T @ x
    factor = cho_factor(gram+np.eye(x.shape[1]), lower=True)
    q = x.T @ code
    signs = code[first]
    for step in range(49):
        b = cho_solve(factor, q)
        if step in p.ROUNDS:
            for scale in p.SCALES:
                yield [step, scale], b*scale, (y[first], size, means, cov)
        if step == 48:
            break
        spread = cov @ b
        sd = np.sqrt(np.maximum(0., (spread*b).sum(axis=0)))
        gap = 1-signs*(means @ b)
        standardized = gap/np.where(sd > 0., sd, 1.)
        tail = np.where(sd > 0., ndtr(standardized), gap > 0.)*(signs != 0.)
        correction = signs*(gap*tail+sd*np.exp(-.5*standardized**2)/np.sqrt(2*np.pi))
        q = gram @ b+(means.T*size) @ correction-spread*(size @ tail)


@lru_cache(maxsize=8)
def quadrature(degree, nodes):
    t, weights = np.polynomial.hermite_e.hermegauss(nodes)
    weights /= weights.sum()
    basis = np.column_stack([eval_hermitenorm(k, t)/sqrt(factorial(k)) for k in range(degree+1)])
    return t, weights, basis*weights[:, None]


def moments(b, inputs, degree, nodes):
    labels, size, means, cov = inputs
    spread = b.T @ cov @ b
    sd = np.sqrt(np.maximum(0., spread.diagonal()))
    scale = np.where(sd > 0., sd, 1.)
    correlation = spread/np.outer(scale, scale)
    correlation[sd == 0., :] = correlation[:, sd == 0.] = 0.
    np.fill_diagonal(correlation, 1.)
    t, weights, basis = quadrature(degree, nodes)
    values = np.tanh((means @ b)[:, :, None]+sd[:, None]*t)
    coeff = values @ basis
    mean = coeff[:, :, 0]
    rhs = (labels.T*size) @ np.column_stack((mean, np.ones(len(mean))))
    gram = np.empty((b.shape[1]+1, b.shape[1]+1))
    gram[-1, -1] = size.sum()
    gram[-1, :-1] = gram[:-1, -1] = size @ mean
    block = np.zeros_like(spread)
    for j in range(degree, -1, -1):
        c = np.ascontiguousarray(coeff[:, :, j])
        block *= correlation
        block += (c.T*size) @ c
    energy = size @ ((values**2) @ weights)
    tail = np.maximum(0., energy-block.diagonal())
    block[np.diag_indices_from(block)] += tail
    gram[:-1, :-1] = block
    bound = float(np.minimum(1., sd**2/(degree+1)).sum()*size.sum())
    return gram, rhs.T, bound, float(tail.sum())


def score_candidate(gram, rhs, b, n):
    head = np.linalg.solve(gram+np.eye(len(gram)), rhs)
    objective = float((n+np.sum((gram @ head)*head)-2*np.sum(head*rhs)
                       +np.sum(b*b)+np.sum(head*head))/(2*n))
    return (b, head), objective


def inspect_surrogates(x, y, member, seed):
    configs = dict(e.CONFIG, refined=(12, 128))
    losses = {name: [] for name in (*configs, "normal")}
    choices, models, diagnostics = {}, {}, []
    best = {name: np.inf for name in losses}
    for choice, b, inputs in directions(x, y, member, seed):
        z = h.hidden(x, b)
        true_g, true_r = z.T @ z, z.T @ y
        approximations = {name: moments(b, inputs, *settings) for name, settings in configs.items()}
        primary_g, primary_r, bound, tail = approximations["hermite"]
        refined_g, refined_r, *_ = approximations["refined"]
        fine_g, *_ = approximations["fine"]
        approximations["normal"] = (true_g, true_r, 0., 0.)
        pool = {}
        for name, (gram, rhs, _, _) in approximations.items():
            candidate, loss = score_candidate(gram, rhs, b, len(x))
            pool[name] = candidate
            losses[name].append(loss)
            if loss < best[name]:
                best[name], models[name], choices[name] = loss, candidate, choice
        actual = old.loss(pool["hermite"], x, y)
        diagnostics.append(dict(estimate=losses["hermite"][-1], actual=actual,
            fitted_head=losses["normal"][-1], mean_gap=check.relative(primary_r, true_r),
            gram_gap=check.relative(primary_g, true_g), higher_nodes=check.relative(primary_g, refined_g),
            nodes_rhs=check.relative(primary_r, refined_r), degree_gap=check.relative(refined_g, fine_g),
            head_gap=check.relative(pool["hermite"][1], pool["normal"][1]), bound=bound,
            tail=tail, min_eigen=float(np.linalg.eigvalsh(primary_g).min())))
    selected = int(np.argmin(losses["hermite"]))
    report = dict(candidates=diagnostics, choice=choices, chosen=selected,
                  true_head_choice=int(np.argmin(losses["normal"])),
                  best_actual=int(np.argmin([v["actual"] for v in diagnostics])))
    return models, choices, losses, report


def inspect(x, y, owners, all_models, records, previous):
    refs = [{} for _ in range(5)]
    for seed in h.SEEDS:
        masks, code = check.masks(x, y, owners, seed)
        log = []
        branch = records[str(seed)]
        for stage, active in enumerate(masks):
            xs, ys = x[active], y[active]
            models, choices, losses, diagnostics = inspect_surrogates(xs, ys, code[active], seed)
            models.update(linear=(h.readout(xs, ys),), sync_bp=clinc.endpoint(xs, ys, seed, "bp"),
                          local_bp=local_bp(xs, ys, owners[active], seed))
            refs[stage][seed] = models
            for arm in e.ARMS:
                mode = arm if arm in e.BP else arm.split("_")[0]
                params = all_models[seed][arm][stage]
                entry = branch["stats"][arm]["stages"][stage]
                if len(xs) != entry["n"]:
                    raise ValueError("membership changed")
                actual = old.loss(params, xs, ys)
                errors = [abs(actual-old.loss(models[mode], xs, ys))]
                same = True
                if mode in choices:
                    same = choices[mode] == entry["selected"]
                    errors.extend(abs(v-u) for u, v in zip(losses[mode], entry["candidates"], strict=True))
                if mode == "linear":
                    errors.append(abs(actual-entry["loss"]))
                if mode in ("normal", "linear"):
                    old_stats = previous["records"][str(seed)]["stats"][arm]["stages"][stage]
                    if abs(old_stats["loss"]-actual) >= 1e-9 or old_stats["bytes"] != sum(
                            entry["traffic"][key] for key in ("up", "down")):
                        raise ValueError("prior baseline drift")
                delta = max(verify.maximum(mat, tgt) for mat, tgt in zip(params, models[mode], strict=True))
                entry.update(actual=actual, objective=max(errors), max_parameter=delta, same_choice=same,
                             passed=bool(delta < 1e-7 and max(errors) < 1e-9 and same))
            log.append(diagnostics)
        branch["diagnostic"] = log
    return refs


def panel(test, models, refs, stage, previous):
    x, y, groups = test
    serial = {name: np.stack([old.predict(x, refs[s][name]) for s in h.SEEDS])
              for name in refs[h.SEEDS[0]]}
    output = {}
    for arm in e.ARMS:
        name = arm if arm in e.BP else arm.split("_")[0]
        predictions = np.stack([old.predict(x, models[s][arm][stage]) for s in h.SEEDS])
        accurate = np.column_stack([(predictions[:, ids] == y[ids]).mean(axis=1) for ids in groups])
        macro = float(accurate.mean(axis=0).mean())
        by_seed = accurate.mean(axis=1).tolist()
        if arm in ("linear_delta", "normal_delta"):
            prior = previous["scores"][arm]
            if prior["macro"] != macro or prior["by_seed"] != by_seed:
                raise ValueError("old panel changed")
        output[arm] = dict(macro=macro, by_seed=by_seed, serial_changes=int((predictions != serial[name]).sum()),
                           normal_changes=int((predictions != serial["normal"]).sum()),
                           sync_changes=int((predictions != serial["sync_bp"]).sum()))
    for stats in output.values():
        for base in ("normal_delta", "linear_delta", "sync_bp"):
            stats["gap_"+base] = stats["macro"]-output[base]["macro"]
    return dict(rows=len(x), scores=output)
