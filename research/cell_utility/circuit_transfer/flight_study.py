"""Train four public process-local flight policies and choose on disjoint pairs."""
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor
from hashlib import sha256
from itertools import product
import json
import multiprocessing
from pathlib import Path
import sys

import numpy as np

from flight_env import (CABINS, PARTIES, Environment, Judge, correct, minimum,
                        needs_more, split, tasks)
from teachers import HERE, NAMES, load, moments, prefix, prepare, require

FAMILIES = ("copy", "feedback", "expanded")
RULES = ("both", "direct", "empty", "price")
TOOLS = ("search_direct_flight", "search_onestop_flight")


def searches(ep):
    order = defaultdict(list)
    for m in ep["messages"]:
        if m["role"] != "assistant":
            continue
        for call in m.get("tool_calls") or []:
            if call["name"] in TOOLS:
                a = call["arguments"]
                q = a["origin"], a["destination"], a["date"]
                order[q].append(TOOLS.index(call["name"]))
    return order


def worker(folder, name, allowed):
    env, judge = Environment(folder), Judge(folder)
    exposed = set()
    rows = {k: [] for k in FAMILIES}
    omitted = 0
    for ep in load(folder, "airline", name)[1]:
        traces = searches(ep)
        exposed.update(tuple(sorted(q[:2])) for q in traces)
        if (prefix.task_root("airline", ep["task_id"]) not in allowed or
                ep["reward_info"]["reward"] != 1):
            continue
        for route, sequence in traces.items():
            if sequence[0] != 0:
                omitted += 1
                continue
            for cabin, n in product(CABINS, PARTIES):
                query = (*route, cabin, n)
                x, direct = env.direct(query)
                connection = env.connection(query)
                require((direct, connection) == judge.solve(query), "training result mismatch")
                feedback = int(needs_more(direct, connection))
                rows["expanded"].append((x, feedback))
                if cabin == "economy" and n == 1:
                    rows["copy"].append((x, int(1 in sequence)))
                    rows["feedback"].append((x, feedback))
    env.unchanged()
    parts, counts = {}, {}
    for k, v in rows.items():
        x = np.stack([a for a, _ in v])
        y = np.eye(2, dtype=np.int64)[[b for _, b in v]]
        parts[k] = (x.T@x, x.T@y, x, y)
        counts[k] = [len(v), int(y[:, 1].sum())]
    # Raw binary rows are local verification witnesses only. No privacy claim.
    return parts, exposed, dict(omitted_first_transfer=omitted, sources=counts, calls=env.calls)


def encoded(a, b):
    w = moments.solve(a, b)
    require(w.shape == (65, 2) and abs(w).max() <= 8, "parameter")
    return np.rint(prefix.Q*w).astype(np.int64)


def trained(parts, names):
    require(len(set(names)) == len(names) and len(names), "duplicate or empty")
    g = sum(parts[n][0] for n in names)
    h = sum(parts[n][1] for n in names)
    x = np.vstack([parts[n][2] for n in names])
    y = np.vstack([parts[n][3] for n in names])
    require(len(x) <= 65536 and np.array_equal(g, x.T@x) and np.array_equal(h, x.T@y),
            "central rebuild")
    return encoded(g, h)


def train(folder):
    study = prepare(folder, "airline")
    with ProcessPoolExecutor(max_workers=4, mp_context=multiprocessing.get_context("spawn")) as pool:
        pending = {n: pool.submit(worker, folder, n, study.blocks[0]) for n in NAMES}
        samples = {n: future.result() for n, future in pending.items()}
    exposed = set.union(*(v[1] for v in samples.values()))
    lock = {n: samples[n][2] for n in NAMES}
    require(sum(v["omitted_first_transfer"] for v in lock.values()) == 11 and
            sum(v["sources"]["copy"][0] for v in lock.values()) == 339, "source counts")
    models = {}
    for k in FAMILIES:
        source = {n: samples[n][0][k] for n in NAMES}
        models[k+"/pool"] = trained(source, NAMES)
        g, h = [sum(source[n][j] for n in NAMES) for j in (0, 1)]
        for n in NAMES:
            models[k+"/"+n] = trained(source, (n,))
            rest = trained(source, tuple(m for m in NAMES if m != n))
            without = encoded(g-source[n][0], h-source[n][1])
            require(np.array_equal(rest, without), "withdrawal")
            models[k+"/omit_"+n] = without
    return models, exposed, lock


def tune(signal, forced, needed):
    require(len(signal) == len(forced) == len(needed) and len(needed), "calibration")
    optional = [(int(s), bool(b)) for s, f, b in zip(signal, forced, needed, strict=True) if not f]
    require(optional, "no calibration decisions")
    by_score = defaultdict(list)
    for s, b in optional:
        by_score[s].append(b)
    n = len(signal)
    correct_count, calls = n, 2*n
    best = (10*correct_count - calls, -calls, -(min(by_score)-1))
    for s, batch in sorted(by_score.items()):
        correct_count -= sum(batch)
        calls -= len(batch)
        best = max(best, (10*correct_count - calls, -calls, -s))
    u, neg_calls, neg_tau = best
    return dict(tenths=int(u), calls=int(-neg_calls), threshold=int(-neg_tau))


def scores(x, w):
    s = x@w
    require(abs(s).max() <= 8*prefix.Q, "score")
    return s[..., 1]-s[..., 0]


def calibration(env, judge, pairs, bank):
    states, prices, forced, needed = [], [], [], []
    for pair in pairs:
        for q in tasks(pair):
            x, d = env.direct(q)
            v = env.connection(q)
            require((d, v) == judge.solve(q), "calibration result mismatch")
            states.append(x)
            prices.append(0 if d is None else d)
            forced.append(d is None)
            needed.append(needs_more(d, v))
    x = np.stack(states)
    cal = {k: tune(scores(x, w), forced, needed) for k, w in bank.items()}
    cal["price"] = tune(prices, forced, needed)
    n = len(needed)
    for k, c, a in (("both", 2*n, n), ("direct", n, n-sum(needed)),
                    ("empty", n+sum(forced), n-sum(needed)+sum(forced))):
        cal[k] = dict(tenths=10*a-c, calls=c)
    def best(keys):
        return max(keys, key=lambda k: cal[k]["tenths"])
    choices = {family: best([family+"/"+n for n in NAMES]) for family in FAMILIES}
    choices["rule"] = best(RULES)
    env.unchanged()
    return cal, choices


def fix(folder):
    bank, exposed, sources = train(folder)
    env = Environment(folder)
    cal_pairs, held = split(env.airports, exposed)
    require(len(cal_pairs) == 44 and len(held) == 88 and
            not (set(cal_pairs) | set(held)) & exposed and not set(cal_pairs) & set(held),
            "pair split")
    cal, choices = calibration(env, Judge(folder), cal_pairs, bank)
    model_ids = {k: sha256(w.astype("<i8").tobytes()).hexdigest() for k, w in bank.items()}
    files = ("flight_env.py", "flight_study.py", "teachers.py", "FLIGHT_PLAN.md", "sources.json")
    result = dict(files={k: sha256((HERE/k).read_bytes()).hexdigest() for k in files},
                  training=sources, calibration=cal, calibration_calls=env.calls,
                  selected=choices, model_ids=model_ids, withdrawals_verified=12,
                  pairs=dict(excluded_keys=len(exposed), calibration=len(cal_pairs),
                             held=len(held), split_sha256=prefix.root([cal_pairs, held])))
    return bank, held, result


def decide(x, d, bank, cal):
    # This interface receives no connection result or judge.
    pick = {"both": True, "direct": False, "empty": d is None,
            "price": d is None or d > cal["price"]["threshold"]}
    for name, w in bank.items():
        if "/omit_" not in name:
            pick[name] = bool(d is None or scores(x, w) > cal[name]["threshold"])
    return pick


def evaluate(folder, bank, pairs, lock):
    env, judge = Environment(folder), Judge(folder)
    counts, grouped = defaultdict(lambda: [0, 0, 0, 0]), defaultdict(list)
    for pair in pairs:
        pending = defaultdict(list)
        for q in tasks(pair):
            x, d = env.direct(q)
            pick = decide(x, d, bank, lock["calibration"])
            require(pick["both"], "full control")
            # The all-search control guarantees one shared physical query.
            v = env.connection(q)
            independent = judge.solve(q)
            require((d, v) == independent, "scoring result mismatch")
            truth = minimum(*independent)
            pick["oracle"] = needs_more(*independent)
            for name, use in pick.items():
                ok = correct(d, use, v if use else None, truth)
                require(ok == (use or not pick["oracle"]), "terminal identity")
                total = counts[name]
                total[0] += int(ok)
                total[1] += 1 + int(use)
                total[2] += int(not use and not ok)
                total[3] += int(use and not pick["oracle"])
                pending[name].append(10*int(ok)-1-int(use))
        for name, values in pending.items():
            require(len(values) == 36, "pair")
            grouped[name].append(sum(values))
    env.unchanged()
    n = len(pairs) * 36
    require(env.calls == [n, n] and all(len(s) == len(pairs) for s in grouped.values()), "queries")
    summary = {}
    for name, (correct_count, calls, missed, redundant) in counts.items():
        s = 10*correct_count - calls
        require(s == sum(grouped[name]), "utility")
        summary[name] = dict(correct=correct_count, calls=calls, utility_tenths=s,
                             premature=missed, redundant=redundant)
    candidate = grouped["expanded/pool"]
    contrasts = {}
    for name in (lock["selected"]["rule"], lock["selected"]["expanded"]):
        delta = [a-b for a, b in zip(candidate, grouped[name], strict=True)]
        contrasts[name] = dict(wins=sum(d > 0 for d in delta), losses=sum(d < 0 for d in delta),
                               ties=delta.count(0), deltas_tenths=delta)
    return dict(questions=n, shared_calls=env.calls, independent_checks=n,
                results=summary, primary=contrasts)


def run(folder, lockfile, results=None):
    bank, held, lock = fix(folder)
    if results:
        require(lock == json.loads(lockfile.read_bytes()), "unfrozen policy")
        data = dict(lock_sha256=sha256(lockfile.read_bytes()).hexdigest(),
                    **evaluate(folder, bank, held, lock))
    else:
        data = lock
    with (results or lockfile).open("x") as f:
        json.dump(data, f, indent=2, sort_keys=True)
        f.write("\n")


if __name__ == "__main__":
    run(*map(Path, sys.argv[1:]))
