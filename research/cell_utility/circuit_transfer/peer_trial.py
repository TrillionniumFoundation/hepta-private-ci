"""Local participant checks. Driver-only observations are kept off the training links."""
from contextlib import contextmanager
from hashlib import sha256
import json
import multiprocessing
from pathlib import Path
import sys
from time import perf_counter_ns

import numpy as np

from energy import F
from laplace import NAMES, PAIRS, describe, q24
from peer_bounds import KINDS, participant
from teachers import HERE, require
from tree_messages import orient
from tree_trial import material, recv


def endpoint(i, control, pipes, inputs, samples):
    try:
        control.send(("ready", i))
        while True:
            cmd = control.recv()
            if cmd is None:
                return
            label, spec = cmd
            require(i in spec[1], "inactive")
            observation = participant(i, inputs[label], samples[label.split("_")[0]], pipes, spec)
            control.send((spec[0], observation))
    except BaseException as exc:
        control.send(("error", type(exc).__name__, str(exc)))
        raise
    finally:
        control.close()
        for p in pipes.values():
            p.close()


@contextmanager
def hosts(inputs, samples):
    ctx = multiprocessing.get_context("spawn")
    links = {i: {} for i in inputs}
    clients, jobs = {}, []
    for a, b in PAIRS:
        links[a][b], links[b][a] = ctx.Pipe()
    try:
        for i in inputs:
            clients[i], channel = ctx.Pipe()
            p = ctx.Process(target=endpoint, args=(i, channel, links[i], inputs[i], samples[i]))
            p.start()
            channel.close()
            jobs.append(p)
        for i, c in clients.items():
            require(recv(c) == ("ready", i), "worker init")
        yield clients
    finally:
        for c in clients.values():
            try:
                c.send(None)
            except OSError:
                pass
            c.close()
        for pipes in links.values():
            for conn in pipes.values():
                conn.close()
        for p in jobs:
            p.join(10)
            if p.is_alive():
                p.terminate()
                p.join()
        require(all(p.exitcode == 0 for p in jobs), "worker stopped")


def reference(label, job, offset, bits, case, clients, samples):
    order, code, mu, ref, data, study = case
    parents = orient(order, code, offset)
    pairs = describe(code, order)[0]
    start = perf_counter_ns()
    for i in order:
        clients[i].send((label, (job, order, code, mu, offset, bits)))
    values = {}
    for i in order:
        ack, v = recv(clients[i])
        require(ack == job, "incorrect job")
        values[i] = v
    elapsed = perf_counter_ns()-start
    tx, rx = [np.array([v[k] for v in values.values()]) for k in ("tx", "rx")]
    require(np.array_equal(tx.sum(0), rx.sum(0)), "frame ledger")
    dense = q24(ref)
    counts, mistakes, qdiff, largest = {}, 0, 0, 0.
    for j, i in enumerate(order):
        v = values[i]
        gram, rhs = data[i]
        r = gram@v["z"]+4*v["z"]-F*rhs
        for a, b in pairs:
            if i in (a, b):
                r += mu*(v["z"]-values[a+b-i]["z"])
        require(np.array_equal(r, v["residual"]), "neighbor reconstruction")
        x = samples[i][study.domain]
        discrepancy = (x@dense[j]).argmax(1) != (x@v["q"]).argmax(1)
        flags = v["flags"]
        require(len(flags) == len(x) and not np.any(discrepancy & flags), "false positive")
        qdiff += int((dense[j] != v["q"]).sum())
        largest = max(largest, float(abs(ref[j]-v["z"]/F).max()))
        mistakes += int(discrepancy.sum())
        root = i
        while parents[root] is not None:
            root = parents[root]
        n, through = counts.get(root, (0, 0))
        counts[root] = n+len(x), through+int(flags.sum())
    require(counts == {i: v["count"] for i, v in values.items() if v["count"] is not None},
            "component count")
    return dict(bytes_by_kind=tx.sum(0).tolist(), bytes=int(tx.sum()), peak=int((tx+rx).sum(1).max()),
                frames=5*len(pairs), q24_different=qdiff, changed=mistakes, drift=largest,
                actions=sum(v[0] for v in counts.values()), certified=sum(v[1] for v in counts.values()),
                components=len(counts), complete=sum(n == good for n, good in counts.values())), elapsed


def run(folder, path, clock):
    inputs, cases = material(folder)
    samples = {i: {} for i in inputs}
    for *_, study in cases.values():
        for i, k in enumerate(NAMES):
            if study.domain not in samples[i]:
                samples[i][study.domain] = np.array([(*s.x, 1) for s in study.collect(k, 2)], np.int64)
    results, time, jobs = {27: {}, 29: {}}, {27: [], 29: []}, 0
    with hosts(inputs, samples) as clients:
        for repeat in range(4):
            for j, label in enumerate(sorted(cases, reverse=bool(repeat%2))):
                case = cases[label]
                for offset in range(len(case[0])):
                    key = label+"_"+str(offset)
                    for bits in ((29, 27) if (repeat+j+offset)%2 else (27, 29)):
                        jobs += 1
                        record, ns = reference(label, jobs, offset, bits, case, clients, samples)
                        require(results[bits].setdefault(key, record) == record, "replay difference")
                        if repeat:
                            time[bits].append(ns)
    summary = {}
    for bits, log in results.items():
        names = ("bytes", "frames", "q24_different", "changed", "actions", "certified",
                 "components", "complete")
        summary[bits] = {n: sum(v[n] for v in log.values()) for n in names}
        summary[bits].update({kind: sum(e["bytes_by_kind"][j] for e in log.values())
                              for j, kind in enumerate(KINDS)})
        summary[bits].update(peak=max(e["peak"] for e in log.values()),
                             drift=max(e["drift"] for e in log.values()),
                             successful=sum(v["actions"] == v["certified"] for v in log.values()))
    files = ("peer_trial.py", "peer_bounds.py", "energy.py", "laplace_lock.json",
             "tree_trial.py", "tree_messages.py", "PEER_PLAN.md")
    data = dict(labels=KINDS, summaries=summary, schedules=results, jobs=jobs,
                files={p: sha256((HERE/p).read_bytes()).hexdigest() for p in files})
    for output, value in ((path, data), (clock, time)):
        with output.open("x") as f:
            json.dump(value, f, sort_keys=True, separators=(",", ":"))
            f.write("\n")


if __name__ == "__main__":
    run(*map(Path, sys.argv[1:]))
