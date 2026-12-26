"""Pair on the same host commands; compare physical requests submitted at unchanged settings."""
from collections import Counter, defaultdict
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter_ns
import json
import sys

from ...replay import steps
from ..replay import add, RESTARTS
from ..delta import transport, replay as prior
from ..writes.instrumentation import process
from ..pages.layout import page
from .sender import pair, CASES
from .recover import synthetic

ROOT = Path(__file__).resolve().parent


def unpack(logs, mode):
    values = logs["sender"]
    totals, groups = Counter(), defaultdict(Counter)
    for key in list(values):
        if "." in key:
            name, field = key.split(".")
            groups[name][field] = values.pop(key)
    for name, row in groups.items():
        totals.update(row)
        assert row["tx"] == row["count"]*(int(name[1])+(2 if mode == "separate" else 1))
    for key, key2 in (("wchar", "db_wchar"), ("syscw", "db_syscw"), ("tx", "transactions"),
                      ("cpu", "cpu"), ("logical", "logical")):
        assert totals[key] == values[key2]
    return dict(groups)


def execute(tasks, mode):
    with TemporaryDirectory(prefix="combine-replay-") as root:
        time0, before = perf_counter_ns(), process()
        transport.create(root, "delta")
        setup = {k: v-before[k] for k, v in process().items()}
        setup["elapsed_ns"] = perf_counter_ns()-time0
        initial = perf_counter_ns()
        channel = pair(root, mode)
        first_ns = perf_counter_ns()-initial
        logs = dict(sender=Counter(), reader=Counter())
        responses, states, restarts = [], [], {}
        trials = 0
        for index, op in enumerate(steps(tasks), 1):
            result = channel.step(index, op)
            assert result is not None
            responses.append(result)
            if op != b"E":
                continue
            trials += 1
            if trials in RESTARTS:
                confirmed = channel.metrics[0]
                add(logs, channel.close())
                state = transport.canonical(root, "delta")
                states.append(state[0])
                assert state[1]["events"] == confirmed
                tick = perf_counter_ns()
                channel = pair(root, mode)
                assert channel.known == index and channel.confirmed == confirmed
                assert channel.step(index, op) == result
                restarts[trials] = perf_counter_ns()-tick
                assert channel.metrics[1:4] == (0, 0, 0)
                assert transport.canonical(root, "delta") == state
        add(logs, channel.close())
        signature, stats = prior.final(root, "delta")
        groups = unpack(logs, mode)
        assert sum(row["count"] for row in groups.values()) == len(responses)
        assert sum(int(name[1])*row["count"] for name, row in groups.items()) == signature[0]
        assert logs["reader"]["transactions"] == signature[0]
        assert logs["sender"]["transactions"] == (2 if mode == "separate" else 1)*len(responses)+signature[0]
        assert logs["sender"]["snapshots"] == trials//4
        out = dict(groups=groups, retained=prior.space(root, "delta"), work=logs, setup=setup, first_ns=first_ns,
                   restart_ns=restarts, inputs=len(responses), events=stats["events"], wrong=stats["live_wrong"],
                   windows=stats["delivered"], trials=trials)
        return out, (responses, states, signature)


def study(repo):
    from ........telemetry import corpus
    tick = perf_counter_ns()
    old = json.loads((ROOT.parent/"pages"/"results.json").read_text())["streams"]
    data, _ = corpus.load(repo, True)
    streams = {}
    for index, key in enumerate(corpus.PRIMARY):
        tasks = data[key][37:]
        assert len(tasks) == 37
        reference = None
        logs = {}
        for size, mode in CASES[index:]+CASES[:index]:
            with page(size):
                stats, signature = execute(tasks, mode)
            if reference is None:
                reference = signature
            assert reference == signature
            prior_run = old[key][str(size)]["delta"]
            for name in ("trials", "windows", "events", "wrong", "inputs"):
                assert stats[name] == prior_run[name]
            for side in ("reader", "sender"):
                expected = prior_run["work"][side]
                actual = stats["work"][side]
                assert expected["logical"] == actual["logical"]
                if mode == "separate" or side == "reader":
                    assert all(expected[k] == actual[k] for k in ("transactions", "db_wchar", "db_syscw"))
            logs.setdefault(size, {})[mode] = stats
        streams[key] = logs
    return dict(streams=streams, synthetic=synthetic(), wall_ns=perf_counter_ns()-tick)


if __name__ == "__main__":
    print(json.dumps(synthetic() if sys.argv[1] == "--synthetic" else study(Path(sys.argv[1])),
                     indent=2, sort_keys=True))
