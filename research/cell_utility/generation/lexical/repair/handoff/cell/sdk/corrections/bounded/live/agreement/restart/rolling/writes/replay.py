"""Same trials and actual restarts, without non-service probes. The old CPU prices stay frozen."""
from collections import Counter
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from time import perf_counter_ns

from ...replay import steps
from ..snapshot import create, INTERVALS
from ..replay import final, retained, add, RESTARTS
from .instrumentation import pair, calibration

ROOT = Path(__file__).resolve().parent


def execute(tasks, k):
    with TemporaryDirectory(prefix="public-write-") as root:
        create(root, k)
        logs = dict(sender=Counter(), reader=Counter())
        runs = pair(root, k)
        responses = []
        trials = 0
        for i, op in enumerate(steps(tasks), 1):
            reply = runs.step(i, op)
            assert reply is not None
            responses.append(reply)
            if op != b"E":
                continue
            trials += 1
            if trials in RESTARTS:
                add(logs, runs.close())
                runs = pair(root, k)
                assert runs.known == i and runs.step(i, op) == reply
                assert runs.metrics[1:4] == (0, 0, 0)
        add(logs, runs.close())
        signature, stats = final(root)
        for side, measures in logs.items():
            assert 0 < measures["db_wchar"] <= measures["wchar"]
            assert 0 < measures["db_syscw"] <= measures["syscw"]
        assert logs["reader"]["transactions"] == signature[0]
        assert logs["sender"]["transactions"] == 2*len(responses)+signature[0]
        return dict(work=logs, retained=retained(root), trials=trials, events=stats["events"],
                    wrong=stats["live_wrong"], windows=stats["delivered"]), (responses, signature)


def run(repo):
    from ........telemetry import corpus
    t = perf_counter_ns()
    old = json.loads((ROOT.parent/"results.json").read_text())["streams"]
    data, _ = corpus.load(repo, True)
    records = {}
    for index, key in enumerate(corpus.PRIMARY):
        records[key] = {}
        baseline = None
        for k in INTERVALS[index:]+INTERVALS[:index]:
            out, state = execute(data[key][37:], k)
            if baseline is None:
                baseline = state
            assert baseline == state
            prior = old[key][str(k)]
            assert all(prior[field] == out[field] for field in ("trials", "events", "wrong", "windows"))
            assert prior["final"] == out["retained"]
            for side in ("sender", "reader"):
                assert prior["work"][side]["logical"] == out["work"][side]["logical"]
            records[key][k] = out
    return dict(streams=records, control=calibration(), wall_ns=perf_counter_ns()-t)


if __name__ == "__main__":
    print(json.dumps(run(Path(sys.argv[1])), indent=2, sort_keys=True))
