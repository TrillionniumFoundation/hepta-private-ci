"""The one prospective start probe precedes all input/asset admission.

Only this fixed standard-library measurement bootstrap runs before the probe.
It grants no authority: later admission must bind both original process identities.
"""
import os
import time


def _read(path):
    with open(path, encoding="utf-8") as stream:
        return stream.read()


def _process(pid, boot):
    raw = _read(f"/proc/{pid}/stat")
    end = raw.rfind(")")
    if end < 0:
        raise RuntimeError("original proc stat")
    fields = raw[end + 2:].split()
    if len(fields) <= 19 or int(raw.split("(", 1)[0]) != pid:
        raise RuntimeError("original process identity")
    return {"pid": pid, "parent_pid": int(fields[1]),
            "identity": {"kind": "proc_start_ticks", "value": boot + ":" + fields[19]}}


def capture():
    info = time.get_clock_info("monotonic")
    if not (info.monotonic and not info.adjustable
            and info.implementation == "clock_gettime(CLOCK_MONOTONIC)"):
        raise RuntimeError("original CLOCK_MONOTONIC probe")
    rows = [r[3:] for r in _read("/proc/self/cgroup").splitlines() if r.startswith("0::")]
    if len(rows) != 1 or not rows[0].startswith("/") or ".." in rows[0].split("/"):
        raise RuntimeError("one original unified cgroup")
    group = "/sys/fs/cgroup" + rows[0]
    boot = _read("/proc/sys/kernel/random/boot_id").strip()
    controller = _process(os.getpid(), boot)
    supervisor = _process(os.getppid(), boot)
    namespace = os.readlink("/proc/self/ns/time")
    if os.readlink(f"/proc/{os.getppid()}/ns/time") != namespace:
        raise RuntimeError("same original clock namespace")
    pids = sorted(int(v) for v in _read(group + "/cgroup.procs").split())
    quota = _read(group + "/cpu.max").split()
    memory = _read(group + "/memory.max").strip()
    cpu = dict(line.split() for line in _read(group + "/cpu.stat").splitlines())
    # The CPU counter is sampled before the wall origin, as in runtime_measure.
    # Its exact sample ordering is retained; no simultaneous probe is asserted.
    cpu_ns = int(cpu["usage_usec"]) * 1000
    observed = time.monotonic_ns()
    return {"schema": "hepta.learn.har.a4-prospective-origin.b1",
            "monotonic_ns": observed, "unix_ns": time.time_ns(),
            "clock_id": "CLOCK_MONOTONIC|" + boot + "|" + namespace,
            "boot_id": boot, "time_namespace": namespace, "cgroup": group,
            "controller": controller, "supervisor": supervisor, "pids": pids,
            "cpu_usage_ns": cpu_ns, "cpu_resolution_ns": 1000,
            "cpu_counter_sampled_before_wall_origin": True,
            "cpu_max": quota, "memory_max": memory,
            "source_input_verification_started": False,
            "scientific_modules_loaded": False,
            "all_prior_history_costs_measured_here": False}
