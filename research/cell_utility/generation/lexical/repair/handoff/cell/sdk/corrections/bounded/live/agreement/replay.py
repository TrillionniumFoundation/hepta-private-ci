"""Fixed demonstration on the 37 previously used training-domain replay tasks."""
import json
from pathlib import Path
import sys
from time import perf_counter_ns, process_time_ns

from .....telemetry import corpus
from .....telemetry.model import Predict
from ..stream import forecast, WINDOWS
from .client import Agree
from .wire import MODES, FAULTS, program

HERE = Path(__file__).resolve().parent


def interruptions():
    output = {}
    for phase in (*FAULTS, "none"):
        checks = {}
        for mode in MODES:
            with program(tuple(str(i) for i in range(13)), phase) as channel:
                client = Agree(channel.branch(2, mode))
                try:
                    client.begin()
                    for _ in range(3):
                        client.announce((2,))
                        client.respond((1,))
                    client.end()
                    client.finish()
                except (OSError, ValueError):
                    assert phase != "none" and client.closed
                assert client.closed
                refused = 0
                for operation in (client.begin, client.flush, client.finish):
                    try:
                        operation()
                    except ValueError:
                        refused += 1
                checks[mode] = dict(status=client.stage, confirmed=client.confirmed,
                                    observed=client.control["events"], refused=refused)
        assert checks["rank"] == checks["preflush"] == checks["relay"]
        output[phase] = checks["preflush"]
    return output


def local(stream):
    start, tick = perf_counter_ns(), process_time_ns()
    model = Predict("history", None)
    wrong = 0
    for task in stream:
        for trial in task:
            model.last.clear()
            for batch in trial:
                _, pred = forecast(model, tuple(m for m, _ in batch))
                wrong += sum(p != y for p, (_, y) in zip(pred, batch, strict=True))
                model.update(batch)
    return wrong, dict(wall=perf_counter_ns()-start, host=process_time_ns()-tick)


def branch(pipe, stream, mode, width, ref):
    start, tick = perf_counter_ns(), process_time_ns()
    client = Agree(pipe.branch(width, mode))
    for task in stream:
        for trial in task:
            client.begin()
            for batch in trial:
                client.announce(tuple(m for m, _ in batch))
                client.respond(tuple(y for _, y in batch))
            client.end()
    result = client.finish()
    clock = dict(wall=perf_counter_ns()-start, host=process_time_ns()-tick, reader=pipe.cpu, **client.work)
    assert client.stage == "complete" and result["live_wrong"] == ref["actual_wrong"]
    assert not result["changed"] and not result["lost"] and not result["gained"]
    assert result["bytes"]["menu"] == ref["events"]
    assert result["bytes"]["preview"] == ref["bytes"]["preview"]
    if mode != "preflush" or width == 1:
        assert result["waits"] == ref["waits"]
        assert result["total"] == ref["total"]+result["bytes"].get("extra", 0)
    if mode == "preflush":
        assert not result["hint_bits"] and not result["bytes"].get("extra")
    if mode == "relay":
        assert not result["extra_predictions"] and not result["extra_updates"]
    else:
        assert result["extra_updates"] == result["events"]
    return result, clock


def panel(pipe, stream, previous):
    record = {}
    errors, base = local(stream)
    assert errors == previous["1"]["preview"]["live_wrong"]
    timer = dict(local=base)
    for width in WINDOWS:
        rows, costs = {}, {}
        ref = previous[str(width)]["preview"]
        for mode in MODES:
            rows[mode], costs[mode] = branch(pipe, stream, mode, width, ref)
        record[str(width)] = rows
        timer[str(width)] = costs
    return record, timer


def run(repo):
    start = perf_counter_ns()
    data, _ = corpus.load(repo, True)
    results, clocks = {}, {}
    previous = json.loads((HERE.parent/"results.json").read_text())
    with program(corpus.METHODS) as pipe:
        for key, tasks in data.items():
            assert len(tasks) == 74
            results[key], clocks[key] = panel(pipe, tasks[37:], previous[key])
    return dict(records=results, faults=interruptions()), dict(wall=perf_counter_ns()-start, times=clocks)


if __name__ == "__main__":
    values, timing = run(Path(sys.argv[1]))
    print(json.dumps(values, indent=2, sort_keys=True))
    print(json.dumps(timing, indent=2, sort_keys=True), file=sys.stderr)
