"""Original R3 identity with separately reviewed cleanup-only failure extension E."""
import os
from pathlib import Path
import re
import signal
import stat
import time

C=None
WORK=None
STATE={}
PIDFD=None
CGFD=None
STOP_ATTEMPTED=False
PROPERTIES = (
    "Id", "LoadState", "Description", "ActiveState", "SubState", "InvocationID",
    "MainPID", "ExecMainPID", "Result", "ExecMainCode", "ExecMainStatus",
    "ControlGroup", "RemainAfterExit", "KillMode", "OOMPolicy",
    "MemoryMax", "MemorySwapMax", "TasksMax", "CPUQuotaPerSecUSec",
    "CPUQuotaPeriodUSec", "RuntimeMaxUSec", "TimeoutStopUSec",
    "MemoryPeak", "CPUUsageNSec", "TasksCurrent")

def tool(name):
    row = STATE["tools"][name]
    C.need(C.pin(C.read(row["path"], 64 << 20)) ==
           {"bytes": row["bytes"], "sha256": row["sha256"]},
           "actual control-tool identity: " + name)
    return row["path"]

def command(argv, label, seconds=3, cap=8192):
    return C.run_control(argv, WORK / "control/commands", label, seconds,
                         env=STATE["environment"], cwd=WORK, cap=cap)

def show(label):
    result, stdout, stderr = command(
        [tool("systemctl"), "--no-pager", "--all", "show", STATE["unit"] + ".service",
         "--property=" + ",".join(PROPERTIES)], label)
    C.need(result["exit_code"] == 0 and stderr == b"", "complete original systemd observation")
    value = {}
    for line in stdout.decode("utf-8").splitlines():
        key, sep, data = line.partition("=")
        C.need(sep and key in PROPERTIES and key not in value, "exact systemd property")
        value[key] = data
    C.need(set(value) == set(PROPERTIES), "all selected systemd properties returned")
    STATE.setdefault("systemd_observations", []).append({
        "label": label, "stdout_text": stdout.decode("utf-8"),
        "stderr_text": stderr.decode("utf-8"), "terminal": result, "properties": value})
    return value

def usec(value):
    if value.isdecimal():
        return int(value)
    text = value.replace(" ", "")
    units = {"us": 1, "ms": 1000, "s": 1000000, "min": 60000000,
             "h": 3600000000, "d": 86400000000}
    pieces = re.findall(r"([0-9]+)(min|us|ms|s|h|d)", text)
    C.need("".join(n + u for n, u in pieces) == text and pieces,
           "finite observed systemd duration")
    return sum(int(n) * units[u] for n, u in pieces)

def original_failed_terminal(value, before):
    """Identify a retained failure for cleanup; never a qualification result."""
    status = value["ExecMainStatus"]
    if not (type(before) is dict and before["MainPID"].isascii() and
            before["MainPID"].isdecimal() and int(before["MainPID"]) > 0 and
            type(status) is str and status.isascii() and status.isdecimal()):
        return False
    code, number, result = value["ExecMainCode"], int(status), value["Result"]
    nonzero_exit = code == "1" and 1 <= number <= 255
    killed = code == "2" and 1 <= number <= 64
    dumped = code == "3" and 1 <= number <= 64
    known_failure = ((result == "exit-code" and nonzero_exit) or
                     (result == "signal" and killed) or
                     (result == "core-dump" and dumped) or
                     (result in ("timeout", "watchdog", "oom-kill") and
                      (nonzero_exit or killed or dumped)))
    return (value["LoadState"] == "loaded" and value["RemainAfterExit"] == "yes" and
            value["MainPID"] == "0" and value["ExecMainPID"] == before["MainPID"] and
            value["ActiveState"] == "failed" and value["SubState"] == "failed" and
            known_failure)


def identity(value, permit_empty=False, label="identity", cleanup_failed=False):
    C.need(value["Id"] == STATE["unit"] + ".service" and
           value["Description"] == STATE["description"],
           "only the original named service may be observed or stopped")
    invocation = value["InvocationID"]
    C.need(len(invocation) == 32 and
           all(x in "0123456789abcdef" for x in invocation), "actual invocation identity")
    if STATE.get("invocation") is None:
        STATE["invocation"] = invocation
    C.need(invocation == STATE["invocation"], "original retained invocation did not change")
    if value["ControlGroup"]:
        C.need(value["ControlGroup"] == STATE["cgroup"], "original nonempty cgroup path")
        return
    before = STATE.get("unit_before")
    C.need(permit_empty is True and STATE.get("main_pidfd_exited") is True and
           type(before) is dict and before["MainPID"].isdecimal() and
           int(before["MainPID"]) > 0 and before["ControlGroup"] == STATE["cgroup"],
           "empty cgroup property requires the bound original terminal")
    successful_terminal = (value["LoadState"] == "loaded" and value["RemainAfterExit"] == "yes" and
           value["MainPID"] == "0" and value["ExecMainPID"] == before["MainPID"] and
           value["ActiveState"] == "active" and value["SubState"] == "exited" and
           value["Result"] == "success" and value["ExecMainCode"] == "1" and
           value["ExecMainStatus"] == "0")
    failed_cleanup = cleanup_failed is True and original_failed_terminal(value, before)
    C.need(successful_terminal or failed_cleanup,
           "original retained successful terminal or explicitly authorized failure cleanup")
    if failed_cleanup:
        STATE["failed_terminal_cleanup_identity"] = dict(value)
    observation = group_events(label + ".empty_control_group")
    C.need(observation["original_group_empty"] is True,
           "empty property is not evidence of an empty original group")

def group_root():
    return Path("/sys/fs/cgroup") / STATE["cgroup"].lstrip("/")

def directory_info(value):
    return {"device": value.st_dev, "inode": value.st_ino,
            "type": stat.S_IFMT(value.st_mode), "links": value.st_nlink}

def directory_key(value):
    return value["device"], value["inode"], value["type"]

def capture_original_cgroup():
    global CGFD
    C.need(CGFD is None and "cgroup_capture" not in STATE, "one original cgroup descriptor")
    root = group_root()
    before = directory_info(root.lstat())
    C.need(before["type"] == stat.S_IFDIR, "original cgroup is a real directory")
    CGFD = os.open(root, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW | os.O_CLOEXEC)
    held = directory_info(os.fstat(CGFD))
    after = directory_info(root.lstat())
    link = os.readlink("/proc/self/fd/" + str(CGFD))
    C.need(directory_key(before) == directory_key(held) == directory_key(after) and
           link == str(root), "captured original directory and kernel fd path")
    STATE["cgroup_capture"] = {"original_path": STATE["cgroup"], "filesystem_path": str(root),
                               "directory": held, "fd_link": link,
                               "captured_while_original_running": True}

def group_events(label):
    capture = STATE.get("cgroup_capture")
    C.need(CGFD is not None and type(capture) is dict, "held original cgroup required")
    root = group_root()
    record = {"label": label, "status": "unknown", "original_path": STATE["cgroup"],
              "filesystem_path": str(root), "captured_directory": dict(capture["directory"])}
    STATE.setdefault("cgroup_observations", []).append(record)
    try:
        before = directory_info(os.fstat(CGFD))
        link_before = os.readlink("/proc/self/fd/" + str(CGFD))
        record["descriptor_before"], record["fd_link_before"] = before, link_before
        C.need(directory_key(before) == directory_key(capture["directory"]) and
               before["type"] == stat.S_IFDIR, "held original directory identity")
        try:
            path_before = directory_info(root.lstat())
        except FileNotFoundError:
            path_before = None
        record["path_before"] = path_before
        if path_before is None:
            C.need(link_before == str(root) + " (deleted)",
                   "absent path must be the removed held original directory, not a rename")
            after = directory_info(os.fstat(CGFD))
            link_after = os.readlink("/proc/self/fd/" + str(CGFD))
            try:
                path_after = directory_info(root.lstat())
            except FileNotFoundError:
                path_after = None
            record.update(descriptor_after=after, fd_link_after=link_after, path_after=path_after)
            C.need(path_after is None and
                   directory_key(after) == directory_key(capture["directory"]) and
                   link_after == str(root) + " (deleted)",
                   "original directory removed; no replacement at its name")
            record.update(mode="removed_held_original", original_group_empty=True)
        else:
            C.need(directory_key(path_before) == directory_key(capture["directory"]) and
                   link_before == str(root), "no original path replacement or rename")
            event_path_before = os.stat("cgroup.events", dir_fd=CGFD, follow_symlinks=False)
            C.need(stat.S_ISREG(event_path_before.st_mode), "regular original event path")
            event_fd = os.open("cgroup.events", os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC | os.O_NONBLOCK,
                               dir_fd=CGFD)
            with os.fdopen(event_fd, "rb") as stream:
                event_before = os.fstat(stream.fileno())
                C.need(stat.S_ISREG(event_before.st_mode), "regular original cgroup.events")
                raw = stream.read(4097)
                C.need(len(raw) <= 4096 and stream.read(1) == b"", "bounded complete group events")
                event_after = os.fstat(stream.fileno())
            event_key = lambda s: (s.st_dev, s.st_ino, stat.S_IFMT(s.st_mode), s.st_size,
                                   s.st_mtime_ns, s.st_ctime_ns)
            event_path_after = os.stat("cgroup.events", dir_fd=CGFD, follow_symlinks=False)
            record["event_path_before"] = list(event_key(event_path_before))
            record["event_path_after"] = list(event_key(event_path_after))
            record["event_file_before"] = list(event_key(event_before))
            record["event_file_after"] = list(event_key(event_after))
            record["raw"] = raw.decode("ascii")
            C.need(event_key(event_path_before) == event_key(event_before) ==
                   event_key(event_after) == event_key(event_path_after), "unchanged event file and path identity")
            values = {}
            for line in record["raw"].splitlines():
                fields = line.split()
                C.need(len(fields) == 2 and fields[0] not in values and
                       fields[1].isascii() and fields[1].isdecimal(), "complete unique group event")
                values[fields[0]] = fields[1]
            C.need(values.get("populated") in ("0", "1"), "actual original group population")
            record["values"] = values
            after = directory_info(os.fstat(CGFD))
            path_after = directory_info(root.lstat())
            link_after = os.readlink("/proc/self/fd/" + str(CGFD))
            record.update(descriptor_after=after, path_after=path_after, fd_link_after=link_after)
            C.need(directory_key(after) == directory_key(path_after) ==
                   directory_key(capture["directory"]) and link_after == str(root),
                   "original directory still bound after population read")
            record.update(mode="observed_held_original", original_group_empty=values["populated"] == "0")
        record["status"] = "observed"
        return record
    except BaseException as exc:
        record["error"] = {"type": type(exc).__name__, "message": str(exc),
                           "errno": getattr(exc, "errno", None)}
        raise

def group_limits():
    root = Path("/sys/fs/cgroup") / STATE["cgroup"].lstrip("/")
    return {name: C.read_kernel(root / name, 4096).decode("ascii").strip()
            for name in ("memory.max", "memory.swap.max", "pids.max", "cpu.max")}

def stop_original():
    global STOP_ATTEMPTED
    if STOP_ATTEMPTED:
        return
    STOP_ATTEMPTED = True
    latest = show("pre_stop_identity")
    identity(latest, permit_empty=STATE.get("main_pidfd_exited") is True,
             label="pre_stop_identity", cleanup_failed=True)
    STATE["unit_before_stop"] = latest
    retained = STATE.get("unit_after_main")
    if retained is not None:
        for key in ("Id", "Description", "InvocationID", "ExecMainPID", "ExecMainCode",
                    "ExecMainStatus", "MainPID", "ActiveState", "SubState",
                    "Result", "RemainAfterExit", "LoadState"):
            C.need(latest[key] == retained[key], "original terminal remained stable before stop")
    result, _, _ = command([tool("sudo"), "-n", "--", tool("systemctl"),
                            "stop", STATE["unit"] + ".service"],
                           "stop_original_service", seconds=8)
    STATE["stop_returncode"] = result["exit_code"]
    C.need(result["exit_code"] == 0, "original service stop receipt")
    after = show("after_stop_identity")
    STATE["unit_after_stop"] = after
    retained_failed = (STATE.get("main_pidfd_exited") is True and
                       original_failed_terminal(latest, STATE.get("unit_before")) and
                       original_failed_terminal(after, STATE.get("unit_before")) and
                       all(after[key] == latest[key] for key in
                           ("Id", "Description", "InvocationID", "ExecMainPID", "ExecMainCode",
                            "ExecMainStatus", "MainPID", "ActiveState", "SubState",
                            "Result", "RemainAfterExit", "LoadState")))
    C.need(after["Id"] == STATE["unit"] + ".service" and after["MainPID"] == "0" and
           (after["ActiveState"] == "inactive" or retained_failed),
           "original service stopped or same retained failed terminal after bounded stop")
    STATE["stop_terminal_class"] = "retained_failure" if retained_failed else "inactive"
    # A successfully stopped transient unit may be collected by systemd.
    # If retained, it must still be this original invocation, never another.
    C.need(after["InvocationID"] in ("", STATE["invocation"]) and
           after["LoadState"] in ("loaded", "not-found"), "no replacement invocation")
    events = group_events("after_stop")
    STATE["cgroup_after_stop"] = events
    C.need(events["original_group_empty"] is True, "original captured cgroup empty or removed")
    STATE["cgroup_observed_empty"] = True
    STATE["systemd_scope_closed"] = True
