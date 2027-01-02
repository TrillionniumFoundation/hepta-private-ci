"""One Actions native service, then the independent saved-byte reader.

No native retry exists. RemainAfterExit retains the original invocation until
its terminal status is observed. pidfd tracks the actual service leader; the
service cgroup owns descendants, including the fresh native-child session.
"""
import hashlib
import json
import os
from pathlib import Path
import re
import signal
import sys
import time
import traceback

START = time.monotonic()
C = None
WORK = None
STATE = {}
PIDFD = None
STOP_ATTEMPTED = False
PROPERTIES = (
    "Id", "LoadState", "Description", "ActiveState", "SubState", "InvocationID",
    "MainPID", "ExecMainPID", "Result", "ExecMainCode", "ExecMainStatus",
    "ControlGroup", "RemainAfterExit", "KillMode", "OOMPolicy",
    "MemoryMax", "MemorySwapMax", "TasksMax", "CPUQuotaPerSecUSec",
    "CPUQuotaPeriodUSec", "RuntimeMaxUSec", "TimeoutStopUSec",
    "MemoryPeak", "CPUUsageNSec", "TasksCurrent")


def bootstrap():
    capsule = Path(sys.argv[1]).resolve()
    raw = (capsule / "CAPSULE_MANIFEST_R1.json").read_bytes()
    if len(raw) > 1 << 20 or hashlib.sha256(raw).hexdigest() != sys.argv[2]:
        raise ValueError("reviewed capsule manifest")
    manifest = json.loads(raw)
    common = (capsule / "ci/ci_common.py").read_bytes()
    wanted = manifest["files"]["ci/ci_common.py"]
    if len(common) != wanted["bytes"] or hashlib.sha256(common).hexdigest() != wanted["sha256"]:
        raise ValueError("control helper before import")
    sys.path.insert(0, str(capsule / "ci"))
    import ci_common
    return capsule, ci_common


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


def identity(value):
    C.need(value["Id"] == STATE["unit"] + ".service" and
           value["Description"] == STATE["description"] and
           value["ControlGroup"] == STATE["cgroup"],
           "only the original named service may be observed or stopped")
    invocation = value["InvocationID"]
    C.need(len(invocation) == 32 and
           all(x in "0123456789abcdef" for x in invocation), "actual invocation identity")
    if STATE.get("invocation") is None:
        STATE["invocation"] = invocation
    C.need(invocation == STATE["invocation"], "original retained invocation did not change")


def group_events():
    path = Path("/sys/fs/cgroup") / STATE["cgroup"].lstrip("/") / "cgroup.events"
    raw = C.read_kernel(path, 4096).decode("ascii")
    value = {}
    for line in raw.splitlines():
        key, item = line.split()
        C.need(key not in value, "unique cgroup event")
        value[key] = item
    C.need(value.get("populated") in ("0", "1"), "actual cgroup population")
    return {"raw": raw, "values": value}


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
    identity(latest)
    STATE["unit_before_stop"] = latest
    result, _, _ = command([tool("sudo"), "-n", "--", tool("systemctl"),
                            "stop", STATE["unit"] + ".service"],
                           "stop_original_service", seconds=8)
    STATE["stop_returncode"] = result["exit_code"]
    C.need(result["exit_code"] == 0, "original service stop receipt")
    after = show("after_stop_identity")
    STATE["unit_after_stop"] = after
    C.need(after["Id"] == STATE["unit"] + ".service" and
           after["ActiveState"] == "inactive" and after["MainPID"] == "0",
           "original service inactive after bounded stop")
    # A successfully stopped transient unit may be collected by systemd.
    # If retained, it must still be this original invocation, never another.
    C.need(after["InvocationID"] in ("", STATE["invocation"]) and
           after["LoadState"] in ("loaded", "not-found"), "no replacement invocation")
    root = Path("/sys/fs/cgroup") / STATE["cgroup"].lstrip("/")
    try:
        events = group_events()
        STATE["cgroup_after_stop"] = events
        C.need(events["values"]["populated"] == "0", "original cgroup empty")
    except FileNotFoundError:
        C.need(not root.exists(), "only whole original cgroup removal is accepted")
        STATE["cgroup_after_stop"] = {"original_path_absent_after_bound_stop": True}
    STATE["cgroup_observed_empty"] = True
    STATE["systemd_scope_closed"] = True


def run_native(protocol, protocol_pin, binding):
    global PIDFD
    actions = STATE["actions"]
    STATE["unit"] = "hepta-fee-act-r1-" + actions["run_id"] + "-1"
    STATE["description"] = "Hepta ACT R1 " + actions["run_id"] + " " + protocol_pin["sha256"]
    STATE["cgroup"] = "/system.slice/" + STATE["unit"] + ".service"
    absent = show("unit_before_creation")
    STATE["unit_before_creation"] = absent
    C.need(absent["LoadState"] == "not-found" and absent["MainPID"] == "0" and
           absent["InvocationID"] == "", "new unique unit; never resume or rerun an old unit")
    frozen = Path(protocol["frozen_root"])
    native_argv = [protocol["timeout"]["path"], "--signal=TERM", "--kill-after=5s", "280s",
                   binding["environment_python_path"], "-I", "-S", "-B",
                   str(frozen / "source/run_native_once.py"), str(frozen),
                   protocol_pin["sha256"]]
    execution = {"schema": "fee-act.actions-native-process-request.r1",
                 "operation_key": protocol["operation_key"], "protocol": protocol_pin,
                 "native_argv": native_argv, "cwd": str(WORK),
                 "actions": actions, "environment": STATE["environment"],
                 "automatic_retries": 0}
    STATE["execution_request"] = execution
    STATE["execution_request_pin"] = C.save(
        WORK / "control/ORIGINAL_NATIVE_REQUEST_R1.private.json", execution)
    STATE["execution_request_original_text"] = C.read(
        WORK / "control/ORIGINAL_NATIVE_REQUEST_R1.private.json").decode("ascii")
    for name in ("NATIVE_STDOUT.txt", "NATIVE_STDERR.txt"):
        C.write_new(WORK / "control" / name, b"")
    properties = {
        "Description": STATE["description"], "RemainAfterExit": "yes",
        "MemoryMax": "2147483648", "MemorySwapMax": "0", "TasksMax": "64",
        "CPUQuota": "200%", "CPUQuotaPeriodSec": "100ms",
        "RuntimeMaxSec": "280", "TimeoutStopSec": "5",
        "KillMode": "control-group", "OOMPolicy": "stop",
        "StandardOutput": "append:" + str(WORK / "control/NATIVE_STDOUT.txt"),
        "StandardError": "append:" + str(WORK / "control/NATIVE_STDERR.txt")}
    service_argv = [tool("sudo"), "-n", "--", tool("systemd-run"), "--quiet",
                    "--service-type=exec", "--unit=" + STATE["unit"],
                    "--uid=" + str(os.getuid()), "--gid=" + str(os.getgid()),
                    "--working-directory=" + str(WORK)]
    for key, value in properties.items():
        service_argv.append("--property=" + key + "=" + value)
    service_argv.extend(["--", tool("env"), "-i"])
    service_argv.extend(key + "=" + value for key, value in sorted(STATE["environment"].items()))
    service_argv.extend(native_argv)
    STATE["service_start_argv"] = service_argv
    STATE["service_properties"] = properties
    C.save(WORK / "control/SERVICE_DISPATCH_INTENT_R1.private.json",
           {"actions": actions, "argv": service_argv, "original_request": execution,
            "unit_absent_observation": absent, "automatic_retries": 0})
    STATE["service_start_attempted"] = True
    started = time.monotonic()
    try:
        result, _, _ = command(service_argv, "start_original_service", seconds=8, cap=65536)
        STATE["service_start_result"] = result
        C.need(result["exit_code"] == 0, "original service start receipt")
        before = show("original_running_identity")
        identity(before)
        STATE["unit_before"] = before
        C.need(before["MainPID"].isdecimal() and int(before["MainPID"]) > 0 and
               before["ActiveState"] == "active" and before["SubState"] == "running",
               "observe actual service leader before terminal")
        PIDFD = os.pidfd_open(int(before["MainPID"]), 0)
        fdinfo = C.read_kernel("/proc/self/fdinfo/" + str(PIDFD), 4096).decode("ascii")
        STATE["pidfd_fdinfo_before"] = fdinfo
        pid_line = next((line.split(":", 1)[1].strip()
                         for line in fdinfo.splitlines() if line.startswith("Pid:")), None)
        C.need(pid_line == before["MainPID"], "pidfd binds original unreaped kernel task")
        process_group = C.read_kernel(
            "/proc/" + before["MainPID"] + "/cgroup", 4096).decode("ascii")
        STATE["native_process_cgroup"] = process_group
        C.need(process_group.splitlines() == ["0::" + STATE["cgroup"]],
               "actual leader belongs to original unified cgroup")
        C.need(before["RemainAfterExit"] == "yes" and before["KillMode"] == "control-group" and
               before["OOMPolicy"] == "stop" and before["MemoryMax"] == "2147483648" and
               before["MemorySwapMax"] == "0" and before["TasksMax"] == "64" and
               usec(before["RuntimeMaxUSec"]) == 280000000 and
               usec(before["TimeoutStopUSec"]) == 5000000 and
               usec(before["CPUQuotaPerSecUSec"]) == 2000000 and
               usec(before["CPUQuotaPeriodUSec"]) == 100000, "observed service limits")
        STATE["cgroup_limits"] = group_limits()
        C.need(STATE["cgroup_limits"] ==
               {"memory.max": "2147483648", "memory.swap.max": "0",
                "pids.max": "64", "cpu.max": "200000 100000"}, "actual kernel limits")
        while not C.pidfd_ready(PIDFD):
            C.need(time.monotonic() - started < 290, "original service observation bound")
            for name in ("NATIVE_STDOUT.txt", "NATIVE_STDERR.txt"):
                C.need((WORK / "control" / name).stat().st_size <= 1 << 20,
                       "native parent stream cap")
            time.sleep(.05)
        STATE["main_pidfd_exited"] = True
        settle = time.monotonic()
        after = None
        for ordinal in range(10):
            after = show("original_terminal_" + str(ordinal))
            identity(after)
            if after["MainPID"] == "0":
                break
            C.need(time.monotonic() - settle < 2, "systemd terminal publication deadline")
            time.sleep(.05)
        STATE["unit_after_main"] = after
        STATE["terminal_observation_label"] = "original_terminal_" + str(ordinal)
        C.need(after is not None and after["MainPID"] == "0" and
               after["ExecMainPID"] == before["MainPID"] and
               after["ActiveState"] == "active" and after["SubState"] == "exited" and
               after["ExecMainCode"] == "1" and after["ExecMainStatus"] == "0" and
               after["Result"] == "success", "actual retained original service exit zero")
        STATE["cgroup_before_stop"] = group_events()
        C.need(STATE["cgroup_before_stop"]["values"]["populated"] == "0",
               "no native descendants left after successful main process")
        STATE["native_service_wall_seconds"] = time.monotonic() - started
    finally:
        if STATE.get("service_start_attempted"):
            try:
                if STATE.get("invocation") is None:
                    observation = show("failed_start_reconciliation")
                    identity(observation)
                    STATE["failed_start_identity"] = observation
                stop_original()
            except BaseException as cleanup_error:
                STATE["service_cleanup_error"] = {
                    "type": type(cleanup_error).__name__, "message": str(cleanup_error)}
                C.save(WORK / "control/SERVICE_CLEANUP_FAILURE_R1.json",
                       STATE["service_cleanup_error"])
        if PIDFD is not None:
            os.close(PIDFD)
            PIDFD = None
    C.need(STATE.get("systemd_scope_closed") is True and
           STATE.get("service_cleanup_error") is None, "complete original native scope closure")


def main():
    global C, WORK
    capsule, C = bootstrap()
    C.limits(45, 50, 410)
    manifest_raw, _ = C.verify_capsule(capsule, sys.argv[2])
    actions = C.context()
    WORK = C.work_path(actions)
    C.need(WORK.is_dir(), "existing original preparation")
    control = WORK / "control"
    C.write_new(control / "NATIVE_DISPATCH_LOCK_R1", b"one original native attempt\n")
    binding_raw = C.read(control / "PREEXECUTION_BINDING_R1.private.json")
    binding = C.strict(binding_raw)
    prepared = C.strict(C.read(control / "PREPARATION_CLOSED_R1.json"))
    C.need(prepared["binding"] == C.pin(binding_raw) and binding["actions"] == actions and
           binding["source_manifest"] == C.pin(manifest_raw) and
           binding["native_calls_so_far"] == binding["official_function_calls_so_far"] == 0,
           "original prepared source and zero-call state")
    frozen = WORK / "frozen"
    raw = C.read(frozen / "PROTOCOL_R0.private.json")
    protocol_pin = C.pin(raw)
    C.need(protocol_pin == binding["protocol"], "frozen runtime protocol")
    protocol = C.strict(raw)
    C.need(protocol["actions"] == actions and protocol["execution_cwd"] == str(WORK) and
           protocol["frozen_root"] == str(frozen) and
           protocol["attempt_root"] == str(WORK / "native") and
           protocol["native_process_environment"] == binding["native_process_environment"],
           "same exact dynamic identity")
    env_raw = C.read(frozen / "FROZEN_ENVIRONMENT_R0.private.json", 4 << 20)
    C.need(C.pin(env_raw) == protocol["environment"] == binding["environment"],
           "frozen actual environment bytes")
    environment = C.strict(env_raw)
    binding["environment_python_path"] = environment["observation"]["python"]["path"]
    STATE.update({"schema": "fee-act.actions-original-native-control.r1", "actions": actions,
                  "tools": binding["control_tools"],
                  "environment": binding["native_process_environment"],
                  "protocol": protocol_pin, "invocation": None,
                  "original_preparation": C.pin(binding_raw)})
    try:
        run_native(protocol, protocol_pin, binding)
    except BaseException as exc:
        STATE["native_control_error"] = {"type": type(exc).__name__, "message": str(exc)}
        raise
    finally:
        for prefix in ("STDOUT", "STDERR"):
            path = control / ("NATIVE_" + prefix + ".txt")
            if path.exists():
                text = C.read(path, 1 << 20).decode("utf-8")
                STATE["native_" + prefix.lower() + "_text"] = text
                STATE["native_" + prefix.lower() + "_pin"] = C.pin(text.encode("utf-8"))
        C.save(control / "ORIGINAL_NATIVE_CONTROL_R1.private.json", STATE, 4 << 20)
    final_path = WORK / "native/FINAL.json"
    final_raw = C.read(final_path, 4 << 20)
    final = C.strict(final_raw)
    C.need(C.strict(STATE["native_stdout_text"]) == final and
           STATE["native_stderr_text"] == "" and final["status"] == "passed" and
           final["protocol"] == protocol_pin and
           not (WORK / "native/raw/FAILURE.json").exists(),
           "original full parent streams, FINAL and no failure")
    archive_path = WORK / "native/CLOSED_RAW.zip"
    C.need(C.pin(C.read(archive_path, 66 << 20)) == final["archive"]["archive"],
           "original complete archive identity before independent reader")
    request = {
        "schema": "fee-act.native-actions-saved-review-request.r1",
        "original_control": str(control / "ORIGINAL_NATIVE_CONTROL_R1.private.json"),
        "original_control_pin": C.pin(C.read(control / "ORIGINAL_NATIVE_CONTROL_R1.private.json")),
        "original_final": str(final_path), "original_final_pin": C.pin(final_raw),
        "original_archive": str(archive_path), "original_archive_pin": final["archive"]["archive"],
        "output": str(WORK / "saved_reader")}
    request_path = control / "SAVED_READER_REQUEST_R1.private.json"
    request_pin = C.save(request_path, request)
    reader_argv = [tool("timeout"), "--signal=TERM", "--kill-after=3s", "75s",
                   binding["environment_python_path"], "-I", "-S", "-B",
                   str(frozen / "source/review_saved.py"), str(request_path), request_pin["sha256"]]
    result, stdout, stderr = C.run_control(
        reader_argv, control / "commands", "saved_reader", 80,
        env=STATE["environment"], cwd=WORK, cap=1 << 20)
    C.need(result["exit_code"] == 0 and stderr == b"" and
           not (WORK / "saved_reader/FAILURE.json").exists(), "actual independent reader terminal")
    review_raw = C.read(WORK / "saved_reader/SAVED_REVIEW_RESULT_R1.json", 4 << 20)
    review = C.strict(review_raw)
    closed = C.strict(C.read(WORK / "saved_reader/CLOSED.json"))
    C.need(review["status"] == "passed" and closed["result"] == C.pin(review_raw) and
           C.strict(stdout)["result"] == C.pin(review_raw) and
           review["original_archive"] == final["archive"]["archive"] and
           review["original_native_calls"] == final["actual_native_calls"],
           "all original saved-byte review layers")
    for name, wanted in protocol["files"].items():
        C.need(C.pin(C.read(frozen / name)) == wanted, "immutable frozen sources after reader")
    final_gate = {
        "schema": "fee-act.actions-in-job-closure.r1", "status": "passed_in_job",
        "actions": actions, "source_manifest": C.pin(manifest_raw), "protocol": protocol_pin,
        "original_archive": final["archive"]["archive"], "original_final": C.pin(final_raw),
        "original_control": request["original_control_pin"], "reader_result": C.pin(review_raw),
        "original_native_calls": review["original_native_calls"],
        "requires_external_GitHub_job_success_and_artifact_full_readback": True,
        "R0_raw_custody_lost_and_not_accepted": True, "automatic_retries": 0,
        "control_CPU_seconds": time.process_time(),
        "control_wall_seconds": time.monotonic() - START}
    C.save(control / "IN_JOB_CLOSURE_R1.json", final_gate)
    C.fsync_dir(control)
    C.fsync_dir(WORK)
    C.need(time.monotonic() - START < 410, "control wall after original reader and custody")
    print(C.encode(final_gate).decode(), end="")


if __name__ == "__main__":
    try:
        main()
    except BaseException as exc:
        if C is not None and WORK is not None:
            try:
                C.save(WORK / "CONTROLLER_FAILURE_R1.json",
                       {"type": type(exc).__name__, "message": str(exc),
                        "traceback": traceback.format_exc(), "last_control_state": STATE})
            except BaseException:
                pass
        traceback.print_exc()
        raise SystemExit(1)
