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
            continue
        if within(cwd, root):
            row["task_cwd"] = cwd
            seeds.add(pid)
    # PGIDs originate only in this sample's path-matched processes, not the old receipt.
    groups = {table[pid]["pgrp"] for pid in seeds}
    selected = {pid for pid, row in table.items() if pid in seeds or row["pgrp"] in groups}
    children = {}
    for pid, row in table.items():
        children.setdefault(row["ppid"], []).append(pid)
    queue = list(selected)
    while queue:
        io.tick()
        pid = queue.pop()
        for child in children.get(pid, ()):
            if child not in selected:
                selected.add(child)
                queue.append(child)
        io.need(len(selected) <= io.LIMITS["matched_PIDs"], "matched_process_cap")
    selected.discard(own["pid"])
    state["path_seeds"] = sorted(seeds)
    state["observed_current_groups"] = sorted(groups)
    for pid in sorted(selected):
        row = dict(table[pid])
        row.update(details_complete=False, task_fd_links=[], task_mappings=[],
                   other_fd_links=0, cgroup_text=None)
        state["matched"][str(pid)] = row
        try:
            current = identity(pid)
            io.need(current["starttime_ticks"] == row["starttime_ticks"],
                    "matched_PID_reused")
            row["current_identity"] = current
            if current["state"] == "Z":
                state["matched_zombies"].append(pid)
            else:
                state["matched_live"].append(pid)
            row["cgroup_text"] = io.proc_read("/proc/" + str(pid) + "/cgroup", 4096).decode("utf-8")
            fd_names = names("/proc/" + str(pid) + "/fd", io.LIMITS["fd_links_per_sample"])
            for item in fd_names:
                io.tick()
                state["fd_links_attempted"] += 1
                io.need(state["fd_links_attempted"] <= io.LIMITS["fd_links_per_sample"],
                        "all_matched_fd_link_cap")
                target = proc_link(pid, "fd/" + item)
                if not within(target, root):
                    row["other_fd_links"] += 1
                    continue
                raw = io.proc_read("/proc/" + str(pid) + "/fdinfo/" + item,
                                   io.LIMITS["proc_fdinfo_bytes"]).decode("ascii")
                flags = [line.split(":", 1)[1].strip() for line in raw.splitlines()
                         if line.startswith("flags:")]
                io.need(len(flags) == 1, "single_fdinfo_flags")
                mode = int(flags[0], 8) & os.O_ACCMODE
                item_row = {"fd": int(item), "target": target, "access_mode": mode,
                            "possible_write_access": mode in (os.O_WRONLY, os.O_RDWR)}
                row["task_fd_links"].append(item_row)
                if item_row["possible_write_access"]:
                    state["possible_writer_handles"].append({"pid": pid, **item_row})
            maps = io.proc_read("/proc/" + str(pid) + "/maps",
                                io.LIMITS["proc_maps_bytes"]).decode("utf-8")
            for line in maps.splitlines():
                fields = line.split(None, 5)
                if len(fields) != 6 or not within(fields[5], root):
                    continue
                io.need(len(fields[1]) == 4, "maps_permissions")
                item_row = {"range": fields[0], "permissions": fields[1],
                            "offset": fields[2], "device": fields[3], "inode": fields[4],
                            "path": fields[5],
                            "possible_shared_write": fields[1][1] == "w" and fields[1][3] == "s"}
                row["task_mappings"].append(item_row)
                if item_row["possible_shared_write"]:
                    state["possible_writer_handles"].append({"pid": pid, "mapping": item_row})
            after = identity(pid)
            io.need(after["starttime_ticks"] == row["starttime_ticks"] and
                    all(after[k] == current[k] for k in ("ppid", "pgrp", "session")),
                    "matched_identity_changed")
            row.update(details_complete=True, after_identity=after)
        except (OSError, ValueError, UnicodeError) as exc:
            row["detail_error"] = gap(pid, "selected_details", exc)
            state["unknown_matched"].append(row["detail_error"])
    state.update(complete=True, end_ns=time.monotonic_ns(),
                 bounded_scope_clear=(not state["matched_live"] and
                                      not state["unknown_matched"] and
                                      not state["possible_writer_handles"]),
                 scope_limits=[
                     "Unrelated cwd/group and newly created processes may remain outside the sample.",
                     "An inaccessible PID has unresolved relevance; it is not evidence of safety.",
                     "Read-only handles, stable paths and absent units do not prevent a future write.",
                     "No argv, environ, process memory, credential file or referenced fd content is read.",
                 ])
    return state
