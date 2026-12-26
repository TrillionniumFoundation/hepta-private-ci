"""Calibration and terminal evaluation of additive observation stats and sparse tables."""
from concurrent.futures import ProcessPoolExecutor
from hashlib import sha256
from itertools import product
import json
import multiprocessing
from pathlib import Path
import sys

import numpy as np

from flex_data import (CABINS, PARTIES, Environment, Judge, INF, NAMES, STOP,
                       observe, query, requests, routes, snapshot, split, training)
from stop_trial import EXTRA, batch
from table_dp import PENALTIES, SPLITS, aggregate, execute, fold, solve, validate
from teachers import HERE, require


def worker(folder, selected):
    _, values, calls = snapshot(folder, training(selected))
    return [aggregate(values, cut) for cut in SPLITS], calls


def summary(result):
    net, ok, n, _ = result
    return dict(net=int(net.sum()), correct=int(ok.sum()), calls=int(n.sum()))


def digest(model):
    return sha256(model.action.tobytes()).hexdigest()


def choose(stats, sample, strict=False):
    records = []
    for i, cut in enumerate(SPLITS):
        for penalty in (PENALTIES[-1:] if strict else PENALTIES):
            m = solve(stats[i], cut, penalty)
            r = summary(execute(m, sample))
            records.append(((r["net"], r["correct"], -i, -penalty), m, r))
    _, model, result = max(records, key=lambda x: x[0])
    return model, dict(train_net=model.net, train_correct=model.hits, cut=model.cut,
                       penalty=model.penalty, calibrated=result, sha256=digest(model),
                       validation=validate(model))


def prepare(folder):
    tracks, exposed = routes(folder)
    first, held = split(Environment(folder).airports, exposed)
    require(len(first) == 44 and len(held) == 88, "groups")
    with ProcessPoolExecutor(max_workers=4, mp_context=multiprocessing.get_context("spawn")) as pool:
        jobs = {n: pool.submit(worker, folder, v) for n, v in tracks.items()}
        raw = {n: f.result() for n, f in jobs.items()}
    _, calibration, calls = snapshot(folder, requests(first))
    statistics = {n: v[0] for n, v in raw.items()}
    statistics["pool"] = [sum(statistics[n][i] for n in NAMES) for i in range(len(SPLITS))]
    for n in NAMES:
        reduced = [u-v for u, v in zip(statistics["pool"], statistics[n], strict=True)]
        require(all(np.array_equal(v, sum(statistics[name][i] for name in NAMES if name != n))
                    for i, v in enumerate(reduced)), "withdrawal")
        statistics["omit_"+n] = reduced
    bank, choices = {}, {}
    for n, data in statistics.items():
        bank[n], choices[n] = choose(data, calibration)
    bank["strict"], choices["strict"] = choose(statistics["dedup"], calibration, True)
    direct = solve(aggregate(calibration, None), None, 10)
    bank["calibration"] = direct
    choices["calibration"] = dict(calibrated=summary(execute(direct, calibration)), sha256=digest(direct),
                                  train_net=direct.net, train_correct=direct.hits, cut=None, penalty=10,
                                  validation=validate(direct))
    require(choices["calibration"]["calibrated"]["net"] == direct.net, "calibration optimum")
    best = max(NAMES, key=lambda k: (choices[k]["calibrated"]["net"],
                                     choices[k]["calibrated"]["correct"]))
    files = ("table_dp.py", "table_trial.py", "TREE_PLAN.md", "stop_trial.py", "stop_lock.json",
             "flex_data.py", "flight_env.py", "flight_study.py", "sources.json")
    lock = dict(selected=best, choices=choices, calls=calls, training={k: r[1] for k, r in raw.items()},
                files={k: sha256((HERE/k).read_bytes()).hexdigest() for k in files},
                statistic_bytes_u16=2*2*sum((3 if cut is None else 4)**6 for cut in SPLITS),
                all_withdrawals=4)
    return bank, held, lock


def active(folder, cases, tree, reference, native=None):
    nodes, root, _ = fold(tree)
    env, judge = Environment(folder), Judge(folder)
    comparisons = 0
    for r, case in enumerate(cases):
        node, mask, best = root, 0, INF
        for k in range(7):
            act = nodes[node][0]
            if native is not None:
                require(native(node, 0) == act, "native action")
            if act == STOP:
                break
            require(not mask & (1 << act), "repeated call")
            mask |= 1 << act
            value = observe(env, case, act)
            best = min(best, value)
            symbol = 1 if value == INF else 2+int(tree.cut is not None and value > tree.cut)
            child = nodes[node][symbol]
            if native is not None:
                require(native(node, symbol) == child, "native successor")
            node = child
            comparisons += 1
        else:
            raise ValueError("did not stop")
        require(best < INF or mask == 63, "no offer")
        optimum = min((q for i in (0, 2, 4) for q in judge.solve(query(case, i)) if q is not None),
                      default=INF)
        require(mask == reference[3][r] and (best == optimum) == reference[1][r]
                and k == reference[2][r], "active agreement")
    env.unchanged()
    require(sum(env.calls) == comparisons == int(reference[2].sum()), "call count")
    return dict(calls=env.calls, transitions=comparisons, terminals=len(cases))


def panel_cases(held, extra):
    days = EXTRA if extra else (20, 26)
    return [(*q, day, c, n) for pair in held for q, day, c, n in
            product((pair, pair[::-1]), days, CABINS, PARTIES)]


def evaluate(folder, bank, held, lock, panel):
    cases = panel_cases(held, panel == "shifted")
    _, t, costs = batch(folder, cases)
    values = {n: execute(m, t) for n, m in bank.items()}
    active_check = active(folder, cases, bank["dedup"], values["dedup"])
    # Reproduce the locked transfer-first step control exactly.
    p = t[:, 1::2].min(axis=1)
    early = p < INF
    labels = t.min(axis=1)
    ok = ~early | (p == labels)
    count = np.where(early, 3, 6)
    step = (10*ok-count, ok, count, np.where(early, 42, 63))
    old = json.loads((HERE/"stop_score.json").read_bytes())[panel]
    require(all(old["methods"]["step/transfer_first"][k] == v for k, v in summary(step).items()),
            "old threshold")
    values["step"] = step
    n = len(t)
    values["all"] = (np.full(n, 4), np.ones(n, bool), np.full(n, 6), np.full(n, 63))
    scores = {k: summary(v) for k, v in values.items()}
    # The earlier grouped differences recover the cross-fit net exactly.
    group = {k: v[0].reshape(len(held), -1).sum(axis=1) for k, v in values.items()}
    group["crossfit"] = group["all"] + np.array(old["comparisons"]["all_six"]["group_tenths"])
    scores["crossfit"] = {k: old["methods"]["crossfit/transfer_first"][k]
                          for k in ("calls", "net", "correct")}
    require(int(group["crossfit"].sum()) == scores["crossfit"]["net"], "crossfit sum")
    require(all(s["net"] == 10*s["correct"]-s["calls"] for s in scores.values()), "ledger")
    comparisons = {}
    for k in ("all", "crossfit", "step", lock["selected"], "pool"):
        diff = group["dedup"]-group[k]
        comparisons[k] = dict(gain=int(diff.sum()), wins=int(sum(diff > 0)), ties=int(sum(diff == 0)),
                              losses=int(sum(diff < 0)), group=diff.tolist())
    return dict(count=len(cases), shared_calls=costs, active=active_check, metrics=scores,
                comparisons=comparisons)


def main(folder, lockfile, result=None):
    bank, held, frozen = prepare(folder)
    if result:
        require(frozen == json.loads(lockfile.read_bytes()), "selection changed")
        output = {name: evaluate(folder, bank, held, frozen, name) for name in ("old", "shifted")}
        output.update(lock_sha256=sha256(lockfile.read_bytes()).hexdigest(),
                      prior_sha256=sha256((HERE/"stop_score.json").read_bytes()).hexdigest())
    else:
        output = frozen
    with (result or lockfile).open("x") as f:
        json.dump(output, f, indent=2, sort_keys=True)
        f.write("\n")


if __name__ == "__main__":
    main(*map(Path, sys.argv[1:]))
