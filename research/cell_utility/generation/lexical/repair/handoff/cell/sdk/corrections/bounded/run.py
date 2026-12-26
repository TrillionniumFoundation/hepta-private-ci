"""Training domain only. The previous development replay is already public."""
import json
from pathlib import Path
import sys
from time import perf_counter_ns

from ...telemetry.corpus import METHODS
from ..teaching import load, pooled, HERE
from .channel import channel
from .engine import RULES, SCHEDULE


def panel(pipe, stream, table, previous=None):
    pipe.setup(stream)
    row, timing, expected = {}, {}, {}
    for j, schedule in enumerate(SCHEDULE):
        row[schedule], timing[schedule] = {}, {}
        names = RULES if j % 2 == 0 else reversed(RULES)
        for rule in names:
            stats, elapsed, check = pipe.deliver(stream, rule, schedule, table)
            row[schedule][rule] = stats
            timing[schedule][rule] = elapsed
            short = rule.removeprefix("a")
            assert expected.setdefault(short, check) == check
            if previous:
                ref = previous[short]
                assert stats["wrong"] == ref["wrong"] and stats["events"] == ref["events"]
                if schedule == "task" and not rule.startswith("a"):
                    assert stats["payload"] == ref["payload"] and stats["bits"] == ref["bits"]
                    assert stats["warm"]+stats["packets"] == ref["wire"]["warm"]
    return row, timing


def study(repo):
    t = perf_counter_ns()
    training, dev, _, lock = load(repo)
    assert lock == json.loads((HERE/"lock.json").read_text())
    previous = json.loads((HERE/"results.json").read_text())["targets"]
    groups, times = {}, {}
    with channel(METHODS) as pipe:
        for owner in dev:
            groups[owner], times[owner] = panel(pipe, dev[owner], pooled(training[owner]), previous[owner]["main"])
    return groups, dict(wall=perf_counter_ns()-t, times=times)


if __name__ == "__main__":
    values, timing = study(Path(sys.argv[1]))
    print(json.dumps(values, indent=2, sort_keys=True))
    print(json.dumps(timing, indent=2, sort_keys=True), file=sys.stderr)
