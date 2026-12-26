"""Independent worker processes, controlled timings and exact model comparisons."""
from contextlib import contextmanager
from hashlib import sha256
import json
import multiprocessing
from pathlib import Path
import sys
from time import perf_counter_ns

import numpy as np

from laplace import (D, NAMES, PAIRS, Assessment, Local, coupled, describe, key, q24, training)
from laplace_trial import DOMAINS, dump
from teachers import HERE, prepare, require
from tree_messages import DOWN, HEADER, NLOWER, UP, orient, size, worker


def material(folder):
    raw = (HERE/"laplace_lock.json").read_bytes()
    lock = json.loads(raw)
    for p, target in lock["files"].items():
        require(sha256((HERE/p).read_bytes()).hexdigest() == target, "prior input")
    specs, inputs, studies = {}, {i: {} for i in range(4)}, {}
    for domain in DOMAINS:
        studies[domain] = study = prepare(folder, domain)
        for wave, record in enumerate(lock["domains"][domain]["waves"]):
            matrices, _ = training(study, wave)
            choices = [(None, record["selected"]["sparse"], record["weights"]["sparse"])]
            if wave == 3:
                choices.extend((NAMES.index(k), v["selected"], v["digest"])
                               for k, v in record["leave_out"].items())
            for lost, s, expected in choices:
                label = domain+"_"+str(wave)+("_minus_"+NAMES[lost] if lost is not None else "")
                data = {i: v for i, v in matrices.items() if i != lost}
                for i, value in data.items():
                    inputs[i][label] = value
                order = tuple(sorted(data))
                code, mu = s["code"], s["strength"]
                orient(order, code, 0)
                ref, _, _ = coupled(data, code, mu)
                require(key(q24(ref)) == expected, "changed joint head")
                specs[label] = (order, code, mu, ref, data, study)
    return inputs, specs


def recv(conn):
    require(conn.poll(45), "worker unavailable")
    result = conn.recv()
    if result[0] == "error":
        raise ValueError(str(result))
    return result


@contextmanager
def workers(inputs, times):
    ctx = multiprocessing.get_context("spawn")
    links = {i: {} for i in inputs}
    clients, processes = {}, []
    start = perf_counter_ns()
    for a, b in PAIRS:
        links[a][b], links[b][a] = ctx.Pipe()
    try:
        for i in inputs:
            clients[i], child = ctx.Pipe()
            p = ctx.Process(target=worker, args=(i, child, links[i], inputs[i]))
            p.start()
            child.close()
            processes.append(p)
        for i, c in clients.items():
            require(recv(c) == ("ready", i), "worker identity")
        times["open_ns"] = perf_counter_ns()-start
        yield clients
    finally:
        start = perf_counter_ns()
        for c in clients.values():
            try:
                c.send(None)
            except (BrokenPipeError, EOFError, OSError):
                pass
            c.close()
        for sockets in links.values():
            for c in sockets.values():
                c.close()
        for p in processes:
            p.join(10)
            if p.is_alive():
                p.terminate()
                p.join()
        times["close_ns"] = perf_counter_ns()-start
        require(all(p.exitcode == 0 for p in processes), "worker exit")


def raw_cost(orders, graph, rotation, classes):
    parents = orient(orders, graph, rotation)
    count = 0
    for start in orders:
        while parents[start] is not None:
            count += 1
            start = parents[start]
    # Idealised gather of integer raw stats and return of a single quantized head.
    bytes_each = 2*HEADER.size+2*(NLOWER+D*classes)+4*D*classes
    return dict(hops=count, direct=graph.bit_count()*bytes_each, relayed=count*bytes_each)


def solve(job, label, args, rotation, controls):
    order, code, strength, ref, data, study = args
    spec = (job, order, code, strength, rotation)
    start = perf_counter_ns()
    for i in order:
        controls[i].send((label, spec))
    rows = [recv(controls[i]) for i in order]
    elapsed = perf_counter_ns()-start
    require(all(r[0] == job for r in rows), "step")
    weights = np.stack([r[1] for r in rows])
    sent, received = [sum(r[j] for r in rows) for j in (2, 3)]
    classes = weights.shape[2]
    pairs, _ = describe(code, order)
    expected = len(pairs)*(size(UP, classes)+size(DOWN, classes))
    require(sent == received == expected, "wire ledger")
    discrepancy = float(abs(ref-weights).max())
    require(discrepancy < 1e-9, "floating point solution")
    q, g = q24(weights), q24(ref)
    err = 0.
    for index, i in enumerate(order):
        local = Local.from_raw(data[i])
        residual = local.a@weights[index]-local.b
        for pair in pairs:
            if i in pair:
                residual += strength*(weights[index]-weights[order.index(sum(pair)-i)])
        err = max(err, float(abs(residual).max()))
    require(err < 1e-7, "stationarity")
    cases = different = 0
    for i, name in enumerate(order):
        x = np.array([(*v.x, 1) for v in study.collect(NAMES[name], 2)], dtype=np.int64)
        cases += len(x)
        different += int(((x@q[i]).argmax(1) != (x@g[i]).argmax(1)).sum())
    return dict(frames=2*len(pairs), wire_bytes=sent, hottest=max(r[2]+r[3] for r in rows),
                raw_reference=raw_cost(order, code, rotation, classes), head=key(q), entries=q.size,
                q24_differences=int((q != g).sum()), actions=cases, action_differences=different,
                drift=discrepancy, residual=err), elapsed


def run(folder, result, timing):
    inputs, cases = material(folder)
    clocks = {"measure_ns": {}}
    checks = {}
    job = 0
    with workers(inputs, clocks) as controls:
        for repeat in range(4):
            for label in sorted(cases, reverse=repeat % 2 == 1):
                args = cases[label]
                for r in range(len(args[0])):
                    rotation = (repeat+r) % len(args[0])
                    k = label+"_"+str(rotation)
                    job += 1
                    value, cost = solve(job, label, args, rotation, controls)
                    require(checks.setdefault(k, value) == value, "inconsistent rerun")
                    if repeat:
                        clocks["measure_ns"].setdefault(k, []).append(cost)
    summary = {k: sum(v[k] for v in checks.values()) for k in
               ("frames", "wire_bytes", "entries", "q24_differences", "actions", "action_differences")}
    summary.update({k: max(v[k] for v in checks.values()) for k in ("hottest", "drift", "residual")})
    summary.update({"raw_"+k: sum(v["raw_reference"][k] for v in checks.values())
                    for k in ("direct", "relayed")})
    files = ("tree_trial.py", "tree_messages.py", "laplace_lock.json")
    out = dict(summary=summary, jobs=job, unique_root_schedules=len(checks), cases=checks,
               files={p: sha256((HERE/p).read_bytes()).hexdigest() for p in files})
    for path, data in ((result, out), (timing, clocks)):
        with path.open("xb") as f:
            f.write(dump(data))


if __name__ == "__main__":
    run(*map(Path, sys.argv[1:]))
