"""Four paired child processes per policy and start on the native controller."""
import json
import os
from pathlib import Path
import sys
import tempfile

from daycenter_choose import START as STARTS, leave_out
from fremont_daily import check, fingerprint, wire
from fremont_meter import once


def reduce_ab(table):
    lock = dict(choices={}, runs={}, native={}, image=None)
    for start in STARTS:
        e,h = (table[start][r] for r in "EH")
        check(e["image"] == h["image"] and e["start"] == h["start"] == start)
        check(e["rule"] == "E" and h["rule"] == "H")
        check(e["native"] == h["native"])
        lock["native"][start] = e["native"]
        if lock["image"] is None:
            lock["image"] = e["image"]
        check(lock["image"] == h["image"])
        choices = {rule: {} for rule in "EH"}
        check(e["years"].keys() == h["years"].keys())
        for y in e["years"]:
            for rule in "EH":
                choices[rule][y] = table[start][rule]["years"][y].pop("choice")
            check(e["years"][y] == h["years"][y])
            z = h["years"][y]["evidence"]
            check(choices["E"][y]["names"] == [z["external"]])
            check(choices["H"][y]["names"] == leave_out(z))
        lock["runs"][start] = e["years"]
        lock["choices"][start] = choices
    return lock


def suite(native, phase, root, source, timing):
    check(sys.platform.startswith("linux") and phase in ("ab", "c"))
    core = max(os.sched_getaffinity(0))
    os.sched_setaffinity(0, {core})
    check(os.sched_getaffinity(0) == {core})
    for k in ("OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "OMP_NUM_THREADS"):
        check(os.environ.get(k) == "1")
    here = str(Path(__file__).with_name("daycenter_choose.py"))
    table, meters = {}, []
    with tempfile.TemporaryDirectory() as directory:
        for i in range(4):
            for j, start in enumerate(STARTS):
                order = "EH" if (i + j) % 2 == 0 else "HE"
                for rule in order:
                    cmd = [sys.executable, "-B", here, native, phase, root, source, rule, start]
                    out, bill = once(cmd, Path(directory) / str(len(meters)))
                    check(table.setdefault(start, {}).setdefault(rule, out) == out)
                    meters.append(dict(trial=i, order=order, start=start, rule=rule, **bill))
    if phase == "c":
        check(len({row["native"] for group in table.values() for row in group.values()}) == 1)
    answer = reduce_ab(table) if phase == "ab" else table
    with Path(timing).open("xb") as sink:
        sink.write(wire(dict(phase=phase, core=core, python=sys.version.split()[0],
                             digest=fingerprint(answer), meters=meters)))
    return answer


if __name__ == "__main__":
    sys.stdout.buffer.write(wire(suite(*sys.argv[1:])))
