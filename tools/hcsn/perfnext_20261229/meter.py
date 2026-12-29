"""Linux-only process CPU breakdown. Always retain the original cgroup counters."""
from collections import Counter
import ctypes
import os
from pathlib import Path
import resource
import time

_get_clock = ctypes.CDLL(None).clock_getcpuclockid
_get_clock.argtypes = (ctypes.c_int, ctypes.POINTER(ctypes.c_int))
_get_clock.restype = ctypes.c_int


def cpu_ns(pid):
    clock = ctypes.c_int()
    rc = _get_clock(pid, ctypes.byref(clock))
    if rc:
        raise OSError(rc, os.strerror(rc))
    return time.clock_gettime_ns(clock.value)


def count_tasks(pids, parent, proc="/proc"):
    names = Counter()
    for pid in pids:
        with os.scandir(f"{proc}/{pid}/task") as threads:
            for thread in threads:
                try:
                    with open(thread.path + "/comm", "rb", buffering=0) as stream:
                        name = stream.read().decode("utf-8")
                except FileNotFoundError:
                    continue
                names[name.strip().partition("-")[0]] += 1
    for tag in ("pids.current", "pids.peak", "pids.events"):
        names[tag] = (parent / tag).read_text().strip()
    return dict(names)


def snapshot():
    waited = resource.getrusage(resource.RUSAGE_CHILDREN)
    return [time.process_time_ns(), round(1e6 * (waited.ru_utime + waited.ru_stime))]


def inspect(peer, jobs, stage):
    from sample_peer_profile import scope, wire
    start = time.process_time_ns()
    pids = [j.proc.pid for j in jobs]
    counts = count_tasks(pids, scope())
    live = [cpu_ns(pid) for pid in pids]
    with (peer.root / ("profile." + stage)).open("xb") as f:
        f.write(wire(counts))
    peer.phases[stage] = [live, time.process_time_ns() - start]


def measure(begin, pre_template, post_template, end, phases, lanes, mode):
    samples = [begin, pre_template, post_template, end]
    if any(type(x) is not int or x < 0 for item in samples for x in item):
        raise ValueError("counter")
    for seq in zip(*samples, strict=True):
        if list(seq) != sorted(seq):
            raise ValueError("nonmonotone")
    if len(begin) != 2 or begin[1] != pre_template[1] or end[1] <= post_template[1]:
        raise ValueError("child accounting")
    if (post_template[1] > pre_template[1]) != (mode == "T"):
        raise ValueError("builder accounting")
    if set(phases) != {"B", "B2", "C"}:
        raise ValueError("missing stage")
    costs, totals = [], []
    previous = [0] * lanes
    for stage in ("B", "B2", "C"):
        values, cost = phases[stage]
        if len(values) != lanes or type(cost) is not int or cost <= 0:
            raise ValueError("sample count")
        if any(type(x) is not int or x < a or x <= 0 for x, a in zip(values, previous, strict=True)):
            raise ValueError("process CPU")
        previous = values
        totals.append(sum(values))
        costs.append(cost)
    return dict(driver_ns=end[0] - begin[0], collected_lane_us=end[1] - post_template[1],
                builder_process_us=post_template[1] - pre_template[1],
                live_B_ns=totals[0], live_B2_ns=totals[1], live_C_ns=totals[2],
                inspection_ns=sum(costs))


def verify(report, lanes, mode, user_ticks, hz, cgroup_us):
    stats = measure(*report["readings"], report["phases"], lanes, mode)
    if type(hz) is not int or hz <= 0 or report.get("hz") != hz:
        raise ValueError("tick scale")
    # Signed residuals. Live clock_gettime and wait accounting are different
    # kernel interfaces, so neither quantity is a strict execution-time bound.
    return dict(stats,
                worker_vs_ticks_us=stats["collected_lane_us"] - user_ticks * 1_000_000 / hz,
                cgroup_vs_driver_wait_us=cgroup_us - stats["driver_ns"] / 1000
                    - stats["builder_process_us"] - stats["collected_lane_us"])
