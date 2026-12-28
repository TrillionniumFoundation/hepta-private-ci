"""Bounded owned command collection with retained real wait4 and group cleanup."""
from dataclasses import dataclass
from hashlib import sha256
import os
from pathlib import Path
import signal
import stat
import subprocess
import time

import direct_pair_codec as wire
import direct_pair_collect as collector_source


@dataclass(frozen=True)
class ProgramPin:
    path: str
    sha256: str
    maximum_bytes: int = 256 * 1024 * 1024


def read_pin(pin):
    wire.require(type(pin) is ProgramPin, "actual configured program pin required")
    wire.digest(pin.sha256)
    path = Path(pin.path)
    before = path.stat()
    wire.require(path.is_absolute() and not path.is_symlink() and stat.S_ISREG(before.st_mode)
                 and before.st_nlink == 1 and 0 < before.st_size <= pin.maximum_bytes,
                 "bounded regular pinned program required")
    raw = path.read_bytes()
    after = path.stat()
    identity = lambda value: (value.st_dev, value.st_ino, value.st_size, value.st_mtime_ns, value.st_ctime_ns)
    wire.require(identity(before) == identity(after) and sha256(raw).hexdigest() == pin.sha256,
                 "actual configured program bytes changed")
    return raw


def publish(path, data):
    wire.require(type(data) is bytes, "original bytes required")
    descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(descriptor, "wb") as handle:
        handle.write(data)
        handle.flush()
        os.fsync(handle.fileno())


def read_ready_wait4(directory):
    """A partial marker is pending; a complete incorrect marker is a refusal."""
    directory = Path(directory)
    marker = directory / "wait4.complete"
    if not marker.is_file():
        return None
    with marker.open("rb") as handle:
        marker_bytes = handle.read(65)
    if len(marker_bytes) < 64:
        return None
    wire.require(len(marker_bytes) == 64, "original wait4 marker length differs")
    with (directory / "wait4.json").open("rb") as handle:
        raw = handle.read(32 * 1024 + 1)
    wire.require(len(raw) <= 32 * 1024
                 and marker_bytes == sha256(raw).hexdigest().encode("ascii"),
                 "original wait4 marker differs")
    return raw



# A handle is retained if this interpreter cannot establish its actual wait4
# result. No later run_owned call in this interpreter may start new work.
# This is not a durable claim reset or permission to signal a saved bare PID.
_UNCONFIRMED_COLLECTORS = []
CLEANUP_WAIT_NS = 2_000_000_000
CLEANUP_MAX_WAITS = 1024
CLEANUP_MAX_INTERRUPTS = 8


def _failure(error):
    if error is None:
        return None
    message = str(error).encode("unicode_escape").decode("ascii")
    return {"type": type(error).__name__, "message": message[:512],
            "message_encoding": "unicode_escape", "message_truncated": len(message) > 512,
            "errno": error.errno if isinstance(error, OSError) else None}


def _finish_owned_collector(directory, process, primary, original_confirmed):
    """Record each cleanup stage; never signal after an actual reap."""
    directory = Path(directory)
    errors = []
    pid = None if process is None else process.pid
    signal_result = {"attempted": False, "returned": False, "group_absent": False, "error": None}
    wait_result = {"attempts": 0, "zero_returns": 0, "interruptions": [],
                   "returned_pid": None, "status": None, "error": None,
                   "deadline_ns": CLEANUP_WAIT_NS, "deadline_reached": False}
    publication = {"request": {"attempted": False, "returned": False, "error": None},
                   "result": {"attempted": False, "returned": None, "error": None}}
    cleanup = {
        "schema": "hepta-direct-owned-cleanup-v3", "collector_pid": pid,
        "owned_pgid": pid, "original_wait4_confirmed": original_confirmed,
        "failure": _failure(primary), "signal": signal_result, "wait4": wait_result,
        "publication": publication, "termination_requested_before_reap": False,
        "wait4_pid": None, "wait4_status": None, "collector_exit_code": None,
        "collector_reaped": False, "group_signal_acknowledged": False,
        "cleanup_scope": "collector-and-its-direct-command-child-only",
        "collector_rusage_user_reported": None, "collector_rusage_system_reported": None,
        "collector_rusage_scope": "group-leader-plus-waited-child-not-an-additional-cost-axis",
        "cleanup_confirmed": process is None, "owned_handle_quarantined": False,
        "unknown_group_tail": process is not None, "production_reward_authorized": False,
    }
    request = {
        "schema": "hepta-direct-owned-cleanup-request-v1", "collector_pid": pid,
        "pid_source": "same-object-entry; no recovered or caller-supplied bare PID",
        "handle_returncode_at_entry": None if process is None else process.returncode,
        "signal_rule": "only a valid same-child handle with returncode=None",
        "signal": "SIGKILL", "wait_budget_ns": CLEANUP_WAIT_NS,
        "original_wait4_confirmed": original_confirmed, "failure": _failure(primary),
    }
    request_stage = "encode"
    try:
        request_raw = wire.canonical(request, 32 * 1024)
        request_stage = "publish"
        publication["request"]["attempted"] = True
        publish(directory / "collector-cleanup.request.json", request_raw)
        publication["request"]["returned"] = True
    except BaseException as error:
        publication["request"]["error"] = {"stage": request_stage, **_failure(error)}
        errors.append(error)

    if process is not None:
        if type(pid) is not int or pid <= 0 or process.returncode is not None:
            error = wire.Refusal("collector handle is not the same unreaped child; no PID action")
            wait_result["error"] = _failure(error)
            errors.append(error)
        else:
            # Only this unreaped Popen's original session group is targeted.
            # A failed signal does not skip the independent wait4 attempt.
            signal_result["attempted"] = True
            try:
                os.killpg(pid, signal.SIGKILL)
                signal_result["returned"] = True
                cleanup["group_signal_acknowledged"] = True
                cleanup["termination_requested_before_reap"] = True
            except ProcessLookupError as error:
                signal_result["group_absent"] = True
                signal_result["error"] = _failure(error)
                cleanup["termination_requested_before_reap"] = True
            except BaseException as error:
                signal_result["error"] = _failure(error)
                errors.append(error)

            started = time.monotonic_ns()
            while wait_result["attempts"] < CLEANUP_MAX_WAITS:
                if time.monotonic_ns() - started >= CLEANUP_WAIT_NS:
                    wait_result["deadline_reached"] = True
                    error = wire.Refusal("bounded collector wait4 confirmation expired")
                    wait_result["error"] = _failure(error)
                    errors.append(error)
                    break
                wait_result["attempts"] += 1
                try:
                    waited, status, usage = os.wait4(pid, os.WNOHANG)
                except InterruptedError as error:
                    wait_result["interruptions"].append(_failure(error))
                    if len(wait_result["interruptions"]) >= CLEANUP_MAX_INTERRUPTS:
                        wait_result["error"] = _failure(error)
                        errors.append(error)
                        break
                    continue
                except BaseException as error:
                    wait_result["error"] = _failure(error)
                    errors.append(error)
                    break
                if waited == pid:
                    cleanup["collector_reaped"] = True
                    wait_result["returned_pid"], wait_result["status"] = waited, status
                    cleanup["wait4_pid"], cleanup["wait4_status"] = waited, status
                    try:
                        process.returncode = os.waitstatus_to_exitcode(status)
                    except BaseException as error:
                        wait_result["error"] = _failure(error)
                        errors.append(error)
                        break
                    cleanup["collector_exit_code"] = process.returncode
                    cleanup["collector_rusage_user_reported"] = usage.ru_utime
                    cleanup["collector_rusage_system_reported"] = usage.ru_stime
                    # Signal acknowledgement and a collector reap cannot
                    # reconstruct a missing original command-child result.
                    cleanup["cleanup_confirmed"] = (
                        original_confirmed
                        and (cleanup["group_signal_acknowledged"] or signal_result["group_absent"]))
                    cleanup["unknown_group_tail"] = not cleanup["cleanup_confirmed"]
                    break
                if waited != 0:
                    error = wire.Refusal("wait4 returned a different child; owned result is unknown")
                    wait_result["error"] = _failure(error)
                    errors.append(error)
                    break
                wait_result["zero_returns"] += 1
                try:
                    time.sleep(0.002)
                except BaseException as error:
                    wait_result["error"] = _failure(error)
                    errors.append(error)
                    break
            else:
                error = wire.Refusal("bounded collector wait4 attempt count exhausted")
                wait_result["error"] = _failure(error)
                errors.append(error)
            if process.returncode is None:
                # Keeping the actual object prevents its destructor from
                # silently polling/reaping it while later work reuses a PID.
                if process not in _UNCONFIRMED_COLLECTORS:
                    _UNCONFIRMED_COLLECTORS.append(process)
                cleanup["owned_handle_quarantined"] = True

    publication["result"]["attempted"] = True
    raw, result_stage = None, "encode"
    try:
        raw = wire.canonical(cleanup, 32 * 1024)
        result_stage = "publish"
        publish(directory / "collector-cleanup.json", raw)
        publication["result"]["returned"] = True
    except BaseException as error:
        publication["result"]["attempted"] = result_stage == "publish"
        publication["result"]["returned"] = False
        publication["result"]["error"] = {"stage": result_stage, **_failure(error)}
        errors.append(error)
    # The original result frame has returned=null for its own publication:
    # its acknowledgement cannot truthfully be written before that write.
    # This post-write projection is retained by the outer controller on error.
    cleanup["attempted_cleanup_frame_sha256"] = None if raw is None else sha256(raw).hexdigest()
    cleanup["attempted_cleanup_frame_bytes"] = None if raw is None else len(raw)
    return cleanup, errors


def run_owned(directory, command, source, *, python, collector, budget_ns, output_limit, cwd, env):
    """One actual command. Unknown collector termination is never complete."""
    wire.require(not _UNCONFIRMED_COLLECTORS,
                 "an original collector handle is unconfirmed; no new owned command")
    directory = Path(directory)
    directory.mkdir(mode=0o700)
    wire.require(type(source) is bytes and len(source) <= wire.MAX_RPC_INPUT, "bounded actual process input")
    read_pin(python)
    read_pin(collector)
    wire.require(Path(collector.path) == Path(collector_source.__file__),
                 "the pinned collector must be this actual source closure")
    wire.require(type(command) is tuple and command and all(type(arg) is str for arg in command),
                 "fixed host argv required")
    wire.require(type(budget_ns) is int and 0 < budget_ns <= 30_000_000_000
                 and type(output_limit) is int and 0 < output_limit <= 1024 * 1024,
                 "frozen process resource envelope")
    request = wire.canonical({
        "schema": "hepta-direct-owned-command-v1", "command": list(command),
        "wall_budget_ns": budget_ns, "output_limit": output_limit, "cwd": str(cwd), "env": env,
    }, wire.MAX_REQUEST)
    publish(directory / "input.bin", source)
    publish(directory / "collector-request.json", request)
    process = None
    retained = None
    start = time.monotonic_ns()
    primary = None
    with (directory / "collector.stdout").open("xb") as stdout, \
            (directory / "collector.stderr").open("xb") as stderr:
        try:
            process = subprocess.Popen((python.path, collector.path, str(directory)),
                                       stdin=subprocess.DEVNULL, stdout=stdout, stderr=stderr,
                                       cwd=cwd, env=env, start_new_session=True, close_fds=True)
            # Do not poll()/try_wait()/reap the group leader before cleanup.
            while time.monotonic_ns() - start < budget_ns + 10_000_000_000:
                raw = read_ready_wait4(directory)
                if raw is not None:
                    receipt = wire.decoded(raw, 32 * 1024)
                    wire.require(receipt["schema"] == "hepta-direct-owned-wait4-v2"
                                 and type(receipt["timed_out"]) is bool
                                 and type(receipt["kill_requested"]) is bool
                                 and receipt["timed_out"] == collector_source.observed_deadline_breach(
                                     receipt["wall_ns"], budget_ns),
                                 "observed wall/deadline receipt differs")
                    wire.require(type(receipt["started_wall_ns"]) is int
                                 and type(receipt["ended_wall_ns"]) is int
                                 and 0 <= receipt["started_wall_ns"] <= receipt["ended_wall_ns"]
                                 and receipt["wall_ns"] == receipt["ended_wall_ns"] - receipt["started_wall_ns"],
                                 "original monotonic interval differs")
                    wire.require(receipt["collector_pid"] == process.pid == receipt["owned_pgid"],
                                 "actual owned group identity differs")
                    if receipt["scope_complete"]:
                        wire.require(type(receipt["child_pid"]) is int
                                     and receipt["wait4_pid"] == receipt["child_pid"]
                                     and type(receipt["wait4_status"]) is int,
                                     "complete receipt needs the actual returned child")
                    for name in ("input", "stdout", "stderr", "collector_request"):
                        filename = "collector-request.json" if name == "collector_request" else name + ".bin"
                        data = (directory / filename).read_bytes()
                        bound = wire.MAX_RPC_INPUT if name == "input" else wire.MAX_REQUEST
                        wire.require(len(data) <= bound and receipt[name] == {
                            "bytes": len(data), "sha256": sha256(data).hexdigest()},
                            "original process bytes differ")
                    retained = receipt, raw
                    break
                time.sleep(0.002)
            wire.require(retained is not None, "collector did not confirm original wait4")
        except BaseException as error:
            primary = error
        finally:
            original_complete = retained is not None and retained[0]["scope_complete"] is True
            cleanup, errors = _finish_owned_collector(directory, process, primary, original_complete)
    if primary is not None or errors:
        # Preserve the original exception class and traceback where one exists;
        # each later cleanup error is retained separately, not substituted for it.
        error = primary if primary is not None else errors[0]
        error.owned_cleanup_report = cleanup
        error.add_note("owned collector cleanup and publication outcomes are retained separately")
        raise error.with_traceback(error.__traceback__)
    wire.require(cleanup["cleanup_confirmed"], "owned collector cleanup is unconfirmed")
    wire.require(retained is not None, "missing original command receipt")
    receipt, raw = retained
    return receipt, raw, (directory / "stdout.bin").read_bytes(), (directory / "stderr.bin").read_bytes()
