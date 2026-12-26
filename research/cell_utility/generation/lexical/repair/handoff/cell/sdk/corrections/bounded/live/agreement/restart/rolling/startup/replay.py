"""Matched fresh interpreter starts from one stopped database copy per archive and cut."""
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter_ns
from shutil import copytree
import json
import sys

from ...replay import steps
from ..replay import RESTARTS
from ..delta.transport import canonical
from ..delta.replay import final
from ..sole import authority
from .start import Channel, CASES
from .recover import synthetic, duplicate

ROOT = Path(__file__).resolve().parent


def snapshots(tasks, base, stops):
    root = base/"source"
    root.mkdir()
    authority.initialize(root, "sole")
    channel = authority.Channel(root, "sole")
    points = {}
    trial = 0
    previous = None
    for index, op in enumerate(steps(tasks), 1):
        result = channel.step(index, op)
        assert result
        if previous is not None:
            previous["next"] = op, result, canonical(root, "delta")
            previous = None
        if op != b"E":
            continue
        trial += 1
        if trial in stops:
            channel.close()
            dest = copytree(root, base/str(trial))
            previous = dict(root=dest, index=index, result=result, snapshot=canonical(root, "delta"))
            points[trial] = previous
            channel = authority.Channel(root, "sole")
            assert channel.step(index) == result and channel.detail == (5, 25, 0, 0, 0)
    channel.close()
    last, stats = final(root, "delta")
    assert previous is None and len(points) == len(stops)
    return points, dict(trials=trial, events=stats["events"], wrong=stats["live_wrong"],
                        windows=stats["delivered"], commands=index, requests=last[0])


def probe(point, case):
    index = point["index"]
    with TemporaryDirectory(prefix="startup-trial-") as folder:
        before = perf_counter_ns()
        root = duplicate(point["root"], folder)
        begin = perf_counter_ns()
        channel = Channel(root, case)
        ready = perf_counter_ns()
        answer = channel.step(index)
        done = perf_counter_ns()
        assert channel.prefix == (0, 0, 0) and answer == point["result"]
        assert channel.detail == (5, 25, 0, 0, 0)
        assert canonical(root, "delta") == point["snapshot"]
        op, expect, status = point["next"]
        assert channel.step(index+1, op) == expect
        costs = channel.close()
        assert canonical(root, "delta") == status
        assert op in (b"B", b"F")
        assert tuple(costs[k]["transactions"] for k in ("host", "sender", "reader")) == (1, 1, int(op == b"F"))
        assert costs["host"]["retry_sent"]+costs["host"]["retry_returned"] == 30
        return dict(channel.stats, copy_ns=begin-before, lookup_ns=done-ready, elapsed_ns=done-begin,
                    new_transactions=sum(r["transactions"] for r in costs.values()),
                    retry_cpu=sum(r.get("retry_cpu", 0) for r in costs.values()))


def evaluate(tasks, order, stops=RESTARTS, repeats=2):
    with TemporaryDirectory(prefix="startup-source-") as folder:
        points, report = snapshots(tasks, Path(folder), stops)
        rows = []
        for repeat in range(repeats):
            for slot, stop in enumerate(stops):
                start = (order+slot+2*repeat) % len(CASES)
                observations = {case: probe(points[stop], case) for case in CASES[start:]+CASES[:start]}
                rows.append(dict(point=stop, repeat=repeat, costs=observations))
        return dict(stream=report, paired=rows)


def study(repo):
    from ........telemetry import corpus
    tick = perf_counter_ns()
    old = json.loads((ROOT.parent/"sole"/"results.json").read_text())["streams"]
    groups, _ = corpus.load(repo, True)
    records = {}
    for idx, key in enumerate(corpus.PRIMARY):
        tasks = groups[key][37:]
        assert len(tasks) == 37
        result = evaluate(tasks, idx)
        prior = old[key]["sole"]
        assert all(result["stream"][f] == prior[f] for f in ("events", "wrong", "windows", "trials"))
        assert result["stream"]["commands"] == prior["inputs"]
        assert result["stream"]["requests"] == prior["work"]["reader"]["transactions"]
        records[key] = result
    return dict(streams=records, synthetic=synthetic(), wall_ns=perf_counter_ns()-tick)


if __name__ == "__main__":
    print(json.dumps(synthetic() if sys.argv[1] == "--synthetic" else study(Path(sys.argv[1])),
                     indent=2, sort_keys=True))
