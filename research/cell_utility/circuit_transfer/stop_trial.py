"""Freeze before running the two-window replay and three combination-window checks."""
from hashlib import sha256
import json
from itertools import product
from pathlib import Path
import sys
from time import perf_counter_ns

import numpy as np

from flex_data import (INF, NAMES, VISITED, Environment, Judge, input_row, observe, query,
                       requests, routes, training, snapshot, all_states, fit)
from flex_routes import actions, run
from flight_env import CABINS, PARTIES
from teachers import HERE, require
from stop_model import (backward, crossfit, exhaustive, fold_id, measure, path,
                        predict, summarize)

ORDERS = ("adaptive", "prior", "direct_first", "transfer_first", "interleaved")
EXTRA = (17, 23, 29)


def timed(record, key, operation, *args):
    start = perf_counter_ns()
    output = operation(*args)
    record[key] = perf_counter_ns()-start
    return output


def get_sources(folder):
    locked = json.loads((HERE/"flex_lock.json").read_bytes())
    bank, first, held, _ = fit(folder)
    require({str(k): sha256(w.astype("<i8").tobytes()).hexdigest() for k, w in bank.items()}
            == locked["weights"], "previous heads")
    cal = locked["calibration"]
    fixed = cal["controls"]["rule"]
    orders = dict(zip(ORDERS, (None, fixed["order"], [0, 2, 4, 1, 3, 5], [1, 3, 5, 0, 2, 4],
                              list(range(6))), strict=True))
    policies = dict(orders=orders, adaptive=cal["coalitions"]["15"]["policy"], cutoff=fixed["cutoff"])
    train = routes(folder)[0]
    cases = training(train["dedup"])
    x, table, calls = snapshot(folder, cases)
    require(len(cases) == len(set(cases)) == 294, "dedup")
    coordinates = {v: j for j, v in enumerate(cases)}
    idx = {name: np.array([coordinates[v] for v in training(train[name])]) for name in NAMES}
    idx["pooled"] = np.concatenate(list(idx.values()))
    idx["unique"] = np.arange(len(cases))
    ids = np.array([fold_id(*q[:2]) for q in cases])
    learners = {}
    for name, order in orders.items():
        d = path(x, table, bank, policies["adaptive"], order)
        learners[name] = {k: backward(d.subset(i)) for k, i in idx.items()}
        learners[name]["crossfit"] = crossfit(d, ids)
    hashes = {o: {k: sha256(v.astype("<i8").tobytes()).hexdigest() for k, v in heads.items()}
              for o, heads in learners.items()}
    ledger = dict(training_calls=calls, fold_sizes=np.bincount(ids).tolist(), models=hashes)
    return bank, learners, policies, first, held, ledger


def metrics(data):
    net, ok, n, _ = data
    return dict(net=int(net.sum()), calls=int(n.sum()), correct=int(ok.sum()))


def detailed(data):
    net, ok, n, _ = data
    return dict(**metrics(data), by_calls=np.bincount(n, minlength=7)[1:].tolist(),
                wrong_by_calls=np.bincount(n[~ok], minlength=7)[1:].tolist())


def all_methods(x, table, bank, learners, policies, limits=None):
    values, chosen, cutoffs = {}, {}, {}
    for name, order in policies["orders"].items():
        d = path(x, table, bank, policies["adaptive"], order)
        cutoffs[name] = exhaustive(d) if limits is None else limits[name]
        for k, threshold in cutoffs[name].items():
            values[k+"/"+name] = measure(d, d.best <= threshold)
        for k, w in learners[name].items():
            values[k+"/"+name] = predict(d, w)
        if name == "prior":
            values["old_rule"] = measure(d, d.best <= policies["cutoff"])
        if name == "direct_first":
            offer = np.zeros_like(d.win)
            offer[:, 2] = True
            values["three_direct"] = measure(d, offer)
            values["all_six"] = measure(d, np.zeros_like(offer))
    z, seen = all_states(x, table)
    a, b, bias = policies["adaptive"]
    kernels = actions(z, seen < INF, {a: bank[a], b: bank[b]})
    data, masks = run(seen, kernels, (a, b, bias))
    values["old_circuit"] = (*data, masks)
    if limits is None:
        for k in ("step", "constant", *learners["adaptive"]):
            for label, options in (("", ORDERS), ("_fixed", ORDERS[1:])):
                def ranking(name):
                    net, _, calls, _ = values[name]
                    return int(net.sum()), -int(calls.sum())
                chosen[k+label] = max([k+"/"+s for s in options], key=ranking)
    return values, chosen, cutoffs


def batch(folder, cases):
    # Non-training centers are mapped to the 'not 26' date bit. Search uses the true dates.
    env = Environment(folder)
    judge = Judge(folder)
    x, table = [], []
    for q in cases:
        a, b, day, cabin, n = q
        x.append(input_row(env.airports, (a, b, 26 if day == 26 else 20, cabin, n)))
        offers = [observe(env, q, i) for i in range(6)]
        independent = [INF if v is None else v for i in (0, 2, 4)
                       for v in judge.solve(query(q, i))]
        require(offers == independent, "judgment")
        table.append(offers)
    env.unchanged()
    return np.array(x, dtype=np.uint8), np.array(table), env.calls


def active(folder, cases, x, bank, policy, order, weights, result):
    env = Environment(folder)
    counts = [0]*6
    for j, q in enumerate(cases):
        used = 0
        cost = np.full(6, INF)
        for k in range(6):
            if order is None:
                z, p = all_states(x[j:j+1], cost[None, :])
                m = policy[0] if p[0, used] == INF else policy[1]
                logits = z[0, used].astype(np.int64)@bank[m][:, :6]
                i = max((a for a in range(6) if not VISITED[used, a]), key=lambda a: logits[a])
            else:
                i = order[k]
            cost[i] = observe(env, q, i)
            used |= 1 << i
            counts[k] += 1
            if k < 5 and cost.min() < INF:
                _, row = summarize(cost[None, :], VISITED[[used]], x[j:j+1])
                if row[0].astype(np.int64)@weights[k] > 0:
                    break
        require(used == result[3][j] and k+1 == result[2][j], "active trajectory")
    env.unchanged()
    require(sum(env.calls) == sum(counts) == result[2].sum(), "calls")
    return dict(by_type=env.calls, reached=counts)


def evaluate(folder, held, bank, learners, p, locked, stress):
    days = EXTRA if stress else (20, 26)
    cases = [(*q, day, c, n) for pair in held for q, day, c, n in
             product((pair, pair[::-1]), days, CABINS, PARTIES)]
    x, table, calls = batch(folder, cases)
    values, _, _ = all_methods(x, table, bank, learners, p, locked["cutoffs"])
    selected = locked["selected"]
    student = selected["crossfit"]
    main = values[student]
    order = student.split("/")[1]
    executed = active(folder, cases, x, bank, p["adaptive"], p["orders"][order],
                      learners[order]["crossfit"], main)
    contrasts = {}
    for key in ("all_six", "old_rule", "old_circuit", "three_direct", selected["step"],
                selected["crossfit_fixed"], "crossfit/adaptive"):
        d = (main[0]-values[key][0]).reshape(len(held), -1).sum(axis=1)
        contrasts[key] = dict(gain=int(d.sum()), win=int(sum(d > 0)), tie=int(sum(d == 0)),
                              loss=int(sum(d < 0)), group_tenths=d.tolist())
    return dict(cases=len(cases), calls=calls, active=executed, comparisons=contrasts,
                methods={k: detailed(v) for k, v in values.items()})


def main(folder, lockfile, timing, output=None):
    clock = {}
    bank, learners, p, first, held, ledger = timed(clock, "fitting", get_sources, folder)
    x, t, calls = timed(clock, "calibration_queries", snapshot, folder, requests(first))
    values, chosen, cutoffs = timed(clock, "selection", all_methods, x, t, bank, learners, p)
    sources = ("stop_model.py", "stop_trial.py", "STOP_PLAN.md", "flex_data.py", "flex_routes.py",
               "flex_lock.json", "flight_env.py")
    fixed = dict(files={n: sha256((HERE/n).read_bytes()).hexdigest() for n in sources},
                 training=ledger, selected=chosen, cutoffs=cutoffs, policies=p,
                 calibration={k: metrics(v) for k, v in values.items()}, calibration_calls=calls)
    if output:
        require(fixed == json.loads(lockfile.read_bytes()), "frozen choices")
        data = dict(lock_sha256=sha256(lockfile.read_bytes()).hexdigest())
        for panel in ("old", "shifted"):
            data[panel] = timed(clock, panel, evaluate, folder, held, bank, learners, p,
                                fixed, panel == "shifted")
    else:
        data = fixed
    for path, obj in ((output or lockfile, data), (timing, clock)):
        with path.open("x") as f:
            json.dump(obj, f, sort_keys=True, indent=2)
            f.write("\n")


if __name__ == "__main__":
    main(*map(Path, sys.argv[1:]))
