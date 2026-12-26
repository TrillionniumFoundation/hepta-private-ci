"""Local source support and stale-policy counterfactuals on the published panels."""
from concurrent.futures import ProcessPoolExecutor
from hashlib import sha256
import json
import multiprocessing
from pathlib import Path
import sys

import numpy as np

from flex_data import INF, VISITED, NAMES, Environment, requests, routes, snapshot, split, training
from stop_trial import batch
from table_dp import execute, fold
from table_trial import choose, panel_cases, summary
from teachers import HERE, require
from union_stats import BITS, FULL, SupportIndex, growth, recheck


def simulate(folder, routes):
    tasks = training(routes)
    require(len(tasks) == len(set(tasks)) == 6*len(routes), "unique source tasks")
    _, t, calls = snapshot(folder, tasks)
    return {key: tuple(quote) for key, quote in zip(tasks, t.tolist(), strict=True)}, calls


def fit(folder):
    sets, exposed = routes(folder)
    first, held = split(Environment(folder).airports, exposed)
    with ProcessPoolExecutor(max_workers=4, mp_context=multiprocessing.get_context("spawn")) as p:
        jobs = {b: p.submit(simulate, folder, sets[k]) for b, k in zip(BITS, NAMES, strict=True)}
        records = {b: f.result() for b, f in jobs.items()}
    shards = {b: v[0] for b, v in records.items()}
    index = SupportIndex.build(shards)
    direct, edges = recheck(index, shards)
    _, cal, calls = snapshot(folder, requests(first))
    info, bank = {}, {}
    old = json.loads((HERE/"table_lock.json").read_bytes())
    for m in range(1, FULL+1):
        model, proof = choose(index.total(m), cal)
        rebuilt, check = choose(direct[m], cal)
        require(proof == check and fold(rebuilt) == fold(model)
                and np.array_equal(rebuilt.action, model.action), "downstream re-fit")
        if m in BITS or m == FULL:
            require(old["choices"][NAMES[BITS.index(m)] if m in BITS else "dedup"] == proof,
                    "existing reference")
        bank[m] = model
        info[m] = dict(tasks=int(direct[m][0][0, 0]), **proof)
    groups = {g: int(v[0][0, 0]) for g, v in index.by_set.items()}
    require(all(n % 6 == 0 for n in groups.values()) and sum(groups.values()) == 294,
            "support")
    files = ("union_stats.py", "union_trial.py", "UNION_PLAN.md", "table_lock.json", "table_score.json")
    return held, bank, dict(sources=NAMES, by_support=groups, edges=edges, models=info,
                            calls={b: v[1] for b, v in records.items()}, calibration_calls=calls,
                            naive_failures=sum(x["overdeleted"] > 0 for x in edges),
                            files={k: sha256((HERE/k).read_bytes()).hexdigest() for k in files})


def panel(folder, key, held, bank, lock):
    cases = panel_cases(held, key == "shifted")
    _, prices, calls = batch(folder, cases)
    n = len(cases)
    outputs = {0: (np.full(n, 4), np.ones(n, bool), np.full(n, 6), np.full(n, 63))}
    outputs.update({m: execute(v, prices) for m, v in bank.items()})
    scores = {m: summary(v) for m, v in outputs.items()}
    old = json.loads((HERE/"table_score.json").read_bytes())[key]["metrics"]
    for m, k in zip((0, *BITS, FULL), ("all", *NAMES, "dedup"), strict=True):
        require(scores[m] == old[k], "old scores")
    quotes = {m: np.where(VISITED[v[3]], prices, INF).min(axis=1) for m, v in outputs.items()}
    withdrawals = []
    for record in lock["edges"]:
        m, b = record["before"], record["bit"]
        a, c = outputs[m | b], outputs[m]
        entries = dict(was=m | b, lost=b, visits=int((a[3] != c[3]).sum()),
                       new_errors=int((a[1] & ~c[1]).sum()), repairs=int((~a[1] & c[1]).sum()),
                       correctness_changes=int((a[1] != c[1]).sum()),
                       answer_changes=int((quotes[m | b] != quotes[m]).sum()),
                       gain=scores[m]["net"]-scores[m | b]["net"])
        if record["new_tasks"] == 0:
            require(all(np.array_equal(x, y) for x, y in zip(a, c, strict=True)), "clone")
        withdrawals.append(entries)
    return dict(n=n, shared_reads=calls, scores=scores, withdrawal=withdrawals, **growth(scores))


def run(folder, lockfile, result=None):
    held, bank, lock = fit(folder)
    if result:
        require(json.loads(json.dumps(lock)) == json.loads(lockfile.read_bytes()), "lock mismatch")
        data = {p: panel(folder, p, held, bank, lock) for p in ("old", "shifted")}
        merged = {k: {c: sum(data[p]["scores"][k][c] for p in ("old", "shifted"))
                      for c in ("calls", "net", "correct")} for k in range(FULL+1)}
        data["joint"] = dict(scores=merged, **growth(merged))
        data["lock"] = sha256(lockfile.read_bytes()).hexdigest()
    else:
        data = lock
    with (result or lockfile).open("x") as f:
        json.dump(data, f, indent=2, sort_keys=True)
        f.write("\n")


if __name__ == "__main__":
    run(*map(Path, sys.argv[1:]))
