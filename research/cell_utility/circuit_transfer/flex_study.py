"""Fit, freeze, then evaluate and execute the selected policy one read at a time."""
from fractions import Fraction as F
from hashlib import sha256
from itertools import permutations
import json
from pathlib import Path
import sys

import numpy as np

from teachers import HERE, NAMES, require
from flex_data import (INF, STOP, Environment, Judge, all_states, fit, input_row,
                       observe, requests, snapshot, query)
from flex_routes import (calibrate, dependencies, actions, direct_decision, rule, run)


def prepare(folder):
    bank, first, held, training = fit(folder)
    x, prices, calls = snapshot(folder, requests(first))
    cal = calibrate(x, prices, bank)
    pins = ("flex_data.py", "flex_routes.py", "flex_study.py", "FLEX_PLAN.md", "flight_env.py",
            "flight_study.py", "teachers.py", "sources.json")
    lock = dict(files={k: sha256((HERE/k).read_bytes()).hexdigest() for k in pins},
                cells=list(NAMES), training=training, calibration_calls=calls, calibration=cal,
                weights={str(k): sha256(v.astype("<i8").tobytes()).hexdigest()
                         for k, v in bank.items()})
    return bank, held, lock


def summarize(triple):
    net, correct, counts = triple
    require(len(net) % 24 == 0 and len(net) == len(correct) == len(counts), "panels")
    require((net == correct*10-counts).all() and (counts >= 1).all() and
            (counts <= 6).all(), "payment units")
    return dict(net=int(net.sum()), correct=int(correct.sum()), calls=int(counts.sum()),
                group_tenths=net.reshape(-1, 24).sum(axis=1).tolist(),
                by_calls=np.bincount(counts, minlength=7)[1:].tolist())


def actual(folder, cases, bank, policy, reference, mask, hook=None):
    """Only the observed offers are passed to the next action. Check truth at termination."""
    env, judge = Environment(folder), Judge(folder)
    actions_checked = 0
    wins = calls = 0
    for i, task in enumerate(cases):
        partial = {}
        base = input_row(env.airports, task)
        used = 0
        while len(partial) < 6:
            a = direct_decision(base, used, partial, bank, policy)
            if hook is not None:
                require(a == hook(base, used, partial), "different action")
            actions_checked += 1
            if a == STOP:
                break
            require(a not in partial, "cannot read twice")
            partial[a] = observe(env, task, a)
            used |= 1 << a
        # No outcome or oracle values were supplied to the step function.
        price = min(partial.values())
        truth = min((v for j in (0, 2, 4) for v in judge.solve(query(task, j))
                     if v is not None), default=INF)
        ok = price == truth and (price < INF or len(partial) == 6)
        require(used == mask[i] and ok == reference[1][i] and len(partial) == reference[2][i],
                "active execution vs table")
        wins += int(ok)
        calls += len(partial)
    env.unchanged()
    require(calls == sum(env.calls), "physical calls")
    return dict(actual_calls=env.calls, correct=wins, calls=calls,
                decisions=actions_checked, terminal_checks=len(cases))


def transitions(records, cal):
    """Nonempty predecessors only. No fabricated zero-Cell service model."""
    edges = {}
    for m in range(1, 16):
        for i in (1, 2, 4, 8):
            if m & i:
                continue
            a, b = str(m), str(m|i)
            edges[a+"/"+b] = [cal[b]["net"]-cal[a]["net"], records[b]["net"]-records[a]["net"]]
    require(len(edges) == 28 and all(v[0] >= 0 for v in edges.values()), "join graph")
    changes = []
    for order in permutations((1, 2, 4, 8)):
        m, lost = order[0], 0
        for bit in order[1:]:
            diff = edges[str(m)+"/"+str(m|bit)][1]
            lost += int(diff < 0)
            m |= bit
        changes.append(lost)
    final_mask = dependencies(cal["15"]["policy"])
    return dict(edges=edges, regressions=sum(v[1] < 0 for v in edges.values()),
                orders_with_regression=sum(n > 0 for n in changes),
                stale_after_removing=[n for i, n in enumerate(NAMES) if final_mask & (1 << i)])


def evaluate(folder, bank, held, lock):
    cases = requests(held)
    x, prices, calls = snapshot(folder, cases)
    z, visible = all_states(x, prices)
    controls = lock["calibration"]["controls"]
    cal = lock["calibration"]["coalitions"]
    table = actions(z, visible < INF, bank)
    records = {}
    for name, choice in {**controls, **cal}.items():
        if name == "rule":
            values = rule(prices, choice["order"], choice["cutoff"])
        else:
            values, mask = run(visible, table, choice["policy"])
            if name == "15":
                live = actual(folder, cases, bank, choice["policy"], values, mask)
        records[name] = summarize(values)
    success = np.ones(len(cases), dtype=bool)
    exhaustive = np.full(len(cases), 6, dtype=int)
    oracle = np.where(visible[:, 63] < INF, 1, 6)
    records["oracle"] = summarize((10-oracle, success, oracle))
    records["full_search"] = summarize((10-exhaustive, success, exhaustive))
    for k, r in records.items():
        require(all(a <= b for a, b in zip(r["group_tenths"], records["oracle"]["group_tenths"],
                                           strict=True)), "oracle bound")
    contrasts = {}
    for k in ("single", "subset", "pooled", "rule", "unique", "average"):
        delta = np.array(records["15"]["group_tenths"]) - records[k]["group_tenths"]
        contrasts[k] = dict(wins=int(sum(delta > 0)), ties=int(sum(delta == 0)),
                            losses=int(sum(delta < 0)), net=records["15"]["net"]-records[k]["net"])
    n = len(cases)
    gap = F(cal["15"]["net"], 10*(sum(lock["calibration_calls"])//6))-F(records["15"]["net"], 10*n)
    return dict(count=n, all_actions=calls, active=live, metrics=records, primary=contrasts,
                calibration_minus_score=str(gap), growth=transitions(records, cal))


def main(folder, lock_path, results=None):
    bank, held, locked = prepare(folder)
    if results:
        require(locked == json.loads(lock_path.read_bytes()), "lock mismatch")
        data = dict(lock_sha256=sha256(lock_path.read_bytes()).hexdigest(),
                    **evaluate(folder, bank, held, locked))
    else:
        data = locked
    with (results or lock_path).open("x") as f:
        json.dump(data, f, indent=2, sort_keys=True)
        f.write("\n")


if __name__ == "__main__":
    main(*map(Path, sys.argv[1:]))
