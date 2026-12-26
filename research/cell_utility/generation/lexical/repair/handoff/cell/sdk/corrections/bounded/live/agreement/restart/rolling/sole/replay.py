"""Test the same admission behavior with one or two durable unfinished-input holders."""
from collections import Counter, defaultdict
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter_ns
import json
import sys

from ...replay import steps
from ..replay import RESTARTS, add
from ..delta.replay import final
from ..delta.transport import canonical
from ..host.storage import space
from .authority import Channel, initialize, MODES
from .recover import synthetic

ROOT = Path(__file__).resolve().parent


def buckets(log, mode):
    groups = defaultdict(Counter)
    for key in list(log):
        if "." in key:
            name, field = key.split(".")
            groups[name][field] = log.pop(key)
    for name, group in groups.items():
        calls = int(name[1])
        assert group["tx"] == group["count"]*(calls+int(not calls or mode == "duplicate"))
    for field, k in (("tx", "transactions"), ("wchar", "db_wchar"), ("syscw", "db_syscw"),
                     ("logical", "logical"), ("cpu", "cpu")):
        assert sum(group[field] for group in groups.values()) == log[k]
    return dict(groups)


def execute(tasks, mode, stops=RESTARTS):
    with TemporaryDirectory(prefix="sole-replay-") as root:
        setup = initialize(root, mode)
        worker = Channel(root, mode)
        ready = worker.ready_ns
        work = dict(host=Counter(), sender=Counter(), reader=Counter())
        trials, answers, states, restarts = 0, [], [], {}
        sent = received = command_bytes = answer_bytes = 0
        for index, op in enumerate(steps(tasks), 1):
            result = worker.step(index, op)
            assert result
            command_bytes += len(op)
            answer_bytes += len(result)
            answers.append(result)
            if op != b"E":
                continue
            trials += 1
            if trials in stops:
                sent += worker.detail[2]
                received += worker.detail[3]
                add(work, worker.close())
                check = canonical(root, "delta")
                states.append(check[0])
                tick = perf_counter_ns()
                worker = Channel(root, mode)
                assert worker.step(index) == result
                restarts[trials] = perf_counter_ns()-tick
                assert worker.detail == (5, 25, 0, 0, 0)
                assert canonical(root, "delta") == check
        sent += worker.detail[2]
        received += worker.detail[3]
        add(work, worker.close())
        signature, stats = final(root, "delta")
        groups = buckets(work["sender"], mode)
        n = len(answers)
        crossing = sum(row["count"] for name, row in groups.items() if name[1] != "0")
        host = work["host"]
        assert host["transactions"] == n and host["logical"] == command_bytes
        assert host["sent"] == command_bytes+4*n and host["returned"] == answer_bytes+24*n
        assert host["retries"] == len(restarts)
        assert sent+received == work["sender"]["acks"]+5*signature[0]
        assert work["sender"]["transactions"] == n+signature[0]-crossing*int(mode == "sole")
        assert work["reader"]["transactions"] == signature[0]
        row = dict(inputs=n, events=stats["events"], wrong=stats["live_wrong"], trials=trials, groups=groups,
                   windows=stats["delivered"], setup=setup, ready_ns=ready, restart_ns=restarts, crossing=crossing,
                   host_source_retry_bytes=0, sent=sent, returned=received, work=work, files=space(root, "input"))
        return row, (answers, states, signature)


def study(repo):
    from ........telemetry import corpus
    tick = perf_counter_ns()
    old = json.loads((ROOT.parent/"combine"/"results.json").read_text())["streams"]
    groups, _ = corpus.load(repo, True)
    records = {}
    for i, key in enumerate(corpus.PRIMARY):
        tasks = groups[key][37:]
        assert len(tasks) == 37
        reference, row = None, {}
        start = i % len(MODES)
        for mode in MODES[start:]+MODES[:start]:
            data, trace = execute(tasks, mode)
            if reference is None:
                reference = trace
            assert reference == trace
            match = old[key]["512"]["combined"]
            for field in ("inputs", "events", "trials", "wrong", "windows"):
                assert match[field] == data[field]
            for side in ("sender", "reader"):
                if side == "sender" and mode == "sole":
                    continue
                for field in ("logical", "db_wchar", "db_syscw", "transactions"):
                    assert match["work"][side][field] == data["work"][side][field]
            row[mode] = data
        assert all(row["sole"]["work"]["host"][field] == row["duplicate"]["work"]["host"][field]
                   for field in ("logical", "db_wchar", "db_syscw", "transactions"))
        records[key] = row
    return dict(streams=records, synthetic=synthetic(), wall_ns=perf_counter_ns()-tick)


if __name__ == "__main__":
    print(json.dumps(synthetic() if sys.argv[1] == "--synthetic" else study(Path(sys.argv[1])),
                     indent=2, sort_keys=True))
