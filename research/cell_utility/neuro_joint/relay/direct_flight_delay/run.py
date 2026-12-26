from hashlib import sha256
import json
from pathlib import Path
import sys

from ..direct_flight.run import elapsed, lock as flight_lock, tick
from ..direct_flight.simulator import World, check, digest, encode
from ..direct_flight_credit.replay import load
from ..direct_flight_credit.run import HERE as CREDIT, lock as credit_lock
from ..direct_flight_stream.run import HERE as STREAM, lock as stream_lock
from .metrics import FIELDS, assessment, detail, summarize
from .route import PATTERNS, PERIODS, SEEDS, assignment, path

HERE = Path(__file__).resolve().parent
FILES = ("PLAN.md", "PROOF.md", "__init__.py", "run.py", "route.py", "metrics.py", "test_delay.py",
         "../direct_flight_credit/replay.py", "../direct_flight_credit/source.json",
         "../direct_flight_credit/results.json", "../direct_flight_stream/trajectory.json",
         "../direct_flight_stream/source.json", "../direct_flight/source.json")


def lock():
    return {k: sha256((HERE/k).read_bytes()).hexdigest() for k in FILES}


def sweep(rows, initial, setup, prior, reverse, clocks):
    records, graphs, signatures = [], [], []
    possible = [False]*64
    for day in rows:
        for block in day:
            for case in block:
                possible[case.group] |= bool(max(case.cheap))
    check(sum(possible) == 54, "serviceable groups")
    patterns = {}
    for seed in SEEDS:
        schedule = assignment(seed)
        times = clocks.setdefault("paths", {})
        results = {}
        for name, period in [("frozen", 0), ("private", 0)]+[(p, k) for k in PERIODS for p in PATTERNS]:
            key = name if not period else name+"_"+str(period)
            start = tick()
            results[key] = path(rows, initial, setup, schedule, name, period, reverse)
            duration = elapsed(start)
            accum = times.setdefault(key, [0, 0])
            accum[0] += duration[0]
            accum[1] += duration[1]
        one = results["global_1"]
        if seed == -1:
            for name, known in (("global_1", prior["true"][-1]), ("private", prior["private"]),
                                ("frozen", prior["true"][0])):
                check([results[name][v] for v in ("cheap", "feasible", "scans", "wire")] == known[:4],
                      "past comparison")
            base = one["actions"]
        check(one["actions"] == base, "one-round invariance")
        for key, result in results.items():
            if key.startswith("adaptive_"):
                patterns.setdefault(key, []).append(result["adapted"])
        records.append({key: detail(row, results["private"], one, possible)
                        for key, row in results.items()})
        graphs.append(digest([schedule, [r["adapted"] for r in results.values()]]))
        signatures.append(digest({k: digest(v["actions"].hex()) for k, v in results.items()}))
    return dict(fields=FIELDS, seeds=SEEDS, possible=sum(possible), schedules=graphs,
                action_digests=signatures, group_choices=patterns,
                assignment_rows=[{k: [r[f] for f in FIELDS] for k, r in rec.items()} for rec in records],
                summary=summarize(records), tests=assessment(records))


def run(repo, order, clock):
    source = lock()
    check(source == json.loads((HERE/"source.json").read_bytes()) and order in ("0", "1"), "lock")
    t = tick()
    old = json.loads((STREAM/"trajectory.json").read_bytes())
    previous = json.loads((CREDIT/"results.json").read_bytes())
    check(old["source"] == stream_lock() and previous["source"] == credit_lock()
          and flight_lock() == json.loads((HERE/"../direct_flight/source.json").read_bytes()), "dependencies")
    world = World(repo)
    check(old["plan"] == digest([stream_lock(), world.metadata()]), "roster")
    reverse = bool(int(order))
    times = dict(load=elapsed(t), units="ns [wall,cpu]", reverse=int(reverse))
    rows, initial, setup = load(world, old, reverse, times.setdefault("evaluator", {}))
    start = tick()
    result = sweep(rows, initial, setup["setup"], previous["analysis"], reverse, times)
    times["sweep"] = elapsed(start)
    times["total"] = elapsed(t)
    Path(clock).write_bytes(encode(times)+b"\n")
    return dict(source=source, experiment=result, physical_evaluator=setup)


if __name__ == "__main__":
    print(encode(lock() if len(sys.argv) == 1 else run(*sys.argv[1:])).decode())
