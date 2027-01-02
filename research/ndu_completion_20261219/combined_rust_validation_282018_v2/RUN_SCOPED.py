#!/usr/bin/env python3
"""Task-owned cgroup supervisor for one normal validation owner."""
import argparse
import ctypes
import hashlib
import json
import os
from pathlib import Path
import resource
import selectors
import signal
import stat
import subprocess
import sys
import time
import traceback

class Refusal(Exception):
    pass

def require(value, message):
    if not value:
        raise Refusal(message)

def pin(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}

def describe(error):
    message = str(error).encode("utf-8", "surrogatepass")
    trace = "".join(traceback.format_exception(error)).encode("utf-8", "surrogatepass")
    def retain(raw):
        return {**pin(raw), "prefix": raw[:16384].decode("utf-8", "backslashreplace"),
                "prefix_complete": len(raw) <= 16384}
    return {"type": type(error).__name__, "message": retain(message), "traceback": retain(trace)}

def identity(s):
    return [s.st_dev, s.st_ino, s.st_mode, s.st_nlink, s.st_uid, s.st_gid,
            s.st_size, str(s.st_mtime_ns), str(s.st_ctime_ns)]

def exact_read(path, cap):
    before = path.lstat()
    require(stat.S_ISREG(before.st_mode) and before.st_nlink == 1, "input regular/nlink")
    require(0 <= before.st_size <= cap, "input size")
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    primary = None
    secondary = []
    chunks = []
    try:
        require(identity(os.fstat(fd)) == identity(before), "input open identity")
        remaining = before.st_size
        while remaining:
            chunk = os.read(fd, min(65536, remaining))
            require(bool(chunk), "input early EOF")
            chunks.append(chunk)
            remaining -= len(chunk)
        require(os.read(fd, 1) == b"", "input trailing bytes")
        require(identity(os.fstat(fd)) == identity(before), "input fd changed")
        require(identity(path.lstat()) == identity(before), "input path changed")
    except BaseException as error:
        primary = error
    try:
        os.close(fd)
    except BaseException as error:
        secondary.append(describe(error))
        if primary is None:
            primary = error
    if primary is not None:
        if secondary:
            primary.add_note("close observations: " + json.dumps(secondary, sort_keys=True))
        raise primary
    raw = b"".join(chunks)
    return raw, {"path": str(path), "pin": pin(raw), "identity": identity(before)}

class ScopeCommands:
    """Use the original bounded command lifecycle without its Git-state methods."""
    def __init__(self, cfg, ev, report, deadline, checkout):
        self.cfg, self.ev, self.report = cfg, ev, report
        self.deadline, self.checkout = deadline, checkout
        self.counter, self.closing, self.close_deadline = 0, False, None

def main():
    parser = argparse.ArgumentParser()
    for name in ("control", "checkout", "out", "config"):
        parser.add_argument("--" + name, required=True, type=Path)
    for name in ("config-sha256", "source-sha256", "wrapper-sha256"):
        parser.add_argument("--" + name, required=True)
    args = parser.parse_args()
    report = {"schema": "hepta.combined-rust-memory-scope.actual.v2",
              "primary": None, "secondary": [], "commands": [],
              "source_before": [], "source_after": [], "cleanup": [],
              "scope_before": None, "scope_after": None,
              "scope_start_attempted": False, "owner_returned": False,
              "scope_empty": False, "status": "FAILED_OR_INCOMPLETE"}
    ev = None
    control = None
    cfg = None
    unit = None
    group = None
    observer = None
    inputs = []
    cleanup_deadline = None
    hard_end = None
    try:
        raw, observed = exact_read(args.config, 1048576)
        report["source_before"].append(observed)
        require(pin(raw)["sha256"] == args.config_sha256, "scope config pin")
        cfg = json.loads(raw)
        require(cfg["schema"] == "hepta.combined-rust-validation.ci-control.v2",
                "scope config schema")
        inputs.append((args.config, pin(raw)))
        own = Path(__file__)
        raw, observed = exact_read(own, 1048576)
        report["source_before"].append(observed)
        require(pin(raw)["sha256"] == args.wrapper_sha256, "scope wrapper pin")
        inputs.append((own, pin(raw)))
        owner = own.with_name("RUN_VALIDATION.py")
        raw, observed = exact_read(owner, 1048576)
        report["source_before"].append(observed)
        require(pin(raw)["sha256"] == args.source_sha256, "scope owner pin")
        inputs.append((owner, pin(raw)))
        for name in ("validation_io.py", "validation_process.py", "validation_memory.py"):
            expected = next(x["pin"] for x in cfg["helpers"] if x["name"] == name)
            path = own.with_name(name)
            raw, observed = exact_read(path, 1048576)
            report["source_before"].append(observed)
            require(pin(raw) == expected, "scope original helper pin")
            inputs.append((path, expected))
            exec(compile(raw, str(path), "exec"), globals())
        ScopeCommands.command = Controller.command
        def scope_child_setup(seconds, memory, parent):
            resource.setrlimit(resource.RLIMIT_AS, (memory, memory))
            resource.setrlimit(resource.RLIMIT_CPU, (seconds, seconds + 5))
            require(os.getppid() == parent, "scope parent changed")
            libc = ctypes.CDLL(None, use_errno=True)
            if libc.prctl(1, signal.SIGKILL, 0, 0, 0) != 0:
                raise OSError(ctypes.get_errno(), "scope PR_SET_PDEATHSIG")
            require(os.getppid() == parent, "scope parent changed after setup")
        globals()["child_setup"] = scope_child_setup
        outer_limits = dict(cfg["limits"], evidence_bytes_total=1048576,
                            stream_bytes_total=786432, final_reserve_bytes=131072,
                            command_count_max=4)
        ev = Evidence(args.out.with_name(args.out.name + "-scope"), outer_limits, report)
        run, attempt = os.environ["GITHUB_RUN_ID"], os.environ["GITHUB_RUN_ATTEMPT"]
        require(run.isdecimal() and attempt == "1", "scope first run only")
        uid, gid, groups = os.getuid(), os.getgid(), sorted(os.getgroups())
        require(uid > 0 and os.getresuid() == (uid, uid, uid) and
                os.getresgid() == (gid, gid, gid), "normal runner identity")
        report["runner"] = {"uid": uid, "gid": gid, "groups": groups}
        unit = cfg["memory_boundary"]["unit_prefix"] + run + "-1.scope"
        group = Path("/sys/fs/cgroup/system.slice") / unit
        require(not group.exists() and not group.is_symlink(), "scope cgroup already exists")
        started = int(os.environ["VALIDATION_JOB_START_MONOTONIC_NS"]) / 1000000000
        work_end = started + cfg["limits"]["work_wall_seconds"]
        require(0 <= time.monotonic() - started < cfg["limits"]["work_wall_seconds"],
                "original shared work clock")
        final_end = work_end + cfg["limits"]["final_retention_grace_seconds"]
        hard_end = final_end + cfg["limits"]["cleanup_seconds"]
        report["scope_unit"], report["cgroup"] = unit, str(group)
        report["work_end_monotonic"], report["retention_end_monotonic"] = work_end, final_end
        resource.setrlimit(resource.RLIMIT_AS,
                           (268435456, cfg["limits"]["command_memory_as_bytes"]))
        outer_cfg = dict(cfg, limits=outer_limits)
        control = ScopeCommands(outer_cfg, ev, report, final_end, args.checkout)
        before = control.command("SCOPE_ABSENCE", ["/usr/bin/systemctl", "list-units",
            "--all", "--full", "--plain", "--no-legend", unit], seconds=5, admitted=False)
        report["scope_before"] = {"stdout": before.decode("utf-8", "backslashreplace"),
                                 "pin": pin(before)}
        require(not before.strip(), "scope unit already exists")
        require(not any(name.startswith("NDU_MEMORY_") for name in os.environ),
                "scope environment cannot be preseeded")
        require(not any(name.startswith("SUDO_") for name in os.environ),
                "normal non-sudo CI caller")
        keys = sorted(name for name in os.environ if name != "_")
        require(len(keys) <= 512, "bounded CI environment key set")
        env_raw = json.dumps([(key, os.environ[key]) for key in keys],
                             ensure_ascii=True, separators=(",", ":")).encode()
        os.environ["NDU_MEMORY_ENV_KEYS"] = json.dumps(keys, separators=(",", ":"))
        os.environ["NDU_MEMORY_ENV_SHA256"] = pin(env_raw)["sha256"]
        report["original_environment"] = {"keys": keys, "sha256": pin(env_raw)["sha256"],
                                          "values_retained": False, "excluded_keys": ["_"]}
        os.environ["NDU_MEMORY_ORIGINAL_UID"] = str(uid)
        os.environ["NDU_MEMORY_ORIGINAL_GID"] = str(gid)
        os.environ["NDU_MEMORY_ORIGINAL_GROUPS"] = ",".join(map(str, groups))
        observer = MemoryBoundary(cfg, {})
        runtime = max(1, int(final_end - time.monotonic()))
        argv = ["/usr/bin/sudo", "--non-interactive", "--preserve-env",
                "/usr/bin/systemd-run", "--system", "--scope", "--no-ask-password",
                "--expand-environment=no", "--slice=system.slice", "--unit=" + unit,
                "--property=MemoryMax=" + str(cfg["limits"]["physical_memory_bytes"]),
                "--property=MemorySwapMax=0", "--property=OOMPolicy=continue",
                "--property=RuntimeMaxSec=" + str(runtime),
                "--property=TimeoutStopSec=5", "--property=KillSignal=SIGKILL",
                "/usr/bin/setpriv", "--reuid=" + str(uid), "--regid=" + str(gid)]
        argv += ["--groups=" + ",".join(map(str, groups))] if groups else ["--clear-groups"]
        argv += ["/usr/bin/env", "-u", "SUDO_COMMAND", "-u", "SUDO_USER",
                 "-u", "SUDO_UID", "-u", "SUDO_GID"]
        if "INVOCATION_ID" in keys:
            argv += ["INVOCATION_ID=" + os.environ["INVOCATION_ID"]]
        else:
            argv += ["-u", "INVOCATION_ID"]
        argv += [name + "=" + os.environ[name]
                 for name in ("PATH", "HOME", "USER", "LOGNAME",
                              "GIT_OPTIONAL_LOCKS", "GIT_TERMINAL_PROMPT") if name in keys]
        argv += [sys.executable, "-B", str(owner), "--control", str(args.control),
                 "--checkout", str(args.checkout), "--out", str(args.out),
                 "--config", str(args.config), "--config-sha256", args.config_sha256,
                 "--source-sha256", args.source_sha256]
        report["scope_start_attempted"] = True
        control.command("SCOPED_VALIDATION_OWNER", argv, seconds=final_end-time.monotonic())
        report["owner_returned"] = True
        result, observed = exact_read(args.out / "RESULT.json", 16777216)
        report["owner_result"] = observed
        result_obj = json.loads(result)
        require(result_obj.get("status") == "TEST_FIX_FMT_COMMANDS_COMPLETED" and
                not result_obj.get("retention_failed") and result_obj.get("primary") is None,
                "owner complete result required")
        boundary = result_obj.get("physical_memory_boundary", {})
        observations = boundary.get("observations", [])
        report["owner_memory_observation_count"] = len(observations)
        report["owner_memory_last"] = observations[-1] if observations else None
        require(report["owner_memory_last"] is not None and report["owner_memory_last"]["verified"],
                "owner actual memory boundary final observation")
    except BaseException as error:
        report["primary"] = describe(error)
    finally:
        cleanup_deadline = time.monotonic() + (cfg["limits"]["cleanup_seconds"] if cfg else 5)
        if hard_end is not None:
            cleanup_deadline = min(cleanup_deadline, hard_end)
        def latch(error):
            observed = describe(error)
            if report["primary"] is None:
                report["primary"] = observed
            else:
                report["secondary"].append(observed)
        def management(label, argv):
            row = {"label": label, "argv": argv, "entered": True}
            report["cleanup"].append(row)
            remaining = cleanup_deadline - time.monotonic()
            require(remaining > 0, "scope cleanup deadline")
            try:
                got = subprocess.run(argv, stdin=subprocess.DEVNULL, capture_output=True,
                                     timeout=remaining, check=False)
                row["returncode"] = got.returncode
                for name in ("stdout", "stderr"):
                    raw = getattr(got, name)
                    row[name] = {**pin(raw), "hex": raw[:16384].hex(),
                                 "complete": len(raw) <= 16384}
                    require(len(raw) <= 16384, "bounded management response")
                return got
            except subprocess.TimeoutExpired as error:
                for name in ("stdout", "stderr"):
                    raw = getattr(error, name) or b""
                    row[name] = {**pin(raw), "hex": raw[:16384].hex(),
                                 "complete": len(raw) <= 16384}
                raise
        if report["scope_start_attempted"]:
            try:
                row = {"stage": "AFTER_OWNER_BEFORE_RELEASE", "reads": [],
                       "present": group.exists()}
                report["scope_after"] = row
                if row["present"]:
                    for name in ("memory.max", "memory.swap.max", "memory.current",
                                 "memory.peak", "memory.events", "cgroup.events",
                                 "cgroup.procs"):
                        observed = observer.read(group / name, row, name)
                        if name == "cgroup.procs":
                            row["remaining_pids"] = observed.split()
                    if row.get("remaining_pids") and report["owner_returned"]:
                        latch(Refusal("scope still has processes after owner return"))
            except BaseException as error:
                latch(error)
            try:
                if group.exists():
                    management("SCOPE_KILL", ["/usr/bin/sudo", "--non-interactive",
                        "/usr/bin/systemctl", "kill", "--kill-whom=all",
                        "--signal=KILL", unit])
            except BaseException as error:
                latch(error)
            try:
                management("SCOPE_STOP", ["/usr/bin/sudo", "--non-interactive",
                    "/usr/bin/systemctl", "stop", "--no-block", unit])
                for _ in range(10):
                    got = management("SCOPE_FINAL_STATE", ["/usr/bin/systemctl", "show",
                        "--property=LoadState", "--property=ActiveState",
                        "--property=SubState", "--property=Result",
                        "--property=ControlGroup", unit])
                    values = dict(line.split("=", 1) for line in
                        got.stdout.decode("utf-8").splitlines() if "=" in line)
                    report["scope_final_properties"] = values
                    if not group.exists() and (values.get("LoadState") == "not-found" or
                            values.get("ActiveState") in ("inactive", "failed")):
                        report["scope_empty"] = True
                        break
                    time.sleep(min(0.05, max(0, cleanup_deadline-time.monotonic())))
                require(report["scope_empty"], "scope release not confirmed")
                if report["owner_returned"]:
                    require(report["scope_final_properties"].get("Result", "success") == "success",
                            "scope manager recorded resource or termination failure")
            except BaseException as error:
                latch(error)
        for path, expected in inputs:
            try:
                raw, observed = exact_read(path, 1048576)
                report["source_after"].append(observed)
                require(pin(raw) == expected, "scope source changed")
            except BaseException as error:
                latch(error)
        if report["owner_returned"] and report["scope_empty"] and report["primary"] is None:
            report["status"] = "OWNER_AND_SCOPE_COMPLETED"
        if ev is not None:
            try:
                encoded = (json.dumps(report, sort_keys=True, ensure_ascii=True) + "\n").encode()
                saved = ev.put("MEMORY_SCOPE_RESULT.json", encoded, final=True)
                summary = {"status": report["status"], "result": saved,
                           "scope_empty": report["scope_empty"], "primary": report["primary"]}
            except BaseException as error:
                latch(error)
                report["status"] = "FAILED_OR_INCOMPLETE"
                summary = {"status": report["status"], "primary": report["primary"],
                           "secondary": report["secondary"], "result": None}
        else:
            summary = {"status": report["status"], "primary": report["primary"],
                       "secondary": report["secondary"], "result": None}
        try:
            print(json.dumps(summary, sort_keys=True), flush=True)
        except BaseException as error:
            latch(error)
            report["status"] = "FAILED_OR_INCOMPLETE"
            failure = {"status": report["status"], "primary": report["primary"],
                       "secondary": report["secondary"], "scope_empty": report["scope_empty"]}
            try:
                if ev is not None:
                    ev.put("MEMORY_SCOPE_EXIT_FAILURE.json",
                           (json.dumps(failure, sort_keys=True) + "\n").encode(), final=True)
            except BaseException as later:
                failure["retention_error"] = describe(later)
                try:
                    os.write(2, (json.dumps(failure, sort_keys=True) + "\n").encode()[:32768])
                except BaseException:
                    pass
    return 0 if report["status"] == "OWNER_AND_SCOPE_COMPLETED" else 1

if __name__ == "__main__":
    raise SystemExit(main())
