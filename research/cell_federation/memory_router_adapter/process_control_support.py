"""Zero-model process-control harness with retained exact-PID observations."""
from contextlib import ExitStack
import os
from pathlib import Path
import select
import signal
import stat
import subprocess
import sys
import time
from unittest import mock

from . import process_runner as runner
from .authority import AuthorityError, AuthorityRegistry
from .io_bound import publish_json, write_new
from .records import AuthorityKey, digest, encoded, require


class Control:
    def __init__(self, directory):
        self.directory = Path(directory)
        self.directory.mkdir()
        self.events = []
        self.processes, self.returns, self.wait_requests = [], {}, []
        self.extra_streams = []
        self.real_popen, self.real_wait4, self.real_killpg = subprocess.Popen, os.wait4, os.killpg
        key = AuthorityKey(*(digest(("process-control:"+word).encode())
                             for word in ("source", "runtime", "device", "build")))
        self.key = key
        self.registry = AuthorityRegistry(digest(str(self.directory).encode()), (key,))
        self.started = time.monotonic_ns()
        self.event("control_start", dict(memory_calls=0, cell_calls=0, hia_calls=0))

    def event(self, name, data):
        raw = encoded(dict(sequence=len(self.events), monotonic_ns=time.monotonic_ns(),
                           event=name, data=data))+b"\n"
        require(len(self.events) < 128 and len(raw) <= 65536, "process_control_event_budget")
        self.events.append(raw)
        with (self.directory/"EVENTS.jsonl").open("ab") as handle:
            handle.write(raw)
            handle.flush()
            os.fsync(handle.fileno())

    def program(self, blocked=False):
        if blocked:
            fifo = self.directory/"blocked.fifo"
            os.mkfifo(fifo, 0o600)
            source = "import os\nos.open("+repr(str(fifo))+", os.O_RDONLY)\n"
        else:
            source = 'print("zero-model-process-control", flush=True)\n'
        path = self.directory/"child.py"
        write_new(path, source.encode())
        self.event("program_frozen", dict(path=str(path), bytes=len(source.encode()),
            sha256=digest(source.encode()), blocked_on_owned_fifo=blocked))
        return path

    def spawn(self, *args, **kwargs):
        self.event("process_request", dict(command=args[0], model_calls=0))
        process = self.real_popen(*args, **kwargs)
        self.processes.append(process)
        self.event("process_return", dict(pid=process.pid))
        return process

    def note_wait(self, pid, status, usage, scope):
        if pid:
            require(pid not in self.returns, "duplicate_process_reap")
            self.returns[pid] = dict(status=status, user_seconds=str(usage.ru_utime),
                system_seconds=str(usage.ru_stime), maxrss=usage.ru_maxrss, scope=scope)
            self.event("exact_pid_exit", dict(pid=pid, **self.returns[pid]))

    def wait4(self, pid, flags):
        require(len(self.wait_requests) < 4096, "bounded_wait4_control_observations")
        self.wait_requests.append((pid, flags))
        result = self.real_wait4(pid, flags)
        self.note_wait(*result, "runner_exact_pid")
        return result

    def external_reap(self, process, *, kill=False, scope="harness_cleanup"):
        if process.pid in self.returns:
            process.returncode = os.waitstatus_to_exitcode(self.returns[process.pid]["status"])
            return self.returns[process.pid]
        deadline, sent = time.monotonic_ns()+5_000_000_000, False
        while True:
            result = self.real_wait4(process.pid, os.WNOHANG)
            if result[0]:
                self.note_wait(*result, scope)
                process.returncode = os.waitstatus_to_exitcode(result[1])
                return self.returns[process.pid]
            if kill and not sent:
                self.real_killpg(process.pid, signal.SIGKILL)
                sent = True
                self.event("external_cleanup_signal", dict(pid=process.pid, signal="SIGKILL",
                    registry_reopened=False))
            require(time.monotonic_ns() < deadline, "harness_cleanup_deadline")
            select.select((), (), (), 0.01)

    def unrelated(self):
        source = self.directory/"unrelated.py"
        write_new(source, b'print("unrelated-zero-model-control", flush=True)\n')
        for name in ("stdout", "stderr"):
            self.extra_streams.append((self.directory/("unrelated."+name)).open("xb"))
        return self.spawn([sys.executable, str(source)], stdin=subprocess.DEVNULL,
            stdout=self.extra_streams[-2], stderr=self.extra_streams[-1], start_new_session=True)

    def run(self, program, *, deadline_seconds=5, spawn=None, wait4=None, extra=()):
        attempt = self.directory/"attempt"
        attempt.mkdir()
        patches = [mock.patch.object(runner.subprocess, "Popen", spawn or self.spawn),
                   mock.patch.object(runner.os, "wait4", wait4 or self.wait4), *extra]
        with ExitStack() as stack:
            for patch in patches:
                stack.enter_context(patch)
            with self.registry.guard((self.key,), phase="process_control",
                                     attempt=self.directory.name) as guard:
                receipt = runner.run_child(Path(sys.executable), program,
                    attempt/"unused-no-model-output", attempt, guard, self.directory.name,
                    time.monotonic_ns()+int(deadline_seconds*1e9))
        publish_json(self.directory/"RETURNED_RECEIPT.json", receipt)
        return receipt

    def unresolved(self):
        return self.registry.status()[2]

    def deny_revocation(self):
        try:
            self.registry.revoke(self.key)
        except AuthorityError as error:
            require(str(error) == "revocation_completion_blocked_by_unresolved_use",
                    "wrong_unknown_use_rejection")
            return
        raise AssertionError("unconfirmed_use_allowed_revocation_completion")

    def finish(self):
        errors = []
        for process in self.processes:
            try:
                self.external_reap(process, kill=True)
            except BaseException as error:
                errors.append(dict(phase="external_reap", pid=process.pid,
                    error_type=type(error).__name__, error=str(error)))
            for name in ("stdin", "stdout", "stderr"):
                stream = getattr(process, name)
                if stream is not None:
                    try:
                        stream.close()
                    except BaseException as error:
                        errors.append(dict(phase="external_pipe_close", pid=process.pid,
                            stream=name, error_type=type(error).__name__, error=str(error)))
        for stream in self.extra_streams:
            for operation in (stream.flush, lambda stream=stream: os.fsync(stream.fileno()), stream.close):
                try:
                    operation()
                except BaseException as error:
                    errors.append(dict(phase="unrelated_stream_cleanup",
                        error_type=type(error).__name__, error=str(error)))
        fifo = self.directory/"blocked.fifo"
        if fifo.exists() and not errors:
            try:
                require(stat.S_ISFIFO(fifo.stat().st_mode), "owned_fixture_fifo_type")
                fifo.unlink()
                self.event("fixture_fifo_removed_after_exact_pid_cleanup",
                           dict(path=str(fifo), registry_reopened=False))
            except BaseException as error:
                errors.append(dict(phase="fixture_fifo_cleanup",
                    error_type=type(error).__name__, error=str(error)))
        authority = b"\n".join(self.registry.events())+b"\n"
        write_new(self.directory/"AUTHORITY.jsonl", authority)
        value = dict(os_children=len(self.processes), pids=[p.pid for p in self.processes],
            exact_pid_exits=self.returns, runner_wait_requests=self.wait_requests,
            cleanup_errors=errors, registry_unresolved=self.unresolved(),
            wall_ns=time.monotonic_ns()-self.started,
            memory_calls=0, cell_calls=0, hia_calls=0, old_trajectory_replays=0)
        publish_json(self.directory/"COST_AND_CLEANUP.json", value)
        require(not errors, "process_control_external_cleanup_failed")
        return value
