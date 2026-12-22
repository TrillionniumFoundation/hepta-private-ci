"""Qualification-only owned children; fixed template's session/TERM2/KILL3.

A direct-child return code never proves every descendant has been reaped.
"""
from __future__ import annotations
import os
from pathlib import Path
import re
import signal
import subprocess
import time
import traceback

class OwnedCancellation(KeyboardInterrupt):
    def __init__(self, number):
        self.number = number
        super().__init__("owned bridge qualification signal " + str(number))

class OwnedChildCommands:
    def __init__(self, capture, *, cwd, environment, timeout_seconds=60):
        if type(timeout_seconds) not in (int, float) or not 0 < timeout_seconds <= 60:
            raise ValueError("each command budget must be in (0, 60] seconds")
        self.capture, self.cwd = capture, Path(cwd)
        self.environment, self.timeout = dict(environment), timeout_seconds
        self.child = self.current = None
        self.launching = self.finalizing = self.reaping = False
        self.ownership_valid = False
        self.last_waitid = None
        self.signals, self.commands = [], []
        self.old_handlers = None
        self.streams = capture.root / "owned-child-streams"
        self.streams.mkdir(mode=0o700, exist_ok=False)

    def __enter__(self):
        if not all(hasattr(os, name) for name in ("waitid", "P_PID", "WEXITED", "WNOHANG", "WNOWAIT")):
            raise RuntimeError("owned group control requires waitid WNOWAIT")
        if signal.getsignal(signal.SIGCHLD) != signal.SIG_DFL:
            raise RuntimeError("default SIGCHLD disposition required; no auto-reap or external handler")
        self.old_handlers = {s: signal.getsignal(s) for s in (signal.SIGINT, signal.SIGTERM)}
        installed = []
        try:
            for number in self.old_handlers:
                signal.signal(number, self.cancelled)
                installed.append(number)
        except BaseException:
            for number in installed:
                signal.signal(number, self.old_handlers[number])
            raise
        return self

    def cancelled(self, number, _frame):
        event = {"number": number, "monotonic_seconds": time.monotonic(),
                 "during_launch": self.launching, "during_finalization": self.finalizing,
                 "during_direct_child_reap": self.reaping,
                 "forwarded": False, "forward_error": None}
        self.signals.append(event)
        # Defer raising until the Popen handle is owned, or cleanup/evidence is
        # finalized. A signal cannot silently turn that command into success.
        if self.launching or self.reaping:
            return
        self._forward(event)
        if self.finalizing:
            return
        raise OwnedCancellation(number)

    def _peek(self):
        """Observe this direct child without releasing its PID/group identity."""
        if self.child is None or not self.ownership_valid:
            raise RuntimeError("no retained unreaped direct-child identity")
        try:
            result = os.waitid(os.P_PID, self.child.pid, os.WEXITED | os.WNOHANG | os.WNOWAIT)
        except OSError:
            # Observation failure is never an invented successful return.
            # Do not signal a possibly reused process-group number.
            self.ownership_valid = False
            raise
        if result is None:
            return None
        observed = {name: int(getattr(result, name))
                    for name in ("si_pid", "si_uid", "si_signo", "si_status", "si_code")}
        if observed["si_pid"] != self.child.pid:
            self.ownership_valid = False
            raise RuntimeError("waitid returned a different child identity")
        self.last_waitid = observed
        return observed

    def _wait_observed(self, timeout):
        until = time.monotonic() + timeout
        while True:
            observed = self._peek()
            if observed is not None:
                return observed
            remaining = until - time.monotonic()
            if remaining <= 0:
                raise subprocess.TimeoutExpired(self.current["argv"], timeout)
            time.sleep(min(0.01, remaining))

    def _forward(self, event):
        if self.child is None or not self.ownership_valid:
            event["reason"] = "no retained unreaped direct-child identity"
            return
        try:
            event["leader_waitid_before_forward"] = self._peek()
            os.killpg(self.child.pid, event["number"])
            event.update(forwarded=True, owned_pgid=self.child.pid)
        except ProcessLookupError:
            event["reason"] = "owned group observed absent while direct child retained"
        except BaseException as error:
            event["forward_error"] = {"type": type(error).__name__, "message": str(error)}

    def cleanup(self):
        record = {"owned_child_handle": self.child is not None, "steps": [],
                  "direct_child_returncode": None, "direct_child_returncode_observed": False,
                  "all_descendants_reaped": False, "group_quiescence_claimed": False,
                  "errors_present": False}
        if self.child is None:
            record["reason"] = "no owned Popen handle obtained"
            return record
        record["owned_pid"] = self.child.pid
        try:
            record["leader_waitid_before_cleanup"] = self._peek()
        except BaseException as error:
            record["initial_observation_error"] = {"type": type(error).__name__, "message": str(error)}
        # Never reap the leader between TERM and KILL. Even a terminated leader
        # remains our unreaped child, so the PGID cannot be reused while a TERM-
        # ignoring descendant still needs the second group signal.
        for number, budget in ((signal.SIGTERM, 2), (signal.SIGKILL, 3)):
            if not self.ownership_valid:
                break
            step = {"signal": number, "wait_budget_seconds": budget, "sent": False,
                    "group_absent": False, "send_error": None, "wait_returncode": None,
                    "wait_timed_out": False, "wait_error": None}
            record["steps"].append(step)
            try:
                step["leader_waitid_before_signal"] = self._peek()
                os.killpg(self.child.pid, number)
                step["sent"] = True
            except ProcessLookupError:
                step["group_absent"] = True
            except BaseException as error:
                step["send_error"] = {"type": type(error).__name__, "message": str(error)}
            if not self.ownership_valid:
                break
            if number == signal.SIGTERM:
                until = time.monotonic() + budget
                # A leader exit is observed but does not end the group window.
                while time.monotonic() < until:
                    try:
                        step["last_leader_waitid"] = self._peek()
                    except BaseException as error:
                        step["wait_error"] = {"type": type(error).__name__, "message": str(error)}
                        break
                    time.sleep(min(0.01, max(0, until - time.monotonic())))
                step["full_term_grace_before_reap"] = time.monotonic() >= until
            else:
                try:
                    step["leader_waitid_before_reap"] = self._wait_observed(budget)
                    self.reaping = True
                    # Popen.wait may map ECHILD to zero. Reap with the OS raw
                    # result instead; an absent child or wrong identity fails.
                    reaped_pid, raw_status = os.waitpid(self.child.pid, os.WNOHANG)
                    self.ownership_valid = False
                    if reaped_pid != self.child.pid:
                        raise RuntimeError("final reap did not return the retained direct child")
                    step["actual_waitpid"] = {"pid": reaped_pid, "raw_status": raw_status}
                    self.child.returncode = os.waitstatus_to_exitcode(raw_status)
                    step["wait_returncode"] = self.child.returncode
                except subprocess.TimeoutExpired:
                    step["wait_timed_out"] = True
                except ChildProcessError as error:
                    self.ownership_valid = False
                    step["wait_error"] = {"type": type(error).__name__, "message": str(error)}
                except BaseException as error:
                    step["wait_error"] = {"type": type(error).__name__, "message": str(error)}
                finally:
                    self.reaping = False
        for event in self.signals:
            if not event["forwarded"] and event["forward_error"] is None and event.get("reason") is None:
                self._forward(event)
        record["direct_child_returncode"] = self.child.returncode
        record["direct_child_returncode_observed"] = type(self.child.returncode) is int
        record["unreaped_identity_retained_at_end"] = self.ownership_valid
        record["last_actual_waitid_observation"] = self.last_waitid
        record["errors_present"] = ("initial_observation_error" in record or any(
            step["send_error"] is not None or step["wait_error"] is not None
            or step["wait_timed_out"] is True for step in record["steps"]))
        return record

    def run(self, label, argv, *, expected_marker=None):
        if not isinstance(label, str) or not re.fullmatch(r"[A-Za-z0-9_-]{1,120}", label):
            raise ValueError("fixed simple command label required")
        if self.child is not None or self.current is not None:
            raise RuntimeError("one owned command at a time")
        began, signal_start = time.monotonic(), len(self.signals)
        row = {"label": label, "argv": list(map(str, argv)), "cwd": str(self.cwd),
               "attempted": True, "start_new_session": True,
               "timeout_seconds": self.timeout, "returncode": None,
               "status": "attempted", "timed_out": False, "cancelled": False,
               "launch_exception": None, "wait_exception": None,
               "cleanup": None, "stream_capture_exception": None}
        self.commands.append(row)
        self.current = row
        self.last_waitid = None
        stdout_path = self.streams / (label + ".stdout.bin")
        stderr_path = self.streams / (label + ".stderr.bin")
        caught, stdout_raw = None, b""
        try:
            stdout_fd = os.open(stdout_path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
            try:
                stderr_fd = os.open(stderr_path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
            except BaseException:
                os.close(stdout_fd)
                raise
            with os.fdopen(stdout_fd, "wb") as so, os.fdopen(stderr_fd, "wb") as se:
                try:
                    self.launching = True
                    try:
                        self.child = subprocess.Popen(row["argv"], cwd=self.cwd, env=self.environment,
                            stdout=so, stderr=se, start_new_session=True)
                        self.ownership_valid = True
                        row.update(owned_child_pid=self.child.pid, owned_pgid=self.child.pid)
                    except BaseException as error:
                        row["launch_exception"] = {"type": type(error).__name__, "message": str(error)}
                        raise
                    finally:
                        self.launching = False
                    deferred = self.signals[signal_start:]
                    if deferred:
                        for event in deferred:
                            self._forward(event)
                        raise OwnedCancellation(deferred[0]["number"])
                    remaining = self.timeout - (time.monotonic() - began)
                    if remaining <= 0:
                        raise subprocess.TimeoutExpired(row["argv"], self.timeout)
                    row["leader_exit_observed_without_reap"] = self._wait_observed(remaining)
                    row["status"] = "returned"
                except subprocess.TimeoutExpired as error:
                    row.update(timed_out=True, status="timeout")
                    caught = error
                except BaseException as error:
                    row["status"] = "cancelled" if isinstance(error, OwnedCancellation) else "exception"
                    row["wait_exception"] = {"type": type(error).__name__, "message": str(error),
                                             "traceback": traceback.format_exc()}
                    caught = error
                finally:
                    self.finalizing = True
                    row["execution_elapsed_seconds"] = time.monotonic() - began
                    cleanup_began = time.monotonic()
                    row["cleanup"] = self.cleanup()
                    row["cleanup_elapsed_seconds"] = time.monotonic() - cleanup_began
                    if self.child is not None:
                        row["returncode"] = self.child.returncode
                    so.flush(); se.flush()
                    os.fsync(so.fileno()); os.fsync(se.fileno())
        except BaseException as error:
            if caught is None:
                caught = error
            row["stream_or_setup_exception"] = {"type": type(error).__name__, "message": str(error)}
        finally:
            self.finalizing = True
            row["elapsed_seconds"] = time.monotonic() - began
            row["cancelled"] = len(self.signals) > signal_start
            row["observed_signals"] = list(self.signals[signal_start:])
            try:
                for stream, path in (("stdout", stdout_path), ("stderr", stderr_path)):
                    if path.is_file():
                        row[stream] = self.capture.copy_file(path, "commands/" + label + "." + stream + ".bin")
                    else:
                        row[stream] = {"available": False, "reason": "stream file not created"}
                stdout_raw = stdout_path.read_bytes() if stdout_path.is_file() else b""
            except BaseException as error:
                row["stream_capture_exception"] = {"type": type(error).__name__, "message": str(error)}
                if caught is None:
                    caught = error
            row["all_descendants_reaped"] = False
            row["stream_finality_for_every_descendant_proved"] = False
            try:
                self.capture.write_json("commands/" + label + ".json", row)
            finally:
                self.child = self.current = None
                self.ownership_valid = False
                self.finalizing = False
        if caught is not None:
            raise caught
        if len(self.signals) > signal_start:
            raise OwnedCancellation(self.signals[signal_start]["number"])
        cleanup = row["cleanup"]
        if (row["status"] != "returned" or type(row["returncode"]) is not int
                or row["returncode"] != 0 or row["timed_out"] is not False or row["cancelled"] is not False
                or row["launch_exception"] is not None or row["wait_exception"] is not None
                or row["stream_capture_exception"] is not None or type(cleanup) is not dict
                or cleanup["errors_present"] is not False
                or cleanup["direct_child_returncode_observed"] is not True
                or cleanup["direct_child_returncode"] != 0):
            raise RuntimeError("owned compiler/fixture command failed: " + label)
        if expected_marker is not None and stdout_raw != expected_marker.encode() + b"\n":
            raise RuntimeError("actual fixture completion marker differs")
        return stdout_raw

    def __exit__(self, exc_type, exc, _traceback):
        self.finalizing = True
        try:
            self.capture.write_json("control/owned-child-summary.json", {
                "commands": self.commands, "observed_signals": self.signals,
                "scope": "only Popen children created by this qualification controller",
                "per_command_budget_seconds": self.timeout, "cleanup_wait_seconds": [2, 3],
                "exception": None if exc is None else {"type": type(exc).__name__, "message": str(exc)},
                "all_descendants_reaped": False, "group_quiescence_claimed": False,
            })
        finally:
            for number, old in self.old_handlers.items():
                signal.signal(number, old)
            self.finalizing = False
        if exc_type is None and self.signals:
            raise OwnedCancellation(self.signals[0]["number"])
        return False
