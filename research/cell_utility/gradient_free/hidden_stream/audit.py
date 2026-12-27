"""Unsharded, independent replay. All scoring follows completion of both task orders."""
from copy import deepcopy
import json

import numpy as np

import hybrid as h
from .. import clinc, g1
from ..hidden_aggregate import reference
from ..hidden_clustering import protocol as cluster, study as panel_source
from ..hidden_federated import study as history
from ..hidden_fit import projection
from ..hidden_quantized import audit
from . import protocol as p


def integer_stats(x, y):
    upper = (x.T @ x)[np.triu_indices(x.shape[1])]
    rhs = x.T @ y
    def round_block(v):
        e = -24
        while np.max(np.abs(v)) > 32767*2.**e:
            e += 1
        if e > 15:
            raise OverflowError("fixed-point budget")
        return np.rint(v/(2.**e)).astype(np.int64)*2**(e+24)
    gram = np.empty((x.shape[1], x.shape[1]), np.int64)
    i, j = np.triu_indices(x.shape[1])
    gram[i, j] = gram[j, i] = round_block(upper)
    return gram, round_block(rhs)


def group(x, label, seed):
    classification = np.argmax(projection.unit(x[:, :-1]) @ cluster.dirs(seed)[label].T, axis=1)
    sizes = np.bincount(classification, minlength=3)
    return np.where(sizes[classification] >= 8, classification, np.argmax(sizes))


def sample(tasks, added, step, seed, x):
    if len(tasks) == len(added):
        return [(j, slice(None)) for j in tasks]
    n = sum(len(x[j]) for j in added)
    rng = np.random.default_rng([seed, step, 18881])
    result = []
    history_ids = [j for j in tasks if j not in added]
    for ids, budget in ((added, n-n//2), (history_ids, n//2)):
        lengths = [len(x[j]) for j in ids]
        alloc = rng.multinomial(budget, np.array(lengths)/sum(lengths))
        for j, count in zip(ids, alloc, strict=True):
            if count:
                rows = np.random.default_rng([seed, step, j, 18882]).integers(len(x[j]), size=count)
                result.append((j, rows))
    return result


def replay(x, y, seed, arrivals, kind):
    _, b, head = g1.init(x[0], y[0], seed)
    opt = [(np.zeros_like(v), np.zeros_like(v)) for v in (b, head)]
    live, step, states = [], 0, []
    for added in arrivals:
        live.extend(added)
        keys = live if kind == "replay_bp" else added
        if kind != "mix_bp":
            xb = np.vstack([x[j] for j in keys])
            yb = np.vstack([y[j] for j in keys])
        for _ in range(24):
            step += 1
            if kind == "mix_bp":
                parts = sample(live, added, step, seed, x)
                xb = np.vstack([x[j][rows] for j, rows in parts])
                yb = np.vstack([y[j][rows] for j, rows in parts])
            grads = h.gradients(xb, h.hidden(xb, b), yb, b, head)
            h.adam((b, head), grads, opt, step)
        states.append((b.copy(), head.copy()))
    return states


def inspect(data, x, reverse, seed, trained, records):
    labels = data.domains
    y = {i: np.eye(10)[np.full(len(v), labels[i])] for i, v in x.items()}
    codes = {i: group(v, labels[i], seed) for i, v in x.items()}
    fixed = {i: integer_stats(v, y[i]) for i, v in x.items()}
    order = p.batches(reverse)
    bp = {}
    for name in p.BP[:-1]:
        actual = replay(x, y, seed, order, name)
        removed = replay(x, y, seed, order[:1]+order[2:], name)[-1]
        bp[name] = [*actual, removed]
    refs = []
    for stage, (live, added, gone) in enumerate(p.stages(reverse)):
        xs = np.vstack([x[t] for t in live])
        ys = np.vstack([y[t] for t in live])
        assigned = np.concatenate([codes[t] for t in live])
        frozen_b, winner, _ = audit.targets(xs, ys, assigned, seed)
        if stage == 0:
            base, initial_choice = frozen_b, winner
        integer_g, integer_rhs = [np.ldexp(sum(fixed[i][k] for i in live).astype(float), -24)
                                  for k in (0, 1)]
        models = dict(linear=(h.readout(xs, ys),), fixed=(np.linalg.solve(
            integer_g+np.eye(len(integer_g)), integer_rhs),),
            refresh=(frozen_b, h.readout(h.hidden(xs, frozen_b), ys)),
            frozen=(base, h.readout(h.hidden(xs, base), ys)), fresh_bp=clinc.endpoint(xs, ys, seed, "bp"))
        models.update({k: states[stage] for k, states in bp.items()})
        refs.append(models)
        for name, model in trained[stage].items():
            entry = records[stage]["stats"][name]
            alt = models[name]
            gap = float(max(np.max(np.abs(a-b)) for a, b in zip(model, alt, strict=True)))
            loss = reference.loss(model, xs, ys)
            error = abs(loss-reference.loss(alt, xs, ys))
            expected = dict(frozen=initial_choice, refresh=winner).get(name)
            entry.update(fit=loss, difference=gap, loss_error=error,
                         verified=(gap < 1e-7 and error < 1e-9 and entry["choice"] == expected))
    return refs


def tests(data, repo):
    scores = json.loads((history.HISTORY/"results.json").read_bytes())
    groups = panel_source.panels(scores, repo, data.labels, data.held, data.text, data.state)
    known, old = groups["known"], scores["results"]["known"]["intents"]
    by_name = dict(zip(old, known[2], strict=True))
    groups["known"] = known[0], known[1], [by_name[name] for name in data.order]
    return groups


def accuracies(pred, y, groups):
    return np.stack([(pred[..., g] == y[g]).mean(axis=-1) for g in groups], axis=-1)


def evaluate(tests, all_models, refs, reverse):
    result, final = {}, {}
    for tag, (x, y, groups) in tests.items():
        phase = {}
        for name in p.ARMS:
            forecast = np.stack([[reference.predict(x, v[name]) for v in all_models[s]] for s in h.SEEDS])
            expected = np.stack([[reference.predict(x, row[name]) for row in refs[s]] for s in h.SEEDS])
            if tag == "known":
                final[name] = forecast[:, 4]
            intent = accuracies(forecast, y, groups)
            rows = []
            for stage, (live, added, gone) in enumerate(p.stages(reverse)):
                def macro(t, tasks):
                    return float(intent[:, t, list(tasks)].mean())
                ids = live if tag == "known" else range(len(groups))
                entry = dict(macro=macro(stage, ids), serial_changes=int(
                    (forecast[:, stage] != expected[:, stage]).sum()))
                if tag == "known":
                    entry["initial"] = macro(stage, p.INITIAL)
                    if 1 <= stage <= 4:
                        old = [t for t in live if t not in added]
                        delta = intent[:, stage, old].mean(axis=0)-intent[:, stage-1, old].mean(axis=0)
                        entry.update(before=macro(stage-1, added), after=macro(stage, added),
                                     gain=macro(stage, added)-macro(stage-1, added),
                                     backward=float(delta.mean()), negative=int((delta < -1e-12).sum()),
                                     old_tasks=len(old), worst_prior=float(delta.min()))
                    if gone:
                        entry.update(dropped_before=macro(4, gone), dropped_after=macro(5, gone),
                                     surviving_before=macro(4, live),
                                     unchanged_changes=int((forecast[:, 4] != forecast[:, 5]).sum()))
                elif gone:
                    entry["unchanged_changes"] = int((forecast[:, 4] != forecast[:, 5]).sum())
                rows.append(entry)
            phase[name] = rows
        for values in phase.values():
            for j, v in enumerate(values):
                v["delta_bp"] = v["macro"]-phase["fresh_bp"][j]["macro"]
        result[tag] = phase
    return result, final
