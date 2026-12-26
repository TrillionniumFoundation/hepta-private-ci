"""Run the public simulation client. The CLI accepts no user content or external service."""
import argparse
from contextlib import nullcontext
import json
from pathlib import Path
import sys
from time import perf_counter_ns, process_time_ns

from ....telemetry import corpus
from .pipe import MODES, RECEIPT, local_program
from .stream import Attached, Client, WINDOWS

ROOT = Path(__file__).resolve().parent
ALL = ("attached", *MODES)


def profile(tasks, width):
    waits = [0]*width
    partial = windows = batches = replies = events = 0
    for task in tasks:
        for trial in task:
            n = len(trial)
            windows += (n+width-1)//width
            partial += int(n % width != 0)
            batches += n
            for i, batch in enumerate(trial):
                delay = min(width-1-(i % width), n-i-1)
                waits[delay] += len(batch)
                replies += (3*len(batch)+7)//8
                events += len(batch)
    return waits, partial, windows, batches, replies, events


def one(tasks, width, mode, pipe, previous):
    tick, host = perf_counter_ns(), process_time_ns()
    client = Client(Attached(width) if mode == "attached" else pipe.branch(width, mode))
    for task in tasks:
        for trial in task:
            client.begin()
            for batch in trial:
                methods = tuple(m for m, _ in batch)
                local, remote = client.announce(methods)
                if width == 1 and remote is not None:
                    assert local == remote
                labels = tuple(y for _, y in batch)
                client.respond(labels)
            client.end()
    stats = client.finish()
    elapsed = dict(wall=perf_counter_ns()-tick, host=process_time_ns()-host,
                   reader=0 if mode == "attached" else pipe.cpu)
    waits, partial, windows, batches, replies, events = profile(tasks, width)
    assert stats["waits"] == waits and stats["batches"] == batches
    assert stats["partial"] == partial and stats["delivered"] == windows
    assert stats["actual_wrong"] == previous["wrong"] and stats["events"] == events == previous["events"]
    if width == 1:
        assert stats["changed"] == 0 and stats["live_wrong"] == stats["actual_wrong"]
    wire = stats["bytes"]
    if mode != "attached":
        assert wire["menu"] == events
        assert wire.get("preview", 0) == (replies if mode == "preview" else 0)
        assert wire.get("flush", 0) == partial and wire["receipt"] == RECEIPT.size
    assert wire["ack"] == windows and stats["total"] == sum(wire.values())
    return stats, elapsed


def compare(rows):
    any_row = next(iter(rows.values()))
    for model in rows.values():
        for key in ("events", "errors", "trials", "batches", "waits", "actual_wrong", "live_wrong", "changed",
                    "lost", "gained", "live_missed", "live_false", "peak_events", "partial", "delivered"):
            assert model[key] == any_row[key]
    if set(rows) == set(ALL):
        attached, preview, subscription, direct = (rows[k] for k in ALL)
        assert preview["bytes"]["payload"] == subscription["bytes"]["payload"] == attached["bytes"]["payload"]
        assert preview["total"] == subscription["total"]+preview["bytes"]["preview"]
        assert subscription["total"] <= direct["total"]


def run(repo, modes, windows):
    start = perf_counter_ns()
    training, _ = corpus.load(repo, True)
    dev = {k: tasks[37:] for k, tasks in training.items()}
    assert len(dev) == 18 and all(len(v) == 37 for v in dev.values())
    previous = json.loads((ROOT.parent/"results.json").read_text())
    outputs, clocks = {}, {}
    manager = local_program(corpus.METHODS) if any(k != "attached" for k in modes) else nullcontext()
    with manager as pipe:
        for k, tasks in dev.items():
            group, timings = {}, {}
            for width in windows:
                rows, costs = {}, {}
                for mode in modes:
                    ref = previous[k]["batch"]["raw" if mode == "direct" else "aKT"]
                    rows[mode], costs[mode] = one(tasks, width, mode, pipe, previous[k]["batch"]["aKT"])
                    if width == 1:
                        assert rows[mode]["bytes"]["payload"] == ref["payload"]
                compare(rows)
                group[str(width)], timings[str(width)] = rows, costs
            outputs[k], clocks[k] = group, timings
    return outputs, dict(elapsed=perf_counter_ns()-start, times=clocks)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("repo", type=Path, help="existing local tau2 checkout at the public pinned revision")
    parser.add_argument("--mode", choices=ALL)
    parser.add_argument("--window", type=int, choices=WINDOWS)
    args = parser.parse_args()
    out, timing = run(args.repo, [args.mode] if args.mode else ALL, [args.window] if args.window else WINDOWS)
    print(json.dumps(out, indent=2, sort_keys=True))
    print(json.dumps(timing, indent=2, sort_keys=True), file=sys.stderr)


if __name__ == "__main__":
    main()
