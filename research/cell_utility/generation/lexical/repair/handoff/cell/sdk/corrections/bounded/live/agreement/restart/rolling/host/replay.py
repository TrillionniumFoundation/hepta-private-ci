"""Three live processes, independent stores. The controller never re-supplies a durable replay."""
from collections import Counter
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter_ns
import json
import sys

from ...replay import steps
from ..combine.replay import unpack
from ..delta.replay import final
from ..delta.transport import canonical
from ..replay import RESTARTS, add
from .client import Host
from .recover import CASES, synthetic
from .storage import bootstrap, space

ROOT = Path(__file__).resolve().parent


def execute(tasks, mode, strategy, stops=RESTARTS):
    with TemporaryDirectory(prefix="upstream-replay-") as root:
        setup = bootstrap(root, mode)
        worker = Host(root, mode, strategy)
        ready = worker.ready_ns
        work = dict(host=Counter(), sender=Counter(), reader=Counter())
        trials, answers, states, restarts = 0, [], [], {}
        sent = received = source_bytes = command_bytes = answer_bytes = 0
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
                worker = Host(root, mode, strategy)
                retry = worker.step(index)
                if mode == "ram":
                    assert retry == b""
                    source_bytes += 4+len(op)
                    retry = worker.step(index, op, replay=True)
                assert retry and retry == result
                restarts[trials] = perf_counter_ns()-tick
                assert worker.detail[2:] == (0, 0, 0)
                assert bool(worker.detail[0]) == (mode != "output")
                assert canonical(root, "delta") == check
        sent += worker.detail[2]
        received += worker.detail[3]
        add(work, worker.close())
        signature, stats = final(root, "delta")
        unpack(work, strategy)
        host = work["host"]
        n = len(answers)
        assert host["transactions"] == n*("ram", "input", "output").index(mode)
        assert host["logical"] == {"ram": 0, "input": command_bytes, "output": command_bytes+answer_bytes}[mode]
        assert host["sent"] == command_bytes+4*n and host["returned"] == answer_bytes+24*n
        assert host["retries"] == len(restarts)
        assert sent+received == work["sender"]["acks"]+5*signature[0]
        assert work["sender"]["transactions"] == n*(2 if strategy == "separate" else 1)+signature[0]
        assert work["reader"]["transactions"] == signature[0]
        row = dict(inputs=n, events=stats["events"], wrong=stats["live_wrong"], trials=trials,
                   windows=stats["delivered"], setup=setup, ready_ns=ready, restart_ns=restarts,
                   host_source_retry_bytes=source_bytes, sent=sent, returned=received, work=work, files=space(root, mode))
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
        for mode, strategy in CASES[i:]+CASES[:i]:
            data, trace = execute(tasks, mode, strategy)
            if reference is None:
                reference = trace
            assert reference == trace
            match = old[key]["512"][strategy]
            for field in ("inputs", "events", "trials", "wrong", "windows"):
                assert match[field] == data[field]
            for side in ("sender", "reader"):
                for field in ("logical", "db_wchar", "db_syscw", "transactions"):
                    assert match["work"][side][field] == data["work"][side][field]
            row.setdefault(mode, {})[strategy] = data
        records[key] = row
    return dict(streams=records, synthetic=synthetic(), wall_ns=perf_counter_ns()-tick)


if __name__ == "__main__":
    print(json.dumps(synthetic() if sys.argv[1] == "--synthetic" else study(Path(sys.argv[1])),
                     indent=2, sort_keys=True))
