"""Isolated full-array audit. Record only support counts, metric discrepancies, and costs."""
import numpy as np
from scipy.linalg import cho_factor, cho_solve

import hybrid as h
from ..hidden_clustering import protocol as a, reference as old, run_workers as run
from ..hidden_federated import verify
from ..hidden_fit import projection as p


def assignments(x, y, owner, seed):
    labels = y.argmax(axis=1)
    raw = old.assign_public(x, y, seed, owner, False)[0]
    key = labels*4+owner
    bins = np.bincount(key*3+raw, minlength=120).reshape(40, 3)
    included = bins.sum(axis=1)[key] >= 8
    final = np.where(bins[key, raw] < 8, bins.argmax(axis=1)[key], raw)
    return raw, included, final


def sizes(ids):
    _, counts = np.unique(ids, return_counts=True)
    return dict(total=int(counts.sum()), groups=len(counts),
                minimum=int(counts.min()), singleton=int((counts == 1).sum()),
                below_eight=int((counts < 8).sum()))


def supports(y, owner, code, kept):
    label = y.argmax(axis=1)
    key = label*3+code
    # A cohort removal leaves a difference equal to owner zero's first-moment contribution.
    return dict(local=sizes((key*4+owner)[kept]), joined=sizes(key[kept]),
                reduced=sizes(key[kept & (owner != 0)]), difference=sizes(key[kept & (owner == 0)]))


def cohort(y, owner, assignments, included):
    labels = y.argmax(axis=1)
    key = labels.copy()
    for code in assignments:
        key = key*3+code
    return dict(global_partition=sizes(key[included]),
                excluded_owner=sizes(key[included & (owner == 0)]),
                within_owner=sizes((key*4+owner)[included]))


def loss(model, x, y):
    if len(model) == 1:
        return float((np.sum((x @ model[0]-y)**2)+np.sum(model[0]**2))/(2*len(x)))
    return old.objective(x, y, model)


def solve(x, y, code, seed, short=False):
    if not short:
        return old.fit(x, y, seed, code)
    sign = old.public_code(y, code, seed)
    lo, hi = p.bounds(sign)
    gram = cho_factor(x.T @ x+np.eye(x.shape[1]), lower=True)
    current = sign
    best = np.inf
    for step in range(9):
        b = cho_solve(gram, x.T @ current)
        current = np.clip(x @ b, lo, hi)
        if step in (0, 8):
            for alpha in p.SCALES:
                scaled = b*alpha
                z = h.hidden(x, scaled)
                head = h.readout(z, y)
                objective = h.loss(z, y, scaled, head)
                if objective < best:
                    answer, choice, best = (scaled, head), [step, alpha], objective
    return answer, choice


def compare(models, stats, x, y, owner, seed):
    raw, kept, guarded = assignments(x, y, owner, seed)
    baseline = np.ones(len(x), dtype=bool)
    plain, choice = solve(x, y, raw, seed)
    references = dict(unrestricted=plain, static=plain)
    choices = dict(unrestricted=choice)
    for mode in ("guarded", "short"):
        references[mode], choices[mode] = solve(x[kept], y[kept], guarded[kept], seed, mode == "short")
    references["linear"] = (h.readout(x[kept], y[kept]),)
    for name, model in models.items():
        mask = baseline if name in ("static", "unrestricted", "local_bp") else kept
        if stats[name].get("n", int(mask.sum())) != mask.sum():
            raise ArithmeticError("wrong accepted population")
        fit = loss(model, x[mask], y[mask])
        stats[name].update(fit=fit, full_loss=loss(model, x, y))
        if name == "local_bp":
            continue
        ref = references[name]
        error = max(verify.maximum(u, v) for u, v in zip(model, ref, strict=True))
        ref_loss = loss(ref, x[mask], y[mask])
        gap = max(abs(fit-ref_loss), abs(stats[name].get("objective", fit)-ref_loss))
        ok = name not in choices or choices[name] == stats[name]["choice"]
        stats[name].update(verification=dict(parameter=error, objective=gap, choice=ok,
                                             passed=ok and error < 1e-7 and gap < 1e-9))
    return references, dict(included=int(kept.sum()), excluded=int((~kept).sum()),
                            moved=int((kept & (guarded != raw)).sum()))


def risk(x, y, owner):
    receipt, codes, single = {}, [], {}
    for seed in h.SEEDS:
        raw, keep, final = assignments(x, y, owner, seed)
        ids = np.flatnonzero(keep & (owner == 0))
        retain = np.ones(len(x), bool)
        retain[ids[0]] = False
        xx, yy = x[retain], y[retain]
        _, eligible, merged = assignments(xx, yy, owner[retain], seed)
        old_set = keep[retain]
        chosen = merged[eligible]
        single[seed] = solve(xx[eligible], yy[eligible], chosen, seed)[0]
        receipt[str(seed)] = dict(unrestricted=supports(y, owner, raw, np.ones(len(x), bool)),
                                  guarded=supports(y, owner, final, keep),
                                  one=dict(removed=int(keep.sum()-eligible.sum()),
                                           other_selection_changes=int((old_set != eligible).sum()),
                                           other_assignment_changes=int(np.sum(old_set & eligible &
                                                                               (final[retain] != merged))),
                                           extra_excluded=int(eligible.sum()-(keep & (owner != 0)).sum())))
        codes.append(final)
    return dict(by_seed=receipt, crossed=cohort(y, owner, codes, keep)), single


def predict(x, model):
    if len(model) == 1:
        return (x @ model[0]).argmax(axis=1)
    return (h.hidden(x, model[0]) @ model[1]).argmax(axis=1)


def score(test, models, references, single, historical):
    x, y, groups = test
    answers = {name: np.stack([predict(x, models[s][name]) for s in h.SEEDS])
               for name in models[h.SEEDS[0]]}
    answers["remove_one"] = np.stack([predict(x, single[s]) for s in h.SEEDS])
    out = {}
    for name, values in answers.items():
        accuracy = np.column_stack([(values[:, ids] == y[ids]).mean(axis=1) for ids in groups])
        macro = float(accuracy.mean(axis=0).mean())
        record = dict(macro=macro, by_seed=accuracy.mean(axis=1).tolist(),
                      delta_sync=macro-historical["sync_bp"]["macro"])
        for base in ("static", "local_bp", "remove_one"):
            record["changes_"+base] = int((values != answers[base]).sum())
        if name in references[h.SEEDS[0]]:
            reference = np.stack([predict(x, references[s][name]) for s in h.SEEDS])
            record["serial_changes"] = int((values != reference).sum())
        out[name] = record
    for base in ("static", "local_bp"):
        if historical[base]["macro"] != out[base]["macro"]:
            raise ArithmeticError("historical macro drift")
    return dict(rows=len(y), scores=out)
