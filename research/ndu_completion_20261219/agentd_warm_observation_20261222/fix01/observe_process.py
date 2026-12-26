"""Two finite /proc observations; never an assertion that the whole host has no writer."""
import errno
import os
import time
import observe_io as io


def within(path, root):
    value = path[:-10] if path.endswith(" (deleted)") else path
    return value == root or value.startswith(root + "/")


def identity(pid):
    raw = io.proc_read("/proc/" + str(pid) + "/stat", io.LIMITS["proc_stat_bytes"])
    end = raw.rfind(b")")
    io.need(end > 0 and raw[:raw.find(b" ")] == str(pid).encode(), "proc_stat_PID")
    fields = raw[end + 2:].split()
    io.need(len(fields) >= 20, "proc_stat_fields")
    return {"pid": pid, "state": fields[0].decode("ascii"),
            "ppid": int(fields[1]), "pgrp": int(fields[2]), "session": int(fields[3]),
            "starttime_ticks": int(fields[19])}


def proc_link(pid, relative):
    with io.parent("/proc/" + str(pid) + "/" + relative) as (fd, name):
        return io.link(name, fd)


def gap(pid, phase, exc):
    return {"pid": pid, "phase": phase, "type": type(exc).__name__,
            "errno": getattr(exc, "errno", None)}


def names(path, cap):
    with io.directory(path) as (fd, _):
        io.charge("metadata_calls")
        io.charge("opens")  # reserve scandir(fd) directory-handle duplication
        stream = os.scandir(fd)
        rows = []
        try:
            for item in stream:
                io.tick()
                if item.name.isascii() and item.name.isdecimal():
                    rows.append(item.name)
                    io.need(len(rows) <= cap, "bounded_numeric_proc_entries:" + path)
        finally:
            try:
                stream.close()
            except BaseException as exc:
                io.CLEANUP.append(io.error(exc))
    return sorted(rows, key=int)


def sample(root, state):
    state.update(complete=False, start_ns=time.monotonic_ns(), discovery_gaps=[],
                 matched={}, unknown_matched=[], possible_writer_handles=[],
                 matched_live=[], matched_zombies=[], fd_links_attempted=0,
                 historical_PID=None, historical_PGID=None, historical_cgroup=None,
                 cgroup_lookup_performed=False, no_global_writer_proof=True)
    table, seeds = {}, set()
    own = identity(os.getpid())
    state["excluded_probe"] = {"pid": own["pid"], "starttime_ticks": own["starttime_ticks"]}
    pids = names("/proc", io.LIMITS["PIDs_per_sample"])
    state["numeric_PIDs_enumerated"] = len(pids)
    for text in pids:
        io.tick()
        pid = int(text)
        try:
            row = identity(pid)
        except OSError as exc:
            state["discovery_gaps"].append(gap(pid, "stat", exc))
            continue
        table[pid] = row
        if pid == own["pid"] and row["starttime_ticks"] == own["starttime_ticks"]:
            continue
        try:
            cwd = proc_link(pid, "cwd")
        except OSError as exc:
            state["discovery_gaps"].append(gap(pid, "cwd", exc))
