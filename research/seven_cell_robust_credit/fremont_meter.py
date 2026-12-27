"""Repeated single-core child accounting, including interpreter, imports, files and checks."""
import json
import os
from pathlib import Path
import sys
import tempfile
import time

from fremont_daily import STARTS, check, fingerprint, wire


def once(command, target):
    # No pipeline, stdout is a regular file so a full response cannot block the child.
    actions = [(os.POSIX_SPAWN_OPEN, 1, str(target), os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)]
    t0 = time.perf_counter_ns()
    pid = os.posix_spawn(sys.executable, command, os.environ, file_actions=actions)
    waited, status, u = os.wait4(pid, 0)
    elapsed = time.perf_counter_ns() - t0
    check(pid == waited and os.waitstatus_to_exitcode(status) == 0)
    data = json.loads(target.read_bytes())
    return data, dict(wall_ns=elapsed, user_us=round(u.ru_utime * 1e6),
                      system_us=round(u.ru_stime * 1e6), rss_kib=u.ru_maxrss,
                      in_blocks=u.ru_inblock, out_blocks=u.ru_oublock,
                      voluntary=u.ru_nvcsw, involuntary=u.ru_nivcsw,
                      output_bytes=target.stat().st_size, digest=fingerprint(data))


def reduce_ab(table):
    lock = dict(choices={}, runs={}, image=None)
    for start in STARTS:
        e, h = (table[start][r] for r in "EH")
        check(e["gepa"] == h["gepa"] and e["start"] == h["start"] == start)
        check(e["rule"] == "E" and h["rule"] == "H")
        if lock["image"] is None:
            lock["image"] = e["gepa"]
        check(lock["image"] == h["gepa"])
        choices = {rule: {} for rule in "EH"}
        check(e["years"].keys() == h["years"].keys())
        for y in e["years"]:
            for rule in "EH":
                choices[rule][y] = table[start][rule]["years"][y].pop("choice")
            check(e["years"][y] == h["years"][y])
            z = h["years"][y]["evidence"]
            check(choices["E"][y] == z["external"])
            check(choices["H"][y] == min(z["accepted"], key=lambda n: sum(z["panel"][n])))
        lock["runs"][start] = e["years"]
        lock["choices"][start] = choices
    return lock


def suite(phase, root, source, timing):
    check(sys.platform.startswith("linux") and phase in ("ab", "c"))
    core = max(os.sched_getaffinity(0))
    os.sched_setaffinity(0, {core})
    check(os.sched_getaffinity(0) == {core})
    for k in ("OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "OMP_NUM_THREADS"):
        check(os.environ.get(k) == "1")
    here = str(Path(__file__).with_name("fremont_daily.py"))
    table, meters = {}, []
    with tempfile.TemporaryDirectory() as directory:
        for i in range(4):
            for j, start in enumerate(STARTS):
                order = "EH" if (i + j) % 2 == 0 else "HE"
                for rule in order:
                    cmd = [sys.executable, "-B", here, phase, root, source, rule, start]
                    out, bill = once(cmd, Path(directory) / str(len(meters)))
                    check(table.setdefault(start, {}).setdefault(rule, out) == out)
                    meters.append(dict(trial=i, order=order, start=start, rule=rule, **bill))
    answer = reduce_ab(table) if phase == "ab" else table
    with Path(timing).open("xb") as sink:
        sink.write(wire(dict(phase=phase, core=core, python=sys.version.split()[0],
                             digest=fingerprint(answer), meters=meters)))
    return answer


if __name__ == "__main__":
    sys.stdout.buffer.write(wire(suite(*sys.argv[1:])))
