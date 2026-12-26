"""Run train and held as separate, pinned, local public simulation stages."""
from hashlib import sha256
import json
from pathlib import Path
import platform
import sys
import time
import numpy
import pydantic

from .gate import active, learn, score, summarize
from .simulator import (METHODS, World, check, digest, encode, fingerprint,
                        independent, requests, usable)

HERE = Path(__file__).resolve().parent
FILES = ("PLAN.md", "PROOF.md", "__init__.py", "simulator.py", "gate.py", "run.py", "test_flight.py")


def lock():
    return {k: sha256((HERE/k).read_bytes()).hexdigest() for k in FILES}


def tick():
    return time.perf_counter_ns(), time.process_time_ns()


def elapsed(t):
    a, b = tick()
    return a-t[0], b-t[1]


def profile(values):
    return {name: dict(total_ns=sum(v), median_ns=sorted(v)[len(v)//2],
                       p95_ns=sorted(v)[(95*len(v)-1)//100], count=len(v))
            for name, v in zip(("wall", "cpu"), zip(*values, strict=True), strict=True)}


def query(tool, q, arm, times):
    start = tick()
    old = tool.db.flights.scans
    found = getattr(tool, METHODS[arm])(q.origin, q.dest, q.date)
    scans = tool.db.flights.scans - old
    times["search"].append(elapsed(start))
    start = tick()
    valid = usable(q, arm, found)
    times["filter"].append(elapsed(start))
    check(scans >= 1 and (arm or scans == 1), "sweep count")
    return valid, scans, len(found)


def labels(lists):
    best = min((v[0][0] for v in lists if v), default=None)
    return [int(bool(v) and v[0][0] == best) for v in lists]


def new_times():
    return dict(search=[], filter=[], end_to_end=[])


def paired_examples(world, train, reverse, clocks):
    start = tick()
    D, T = tools = [world.fresh(), world.fresh()]
    check(D.db is not T.db and D.db.flights is not T.db.flights, "separate instances")
    state = fingerprint(D)
    check(state == fingerprint(T), "same typed state")
    clocks["paired_startup"] = elapsed(start)
    times = [new_times(), new_times()]
    verify = []
    rows, keys = [], []
    for i, q in enumerate(requests(world.train if train else world.held, world.dates)):
        order = [0, 1] if (i+reverse) % 2 == 0 else [1, 0]
        answers = [None, None]
        for arm in order:
            start = tick()
            answers[arm] = query(tools[arm], q, arm, times[arm])
            times[arm]["end_to_end"].append(elapsed(start))
        start = tick()
        data, scans, raw = map(list, zip(*answers, strict=True))
        check(data == independent(world.records, q), "independent candidate join")
        cheap = labels(data)
        feasible = [int(bool(x)) for x in data]
        check(max(cheap) == max(feasible), "union attains best price")
        result = [digest(v) for v in data]
        verify.append(elapsed(start))
        keys.append([vars(q), result, scans, raw])
        rows.append(dict(request=q, signatures=result, cheap=cheap, feasible=feasible,
                         scans=scans, raw=raw))
    check(fingerprint(D) == fingerprint(T) == state and digest(world.records) == world.original,
          "unchanged inventory")
    for key, tm in zip(("direct", "transfer"), times, strict=True):
        clocks[key] = {k: profile(v) for k, v in tm.items()}
    clocks["independent_and_check"] = profile(verify)
    return rows, dict(state=state, paired=digest(keys))


def replay(world, rows, model, state, clocks):
    start = tick()
    receiver = world.fresh()
    check(fingerprint(receiver) == state, "initial state")
    clocks["gate_startup"] = elapsed(start)
    times = new_times()
    times["decision"] = []
    trace = []
    for row in rows:
        q = row["request"]
        start = tick()
        arm = int(score(active(q, world.codes, world.dates), model["trained"]) > 0)
        times["decision"].append(elapsed(start))
        valid, scans, found = query(receiver, q, arm, times)
        times["end_to_end"].append(elapsed(start))
        sig = digest(valid)
        check((sig, scans, found) == (row["signatures"][arm], row["scans"][arm], row["raw"][arm]),
              "actual replay")
        trace.append([arm, sig, scans, found])
    check(fingerprint(receiver) == state and digest(world.records) == world.original, "final state")
    clocks["gate"] = {k: profile(v) for k, v in times.items()}
    return dict(received=len(trace), scans=sum(t[2] for t in trace),
                transfers=sum(t[0] for t in trace), trace=digest(trace))


def run(repo, phase, order, clock_path):
    check(phase in ("train", "held") and order in ("0", "1"), "stage and reverse order")
    train = phase == "train"
    source = lock()
    check(json.loads((HERE/"source.json").read_bytes()) == source, "source lock")
    clocks = dict(phase=phase, reverse=int(order), units="ns [wall,cpu]", python=platform.python_version(),
                  numpy=numpy.__version__, pydantic=pydantic.__version__)
    start = tick()
    world = World(repo)
    meta = world.metadata()
    check(not set(world.train).intersection(world.held), "group separation")
    result = dict(phase=phase, source=source, meta=meta)
    if not train:
        frozen = json.loads((HERE/"training.json").read_bytes())
        check(frozen["phase"] == "train" and frozen["source"] == source and frozen["meta"] == meta,
              "training lock")
        model = frozen["model"]
        result["training"] = digest(frozen)
    clocks["load"] = elapsed(start)
    rows, fingerprints = paired_examples(world, train, int(order), clocks)
    result["fingerprints"] = fingerprints
    check(len(rows) == (126 if train else 64)*18, "query roster")
    if train:
        t = tick()
        model = learn(rows, world.codes, world.dates)
        result["model"] = model
        clocks["fit_both_and_verify"] = elapsed(t)
    else:
        check(fingerprints["state"] == frozen["fingerprints"]["state"], "training inventory")
        result["receiver"] = replay(world, rows, model, fingerprints["state"], clocks)
    t = tick()
    summary = summarize(rows, model, world.codes, world.dates, not train)
    result["summary"] = summary
    clocks["report"] = elapsed(t)
    if not train:
        check(result["receiver"]["scans"] == summary["methods"]["trained"]["scans"]
              and result["receiver"]["transfers"] == summary["transfers"]["trained"], "replay ledger")
    clocks["total"] = elapsed(start)
    Path(clock_path).write_bytes(encode(clocks)+b"\n")
    return result


if __name__ == "__main__":
    output = lock() if len(sys.argv) == 1 else run(*sys.argv[1:])
    print(encode(output).decode())
