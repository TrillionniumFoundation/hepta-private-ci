"""Two-stage four-source imitation and withdrawal audit. All data are public simulations."""
from fractions import Fraction
from hashlib import sha256
from itertools import combinations, permutations
import json
from pathlib import Path
import sys

import numpy as np

from teachers import (HERE, NAMES, Sums, block, combine, matching, mean, metric,
                      predict, prefix, prepare, require, train)
import online_replay


def key(subset):
    return "+".join(n for n in NAMES if n in subset) or "empty"


def digest(heads):
    return sha256(np.asarray(heads, dtype="<i8").tobytes()).hexdigest()


def same(a, b):
    return all(x.samples == y.samples and np.array_equal(x.g, y.g)
               and np.array_equal(x.h, y.h) for x, y in zip(a, b, strict=True))


def subtract(stats, part):
    require(part.samples <= stats.samples, "missing source")
    return Sums(stats.samples - part.samples, stats.g - part.g, stats.h - part.h)


def audit(banks, names, actions, all_rows):
    total = combine(banks, names, actions)
    golden = block(all_rows, actions)
    require(same(total, golden), "central rebuild")
    for order in permutations(names):
        require(same(combine(banks, order, actions), golden), "order")
    for n in names:
        try:
            combine(banks, [*names, n], actions)
        except ValueError as exc:
            require("duplicate" in str(exc), "wrong rejection")
        else:
            raise AssertionError("duplicate accepted")
        rest = tuple(subtract(a, b) for a, b in zip(total, banks[n], strict=True))
        clean = block([s for s in all_rows if s.teacher != n], actions)
        require(same(rest, clean), "withdrawal")
        require(same(tuple(a.plus(b) for a, b in zip(rest, banks[n], strict=True)), golden),
                "rejoin")
    return dict(central_rebuild=True, permutations=6, duplicate_rejections=3,
                withdrawals=3, algebraic_rejoins=3)


def fit(study, target, workers=None):
    names = tuple(n for n in NAMES if n != target)
    rows = {n: study.collect(n, 0, True) for n in names}
    banks = {n: block(v, study.actions) for n, v in rows.items()}
    if workers is not None:
        for n in names:
            before = banks[n]
            after = tuple(Sums(s.samples, m[:, :65], m[:, 65:])
                          for s, m in zip(before, workers[n][1], strict=True))
            require(same(before, after), "worker statistics differ")
            banks[n] = after
    checks = audit(banks, names, study.actions, sum(rows.values(), []))
    models, roles, subset_names = {}, {}, {}
    cal = study.collect(target, 1)
    for size in range(4):
        for subset in combinations(names, size):
            stats = combine(banks, subset, study.actions)
            k = key(subset)
            models[k] = train(stats)
            subset_names[k] = subset
            if subset:
                roles[k] = train(stats, separate=True)
    models["roles"] = roles[key(names)]
    cal_scores = {}
    for k, heads in roles.items():
        pred, _, _ = predict(cal, heads)
        cal_scores[k] = [mean(metric(study, cal, pred, role=r)) for r in range(2)]
    chosen = [max(roles, key=lambda k: (cal_scores[k][r], -len(subset_names[k])))
              for r in range(2)]
    models["selector"] = tuple(roles[k][r] for r, k in enumerate(chosen))
    pooled_choice = max(names, key=lambda k: mean(metric(study, cal, predict(cal, models[k])[0])))
    matched = matching(rows)
    require(matched["mix"], "no common budget")
    for n, sample in matched.items():
        models["matched_" + n] = train(block(sample, study.actions))
    locked = dict(sources=list(names), fit_positions={k: len(v) for k, v in rows.items()},
                  matched_positions_per_model=len(matched["mix"]),
                  calibration_positions=len(cal), selected_by_role=chosen,
                  selected_single=pooled_choice, selected_single_rule="maximum calibration accuracy",
                  model_sha256={k: digest(v) for k, v in models.items()}, **checks)
    return locked, models


def attribution(values, names):
    contributions, negative = {n: Fraction(0) for n in names}, set()
    for order in permutations(names):
        for i, n in enumerate(order):
            k = key(order[:i])
            change = values[key(order[:i+1])] - values[k]
            contributions[n] += change/6
            if change < 0:
                negative.add((k, n))
    require(sum(contributions.values()) == values[key(names)]-values["empty"], "conservation")
    return dict(marginal_negative_edges=len(negative),
                shapley={k: str(v) for k, v in contributions.items()})


def score(study, target, lock, models):
    rows = study.collect(target, 2)
    names = lock["sources"]
    result = dict(positions=len(rows), tool_positions=sum(s.y != 0 for s in rows),
                  failed_positions=sum(not s.success for s in rows))
    pred = {k: predict(rows, v)[0] for k, v in models.items()}
    for tools in (False, True):
        groups = {k: metric(study, rows, p, tools=tools) for k, p in pred.items()}
        values = {k: mean(v) for k, v in groups.items()}
        pool = groups[key(names)]
        comparisons = {}
        for k, units in groups.items():
            require(units.keys() == pool.keys(), "denominators")
            diffs = [v-pool[g] for g, v in units.items()]
            comparisons[k] = [sum(d > 0 for d in diffs),
                              sum(d == 0 for d in diffs), sum(d < 0 for d in diffs)]
        result["tool" if tools else "all"] = dict(
            groups=len(pool), rates={k: str(v) for k, v in values.items()},
            group_wins_ties_losses_vs_pool=comparisons, **attribution(values, names))
    return result


def manifest():
    files = ("prefix.py", "overlap.py", "moments.py", "stream_owner.py",
             "host/__init__.py", "host/controller.py", "inputs.json")
    local = ("teachers.py", "online_replay.py", "teacher_trial.py",
             "REQUEST_PLAN.md", "sources.json")
    return {f: sha256(path.read_bytes()).hexdigest()
            for f, path in [(n, HERE.parent/n) for n in files] + [(n, HERE/n) for n in local]}


def execute(folder, lock_file, result_file=None):
    replay = result_file is not None
    frozen = json.loads(lock_file.read_bytes()) if replay else {}
    lock = dict(schema="hepta.four-teacher.public.v1", files=manifest(), domains={})
    results, pending = {}, []
    if replay:
        require(frozen["files"] == lock["files"], "source changed")
    for domain in prefix.DOMAINS:
        study = prepare(folder, domain)
        workers = None if replay else online_replay.run(folder, study)
        online = (frozen["domains"][domain]["online"] if replay else
                  {k: v[0] for k, v in workers.items()})
        item = dict(inventory=study.counts, online=online, folds={})
        lock["domains"][domain] = item
        for name in NAMES:
            fixed, models = fit(study, name, workers)
            item["folds"][name] = fixed
            if replay:
                pending.append((study, name, fixed, models))
    if replay:
        require(lock == frozen, "models not frozen")
        for study, name, fixed, models in pending:
            results.setdefault(study.domain, {})[name] = score(study, name, fixed, models)
        payload = dict(lock_sha256=sha256(lock_file.read_bytes()).hexdigest(), scores=results)
        target = result_file
    else:
        target, payload = lock_file, lock
    with target.open("x") as out:
        json.dump(payload, out, sort_keys=True, indent=2)
        out.write("\n")


if __name__ == "__main__":
    execute(*map(Path, sys.argv[1:]))
