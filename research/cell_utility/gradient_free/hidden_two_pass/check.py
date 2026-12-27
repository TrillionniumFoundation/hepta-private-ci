"""Privileged offline audit using full rows. None of these functions runs in the solver."""
import numpy as np
from scipy.linalg import cho_factor, cho_solve
from scipy.special import ndtr

import hybrid as h
from .. import g1
from ..hidden_aggregate import reference as old
from ..hidden_batch import batch
from ..hidden_clustering import reference
from ..hidden_federated import verify
from ..hidden_fit import projection as p
from . import moments


def masks(x, y, owners, seed):
    raw, eligible, code = old.assignments(x, y, owners, seed)
    ids = np.flatnonzero(owners == 0)
    sequence = batch.sequence(raw[ids], y[ids].argmax(axis=1))
    live = eligible.copy()
    checkpoints = batch.checkpoints(sequence)
    output = [live.copy()]
    for idx, drop in enumerate(sequence, 1):
        live[ids[drop]] = False
        if idx in checkpoints:
            output.append(live.copy())
    return output, code


def relative(v, u):
    return float(np.linalg.norm(v-u)/max(np.linalg.norm(u), 1e-15))


def profiled(x, y, b):
    z = h.hidden(x, b)
    model = b, h.readout(z, y)
    return model, h.loss(z, y, *model)


def serial(x, y, code, seed):
    signs = reference.public_code(y, code, seed)
    lo, hi = p.bounds(signs)
    key = y.argmax(axis=1)*3+code
    centers = np.zeros((30, x.shape[1]))
    for k in np.unique(key):
        centers[k] = x[key == k].mean(axis=0)
    residual = x-centers[key]
    covariance = residual.T @ residual/len(x)
    gram = x.T @ x
    factor = cho_factor(gram+np.eye(x.shape[1]), lower=True)
    q = exact_q = x.T @ signs
    _, a, b = g1.init(x, y, seed)
    models = dict(random=(a, h.readout(h.hidden(x, a), y)), linear=(h.readout(x, y),))
    candidates = {"zero": [], "normal": [], "full": []}
    losses = {key: [] for key in candidates}
    calibration = dict(cross=[], drift=[])
    # Residual correction form independent of the solver's truncated-moment assembly.
    _, first, size = np.unique(key, return_index=True, return_counts=True)
    labels = signs[first]
    mu = centers[key[first]]
    for step in range(49):
        direct = cho_solve(factor, exact_q)
        current = cho_solve(factor, q)
        calibration["drift"].append(relative(current, direct))
        if step in p.ROUNDS:
            for alpha in p.SCALES:
                for name, point in (("full", direct), ("normal", current)):
                    model, value = profiled(x, y, point*alpha)
                    losses[name].append(value)
                    candidates[name].append((model, [step, alpha]))
                    if step == 0 and name == "normal":
                        losses["zero"].append(value)
                        candidates["zero"].append((model, [step, alpha]))
        if step == 48:
            break
        exact_q = x.T @ np.clip(x @ direct, lo, hi)
        actual = x.T @ np.clip(x @ current, lo, hi)
        covariance_b = covariance @ current
        sd = np.sqrt(np.maximum((current*covariance_b).sum(axis=0), 0.))
        gap = 1.-labels*(mu @ current)
        z = gap/np.where(sd > 0., sd, 1.)
        probability = np.where(sd > 0., ndtr(z), gap > 0.)*(labels != 0)
        correction = labels*(gap*probability+sd*np.exp(-.5*z*z)/np.sqrt(2*np.pi))
        q = gram @ current+(mu.T*size) @ correction-covariance_b*(size @ probability)
        calibration["cross"].append(relative(q, actual))
    choices = {}
    for name in candidates:
        models[name], choices[name] = candidates[name][int(np.argmin(losses[name]))]
    calibration["candidate_losses"] = losses
    calibration["full_choice"] = choices["full"]
    return models, choices, calibration


def inspect(x, y, owners, all_models, records, prior):
    comparisons = [{} for _ in range(5)]
    for seed in h.SEEDS:
        scopes, code = masks(x, y, owners, seed)
        stats = records[str(seed)]["stats"]
        audit = []
        for stage, included in enumerate(scopes):
            a, b = x[included], y[included]
            ref, choices, calibration = serial(a, b, code[included], seed)
            full = prior["stages"][stage]["records"][str(seed)]
            baseline = old.loss(ref["full"], a, b)
            if choices["full"] != full["choice"] or abs(baseline-full["objective"]) > 1e-9:
                raise ArithmeticError("old full projection changed")
            if stage == 0:
                frozen = {k: ref[k][0] for k in moments.BOTH}
            for k in moments.BOTH:
                stale, loss = profiled(a, b, frozen[k])
                ref[k+"_stale"] = stale
                calibration[k+"_stale"] = dict(loss=loss, hidden=verify.maximum(frozen[k], ref[k][0]))
            calibration["full_loss"] = baseline
            audit.append(calibration)
            comparisons[stage][seed] = ref
            for arm in moments.ARMS:
                method, _ = moments.unpack(arm)
                entry = stats[arm]["stages"][stage]
                params = all_models[seed][arm][stage]
                if len(a) != entry["rows"]:
                    raise ValueError("wrong cohort")
                gap = max(verify.maximum(g, z) for g, z in zip(params, ref[method], strict=True))
                loss = old.loss(params, a, b)
                errors = [abs(entry["loss"]-loss), abs(loss-old.loss(ref[method], a, b))]
                same = True
                if method in moments.BOTH:
                    same = choices[method] == entry["selected"]
                    errors.append(max(abs(v-u) for v, u in zip(entry["candidates"],
                                  calibration["candidate_losses"][method], strict=True)))
                entry.update(gap=gap, objective=max(errors), same_choice=same,
                             passed=gap < 1e-7 and max(errors) < 1e-9 and same)
        records[str(seed)]["audit"] = audit
    return comparisons


def evaluate(test, all_models, refs, stage, historical):
    x, y, groups = test
    serial = {key: np.stack([old.predict(x, refs[s][key]) for s in h.SEEDS]) for key in refs[h.SEEDS[0]]}
    pred = {arm: np.stack([old.predict(x, all_models[s][arm][stage]) for s in h.SEEDS])
            for arm in moments.ARMS}
    readings = {}
    for name in (*moments.ARMS, "full", "zero_stale", "normal_stale"):
        actual = pred[name] if name in pred else serial[name]
        scores = np.column_stack([(actual[:, ids] == y[ids]).mean(axis=1) for ids in groups])
        macro = float(scores.mean(axis=0).mean())
        entry = dict(macro=macro, delta_full=macro-historical["macro"],
                     by_seed=scores.mean(axis=1).tolist(), full_changes=int((actual != serial["full"]).sum()))
        if name in pred:
            method = moments.unpack(name)[0]
            entry["serial_changes"] = int((actual != serial[method]).sum())
        if name.endswith("_stale"):
            entry["fresh_changes"] = int((actual != serial[name.split("_")[0]]).sum())
        if name == "full" and (entry["by_seed"] != historical["by_seed"] or macro != historical["macro"]):
            raise ArithmeticError("full baseline mismatch")
        readings[name] = entry
    return dict(rows=len(y), scores=readings)


def counterexample():
    rows = []
    for v in (np.array([-1., 1.]*4), np.array([-2., 2.]+[0.]*6)):
        x = h.augment(v[:, None])
        q = x.T @ np.ones((len(x), 1))
        b = np.array([[1.], [0.]])
        rhs = x.T @ np.maximum(x @ b, 1.)
        controls = moments.estimates(x.T @ x, q)
        estimate = moments.truncated(q, *controls, np.ones((1, 1)), b)
        rows.append(dict(gram=(x.T @ x).tolist(), sums=q.ravel().tolist(),
                         true=rhs.ravel().tolist(), approximate=estimate.ravel().tolist()))
    return rows
