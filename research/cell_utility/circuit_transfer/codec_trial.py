"""Precision tradeoffs in two-stage source graph messages. Public simulations only."""
from contextlib import contextmanager
from hashlib import sha256
import json
import multiprocessing
from pathlib import Path
import sys
from time import perf_counter_ns

import numpy as np

from laplace import NAMES, PAIRS, key, q24
from teachers import HERE, require
from tree_messages import node
from tree_trial import material, recv
from wire_codec import MODES, CodecLink, assess, certificate


def endpoint(owner, driver, links, inputs):
    try:
        driver.send(("ready", owner))
        while True:
            task = driver.recv()
            if task is None:
                return
            mode, k, job = task
            require(owner in job[1], "worker")
            peers = {i: CodecLink(link, mode) for i, link in links.items()}
            w, sent, received = node(owner, inputs[k], peers, job)
            actual = sum(c.sent for c in peers.values()), sum(c.received for c in peers.values())
            require(actual[0] <= sent and actual[1] <= received, "compressed length")
            driver.send((job[0], w, *actual))
    except BaseException as error:
        driver.send(("error", type(error).__name__, str(error)))
        raise
    finally:
        driver.close()
        for c in links.values():
            c.close()


@contextmanager
def hosts(inputs):
    ctx = multiprocessing.get_context("spawn")
    links = {i: {} for i in inputs}
    for a, b in PAIRS:
        links[a][b], links[b][a] = ctx.Pipe()
    procs, drivers = [], {}
    try:
        for i in inputs:
            drivers[i], remote = ctx.Pipe()
            p = ctx.Process(target=endpoint, args=(i, remote, links[i], inputs[i]))
            p.start()
            remote.close()
            procs.append(p)
        require(all(recv(c) == ("ready", k) for k, c in drivers.items()), "initialization")
        yield drivers
    finally:
        for d in drivers.values():
            try:
                d.send(None)
            except OSError:
                pass
            d.close()
        for bank in links.values():
            for c in bank.values():
                c.close()
        for p in procs:
            p.join(5)
            if p.is_alive():
                p.terminate()
                p.join()
        require(all(p.exitcode == 0 for p in procs), "participant exit")


def profile(mode, clients, count, label, case, offset, sample, prev):
    order, code, mu, ref, data, study = case
    job = count, order, code, mu, offset
    start = perf_counter_ns()
    for i in order:
        clients[i].send((mode, label, job))
    rows = [recv(clients[i]) for i in order]
    elapsed = perf_counter_ns()-start
    require(all(row[0] == count for row in rows), "receipt")
    tx, rx = (sum(row[j] for row in rows) for j in (2, 3))
    require(tx == rx and tx <= prev["wire_bytes"], "byte accounting")
    w = np.stack([row[1] for row in rows])
    delta = float(abs(ref-w).max())
    q, r2 = certificate(data, code, mu, w)
    refq = q24(ref)
    if mode in ("lossless", "original"):
        require(key(q24(w)) == prev["head"] and delta == prev["drift"], "exact wire check")
    if mode == "original":
        require(tx == prev["wire_bytes"], "original frame bytes")
    totals = [0, 0, 0]
    for j, i in enumerate(order):
        row = assess(sample[study.domain, i], q[j], refq[j], r2)
        totals = [a+b for a, b in zip(totals, row)]
    require(totals[0] == prev["actions"], "test coverage")
    return dict(bytes=tx, drift=delta, residual_squared=str(r2), q24_changed=int((q != refq).sum()),
                actions=totals[0], changed=totals[1], proved=totals[2]), elapsed


def run(folder, out, timing):
    inputs, cases = material(folder)
    raw = (HERE/"tree_wire.json").read_bytes()
    prev = json.loads(raw)
    for p, target in prev["files"].items():
        require(sha256((HERE/p).read_bytes()).hexdigest() == target, "tree manifest")
    samples = {}
    for _, _, _, _, _, study in cases.values():
        for i, name in enumerate(NAMES):
            if (study.domain, i) not in samples:
                samples[study.domain, i] = np.array([(*v.x, 1) for v in study.collect(name, 2)], np.int64)
    entries = {mode: {} for mode in MODES}
    times = {mode: [] for mode in MODES}
    jobs = 0
    with hosts(inputs) as clients:
        for run_id in range(4):
            for j, (label, case) in enumerate(sorted(cases.items(), reverse=bool(run_id % 2))):
                for rotation in range(len(case[0])):
                    ident = label+"_"+str(rotation)
                    m = (run_id+j+rotation) % len(MODES)
                    for mode in MODES[m:]+MODES[:m]:
                        jobs += 1
                        row, elapsed = profile(mode, clients, jobs, label, case, rotation, samples,
                                               prev["cases"][ident])
                        require(entries[mode].setdefault(ident, row) == row, "unstable packet")
                        if run_id:
                            times[mode].append(elapsed)
    summary = {}
    for mode, values in entries.items():
        require(set(values) == set(prev["cases"]), "missing comparison")
        total = {k: sum(r[k] for r in values.values()) for k in
                 ("bytes", "actions", "changed", "proved", "q24_changed")}
        total["max_drift"] = max(r["drift"] for r in values.values())
        total["fully_proved"] = sum(r["actions"] == r["proved"] for r in values.values())
        summary[mode] = total
    files = ("tree_wire.json", "wire_codec.py", "codec_trial.py", "WIRE_PLAN.md")
    result = dict(jobs=jobs, summary=summary, cases=entries,
                  files={p: sha256((HERE/p).read_bytes()).hexdigest() for p in files})
    for path, payload in ((out, result), (timing, times)):
        with path.open("x") as f:
            json.dump(payload, f, sort_keys=True, separators=(",", ":"))
            f.write("\n")


if __name__ == "__main__":
    run(*map(Path, sys.argv[1:]))
