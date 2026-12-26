"""Real local spawned endpoints, no changes to prediction, cadence or confirmation."""
from pathlib import Path
import json
import sqlite3
import sys
from tempfile import TemporaryDirectory
from time import perf_counter_ns

from ...replay import steps
from ..engine import CUTS
from ..delta import transport as t, replay
from .layout import CASES, page, controls, survey

ROOT = Path(__file__).resolve().parent


def stress(size, mode):
    # Large outstanding method list so that even compact rows require overflow pages.
    batch = tuple((i % 14, (i*3) % 7) for i in range(5000))
    small = ((1, 1),)
    trials = ((small,),)*7+((batch,), (small,))
    # Reuse seq=16 receiver cut. The held proposal occupies multiple pages at seq=15.
    with TemporaryDirectory(prefix="page-overflow-") as root:
        t.create(root, mode)
        channel = t.pair(root, mode, "reader_ack")
        responses, counts, duplicate = [], None, None
        for i, op in enumerate(steps((trials,)), 1):
            reply = channel.step(i, op)
            if op[:1] == b"M" and len(op) > 1000:
                counts = survey(size, root)
                channel.close()
                assert counts["reader"]["overflow"] > 0
                channel = t.pair(root, mode, "reader_ack")
                assert channel.step(i, op) == reply and channel.metrics[1:4] == (0, 0, 0)
            if reply is None:
                assert duplicate is None
                channel.close()
                channel = t.pair(root, mode)
                reply = channel.step(i, op)
                duplicate = channel.metrics[3]
                assert reply and duplicate == 1
            responses.append(reply)
        channel.close()
        signature, stats = replay.final(root, mode)
        assert counts and duplicate and stats["events"] == 5008 and stats["delivered"] == 9
        summary = dict(overflow={k: row["overflow"] for k, row in counts.items()},
                       events=stats["events"], delivered=stats["delivered"], duplicate=duplicate)
        return summary, (responses, signature)


def synthetic():
    reference = stressed = None
    out = {}
    for size, mode in CASES:
        with page(size):
            _, normal = replay.cut(mode, "none")
            if reference is None:
                reference = normal
            assert normal == reference
            cuts = {}
            for fault in CUTS:
                stats, sample = replay.cut(mode, fault)
                assert stats and sample == reference
                cuts[fault] = stats
            overflow, trace = stress(size, mode)
            if stressed is None:
                stressed = trace
            assert trace == stressed
            out.setdefault(size, {})[mode] = dict(cuts=cuts, controls=replay.safeguards(mode), stress=overflow)
    return out


def study(repo):
    from ........telemetry import corpus
    tick = perf_counter_ns()
    checks = controls()
    previous = json.loads((ROOT.parent/"delta"/"results.json").read_text())["streams"]
    groups, _ = corpus.load(repo, True)
    records = {}
    for index, key in enumerate(corpus.PRIMARY):
        trials = groups[key][37:]
        assert len(trials) == 37
        row, reference = {}, None
        for size, mode in CASES[index:]+CASES[:index]:
            with page(size):
                stats, signature = replay.execute(trials, mode)
            if reference is None:
                reference = signature
            assert signature == reference
            prior = previous[key][mode]
            assert all(stats[name] == prior[name] for name in ("events", "trials", "wrong", "windows", "inputs"))
            for side in ("sender", "reader"):
                for field in ("transactions", "logical"):
                    assert stats["work"][side][field] == prior["work"][side][field]
            for field in ("checkpoint", "tail", "reader_body"):
                assert stats["retained"][field] == prior["retained"][field]
            row.setdefault(size, {})[mode] = stats
        records[key] = row
    return dict(controls=checks, version=sqlite3.sqlite_version, streams=records, synthetic=synthetic(),
                wall_ns=perf_counter_ns()-tick)


if __name__ == "__main__":
    print(json.dumps(synthetic() if sys.argv[1] == "--synthetic" else study(Path(sys.argv[1])),
                     indent=2, sort_keys=True))
