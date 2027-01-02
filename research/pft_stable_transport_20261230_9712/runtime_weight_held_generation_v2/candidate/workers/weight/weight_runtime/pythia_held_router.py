"""One real helper owned by one Runtime worker until explicit generation seal.

Replies are provisional. A local output-directory lock is not Rust authority,
cross-host fencing, promotion, or a replacement for the worker's durable jobs.
"""
import fcntl
import os
from pathlib import Path
import stat
import subprocess
import sys
import time

from . import pythia_held_wire as wire
from . import pythia_held_owned as owned
from .pythia_held_io import PipeOwner, stat_identity
from .pythia_held_contract import (SCHEMA, BODY_PIN, ELF_PIN, LIMITS, owned_directory,
    source_identity, runtime_identity, check_source, error_record)
from .pythia_field_contract import blob_identity, read_exact
from .errors import WeightError, canonical, digest, loads, need


class PersistentIndexedRouter:
    def __init__(self, closure, elf, packed, profile, store, packed_reference, pack_trace_reference):
        need(blob_identity(elf) == ELF_PIN and blob_identity(packed) == BODY_PIN,
             "HELD_INPUT", "Fixed opaque ELF/body bytes differ")
        self.closure, self.elf, self.body = closure, elf, packed
        self.profile, self.store = profile, store
        self.generation, self.body_pin = "2", dict(BODY_PIN)
        self.packed_reference, self.pack_trace_reference = packed_reference, pack_trace_reference
        self.records, self.snapshots, self.io = [], [], {}
        self.attempted = self.historical_returned = 0
        self.binding_id = None
        self.poisoned, self.closed, self.accepted = False, False, False
        self.process = self.pipe = self.lock_fd = None
        self.state, self.ctypes_ns = "new", 0
        self.process_record = {"start_attempted": False, "handle_returned": False,
            "primary_terminal_received": False, "terminal_unknown": False,
            "owned_tree_empty": False, "wait4": []}
        self.root = store.root / "indexed12-held-session-v1"
        self.deadline = None
        self.finish_record = None

    def bind(self, binding_id):
        need(self.binding_id is None and type(binding_id) is str and len(binding_id) == 64,
             "HELD_BIND_ONCE", "Router requires one immutable binding")
        # A prior intent, refusal, crash or seal consumes this generation/output.
        # No inferred lack of a live PID permits a second helper invocation.
        need(not self.root.exists() and not self.root.is_symlink(),
             "HELD_GENERATION_CONSUMED", "Recover original evidence; do not recreate a helper")
        self.root.mkdir(mode=0o700, exist_ok=False)
        owned_directory(self.root)
        for name in ("inputs", "snapshots", "requests", "replies"):
            (self.root / name).mkdir(mode=0o700, exist_ok=False)
        self.lock_fd = os.open(self.root / "generation.lock", os.O_RDWR | os.O_CREAT |
            os.O_EXCL | os.O_NOFOLLOW | os.O_CLOEXEC, 0o600)
        try:
            fcntl.flock(self.lock_fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BaseException:
            os.close(self.lock_fd)
            self.lock_fd = None
            raise
        self.binding_id = binding_id
        self.deadline = time.monotonic() + LIMITS["session_seconds"]
        self.session = digest({"schema": SCHEMA, "binding_id": binding_id,
                               "output_root": str(self.root), "generation": self.generation})
        self.binding = {"schema": SCHEMA, "binding_id": binding_id, "session": self.session,
            "generation": self.generation, "elf": ELF_PIN, "body": BODY_PIN,
            "local_lock_scope": "this owned output directory in this worker",
            "external_runtime_generation_authority": False, "cross_host_lease": False,
            "retry_allowed": False, "production_activation": False}
        try:
            wire.create_json(self.root / "BINDING.json", self.binding, 65536, self.io)
            self.sources, self.source_pin = source_identity(self.io)
            self.runtime = runtime_identity(self.io)
            need(len(os.sched_getaffinity(0)) == 1,
                 "HELD_ONE_CPU", "Owner must admit a worker with one CPU affinity")
            wire.create_bytes(self.root / "inputs/router.so", self.elf, ELF_PIN["bytes"], self.io)
            wire.create_bytes(self.root / "inputs/body.bin", self.body, BODY_PIN["bytes"], self.io)
            self.state = "bound"
        except BaseException:
            self.poisoned = True
            self._release_lock()
            raise

    def _release_lock(self):
        if self.lock_fd is not None:
            fd, self.lock_fd = self.lock_fd, None
            try:
                fcntl.flock(fd, fcntl.LOCK_UN)
            finally:
                os.close(fd)

    def _within(self, code):
        need(self.deadline is not None and time.monotonic() < self.deadline,
             code, "Held session absolute deadline elapsed")

    def _start(self, request_deadline):
        need(self.state == "bound" and not self.poisoned and self.process is None,
             "HELD_START_ONCE", "Only a fresh bound generation may launch")
        self._within("HELD_START_EXPIRED")
        check_source(self.sources, self.source_pin, self.io)
        self.closure.check()
        need(runtime_identity(self.io) == self.runtime,
             "HELD_RUNTIME_CHANGED", "Interpreter identity changed")
        self.ownership = owned.enable()
        manifest = {"schema": "hepta.weight.indexed12-held-bootstrap.v1",
            "generation": self.generation, "session": self.session,
            "binding_id": self.binding_id, "source_pin": self.source_pin,
            "worker_sources": self.sources, "runtime": self.runtime,
            "output": str(self.root), "hepta_root": str(self.closure.root),
            "deadline_monotonic_ns": str(int(self.deadline * 1000000000)), "limits": LIMITS}
        mp = wire.create_json(self.root / "BOOTSTRAP_MANIFEST.json", manifest,
                              1 << 20, self.io)
        helper = Path(__file__).with_name("pythia_held_helper.py").resolve(strict=True)
        argv = [self.runtime["executable"], "-I", "-B", "-S", str(helper),
            "--output", str(self.root), "--session", self.session,
            "--manifest-sha256", mp["sha256"], "--manifest-bytes", str(mp["bytes"]),
            "--parent", str(os.getpid())]
        intent = {"binding": self.binding, "argv": argv, "manifest": mp,
                  "ownership": self.ownership, "no_retry": True,
                  "provisional_queries": 0, "external_authority": False}
        wire.create_json(self.root / "START_INTENT.json", intent, 65536, self.io)
        self.state = "starting"
        try:
            self.process_record["start_attempted"] = True
            self.process = subprocess.Popen(argv, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                stderr=subprocess.PIPE, bufsize=0, close_fds=True, start_new_session=True,
                cwd=str(self.root), env=dict(os.environ))
            self.process_record.update(handle_returned=True, pid=self.process.pid)
            self.pipe = PipeOwner(self.process, self.root, self.io, self.process_record)
            self._within("HELD_START_PREPARATION_LATE")
            prepared = self.pipe.prepare_frame(wire.bootstrap(self.session, self.source_pin),
                                                "bootstrap", self.deadline)
            deadline = min(self.deadline, request_deadline,
                           time.monotonic() + LIMITS["bootstrap_seconds"])
            self.pipe.send_prepared(prepared, deadline)
            ready, frame = self.pipe.receive("ready", deadline)
            wire.validate_ready(ready, self.session, self.source_pin, self.process.pid)
            need(time.monotonic() < deadline, "HELD_READY_LATE", "Late READY is not accepted")
            self.pipe.durable_stdout(self.deadline)
            wire.create_json(self.root / "READY.json", {"ready": ready, "frame": frame},
                             65536, self.io)
            self._within("HELD_READY_RETENTION_LATE")
            self.state = "live"
        except BaseException as error:
            self.poisoned = True
            self.abort("start_failed", error)
            if self.process_record["terminal_unknown"]:
                raise WeightError("HELD_NATIVE_UNKNOWN", "Original launch has no terminal proof") from error
            raise

    def query(self, raw, deadline):
        need(self.binding_id is not None and not self.poisoned and not self.closed and
             self.attempted < LIMITS["max_queries"],
             "HELD_ROUTER_CLOSED", "Generation is unavailable or exhausted")
        need(type(raw) is bytes and len(raw) == 512,
             "HELD_QUERY_BYTES", "Fresh hidden query must contain 512 opaque bytes")
        need(time.monotonic() < deadline, "HELD_REQUEST_LATE", "Request is already late")
        if self.state == "bound":
            self._start(deadline)
        need(self.state == "live", "HELD_NOT_LIVE", "No new query after finish or abort")
        self._within("HELD_QUERY_LATE")
        record = {"ordinal": self.attempted + 1, "binding_id": self.binding_id,
            "generation": self.generation, "query_identity": blob_identity(raw),
            "body_identity": BODY_PIN, "returned": False, "accepted": False,
            "termination_confirmed": False, "retry_allowed": False,
            "status": "preparing", "route": None, "native_wait4_cpu_seconds": None,
            "native_wait4_rss_bytes": None}
        self.records.append(record)
        start_ns = time.monotonic_ns()
        try:
            self.closure.check()
            check_source(self.sources, self.source_pin, self.io)
            qname, bname = wire.snapshot_names(record["ordinal"])
            qpath, bpath = self.root / "snapshots" / qname, self.root / "snapshots" / bname
            wire.create_bytes(qpath, raw, 512, self.io)
            wire.create_bytes(bpath, self.body, 6272, self.io)
            before = {"query": stat_identity(qpath), "body": stat_identity(bpath)}
            request = wire.query(self.session, record["ordinal"], record["query_identity"])
            wire.create_json(self.root / "requests" / ("%03d.pending.json" % record["ordinal"]),
                {"binding": self.binding, "request": request, "snapshot_before": before},
                65536, self.io)
            self.attempted += 1
            prepared = self.pipe.prepare_frame(request, "query", self.deadline)
            send_ns = time.monotonic_ns()
            communication_deadline = min(self.deadline, deadline,
                                         time.monotonic() + LIMITS["query_seconds"])
            self.pipe.send_prepared(prepared, communication_deadline)
            reply, frame = self.pipe.receive("reply", communication_deadline)
            buffers = [{"argument": 0, "kind": "readbuf", "byte_length": 512,
                        "sha256": record["query_identity"]["sha256"]},
                       {"argument": 1, "kind": "readbuf", "byte_length": 6272,
                        "sha256": BODY_PIN["sha256"]}]
            observed = wire.validate_reply(reply, self.session, self.attempted,
                                           record["query_identity"], buffers)
            reply_ns = time.monotonic_ns()
            need(reply_ns / 1000000000 < communication_deadline,
                 "HELD_REPLY_LATE", "Late decoded reply cannot choose a head")
            self.pipe.durable_stdout(self.deadline)
            after = {"query": stat_identity(qpath), "body": stat_identity(bpath)}
            need(before == after and read_exact(qpath, record["query_identity"], self.io) == raw and
                 read_exact(bpath, BODY_PIN, self.io) == self.body,
                 "HELD_QUERY_SNAPSHOT_CHANGED", "Current readbuf snapshots changed")
            self.snapshots.extend([(qpath, record["query_identity"], after["query"]),
                                   (bpath, BODY_PIN, after["body"])])
            self.ctypes_ns += observed["elapsed_ns"]
            record.update(returned=True, route=observed["route"], reason=observed["reason"],
                core_u32=observed["core_u32"], status="reply_observed_provisional",
                communication_ns=str(reply_ns - send_ns), preparation_ns=str(send_ns - start_ns),
                frame=frame, native_reply=reply, snapshot_after=after,
                pipe_write=dict(self.pipe.last_send), pipe_read=dict(self.pipe.last_receive))
            wire.create_json(self.root / "replies" / ("%03d.provisional.json" % self.attempted),
                             record, 65536, self.io)
            record["query_retention_completed_ns"] = str(time.monotonic_ns())
            self._within("HELD_QUERY_RETENTION_LATE")
            need(time.monotonic() < deadline, "HELD_REQUEST_LATE", "Retention exceeded request budget")
            return record
        except BaseException as error:
            record.update(status="failed_or_unknown", returned=False,
                          error=error_record(error, "query"))
            self.poisoned = True
            self.abort("query_failed", error)
            if self.process_record["terminal_unknown"]:
                raise WeightError("HELD_NATIVE_UNKNOWN", "Query may have executed; no retry") from error
            raise

    def _capture_evidence(self, capture_finished, cleanup_errors):
        """A file inventory is not proof that every pipe byte reached its sink."""
        pipe = self.pipe
        sinks = ({name: {"file": sink.path.name, **sink.identity(),
                         "fd_closed": sink.fd is None}
                  for name, sink in sorted(pipe.sinks.items())} if pipe is not None else {})
        reads = dict(pipe.read_counts) if pipe is not None else {}
        eof = sorted(pipe.eof) if pipe is not None else []
        capture_errors = list(pipe.capture_errors) if pipe is not None else []
        owned_errors = list(self.process_record.get("cleanup_errors", []))
        terminal_complete = (
            self.process_record.get("start_attempted") is True and
            self.process_record.get("handle_returned") is True and
            self.process_record.get("primary_terminal_received") is True and
            self.process_record.get("owned_tree_empty") is True and
            self.process_record.get("terminal_unknown") is False and
            self.process_record.get("complete_owned_cost_available") is True)
        streams_complete = bool(
            pipe is not None and capture_finished and terminal_complete and
            pipe.stdin_closed and eof == ["stderr", "stdout"] and
            set(sinks) == {"stdin", "stdout", "stderr"} and
            all(row["all_observed_bytes_retained"] and row["fd_closed"]
                for row in sinks.values()) and
            all(reads.get(name) == sinks[name]["bytes"] for name in ("stdout", "stderr")) and
            not capture_errors and not owned_errors and not cleanup_errors)
        return {"schema": "hepta.weight.held-stream-capture-evidence.v2",
                "pipe_owner_created": pipe is not None, "capture_finished": capture_finished,
                "stream_capture_complete": streams_complete,
                "terminal_and_owned_cost_complete": terminal_complete,
                "output_eof_observed": eof, "sinks": sinks, "read_counts": reads,
                "capture_errors": capture_errors, "owned_cleanup_errors": owned_errors,
                "abort_cleanup_errors": list(cleanup_errors), "io_cutoff": dict(self.io),
                "stdin_scope": "Durable prepared intentions; pipe-write counters separately record delivered bytes",
                "no_helper_started": self.process_record.get("start_attempted") is False}

    def _retain_all_raw(self):
        entries, total = [], 0
        for directory, dirs, names in os.walk(self.root, followlinks=False):
            owned_directory(directory)
            dirs.sort()
            for name in dirs:
                owned_directory(Path(directory) / name)
            for name in sorted(names):
                path = Path(directory) / name
                st = path.lstat()
                need(stat.S_ISREG(st.st_mode) and st.st_uid == os.geteuid() and
                     st.st_nlink == 1 and stat.S_IMODE(st.st_mode) == 0o600,
                     "HELD_RAW_FILE", "Raw custody entry is not an owned regular file")
                total += st.st_size
                need(total <= LIMITS["raw_retention_bytes"] and len(entries) < 400,
                     "HELD_RAW_CAP", "Complete raw custody exceeds declared bound")
                raw = path.read_bytes()
                need(len(raw) == st.st_size and stat_identity(path) ==
                     [st.st_dev, st.st_ino, st.st_size, st.st_mtime_ns, st.st_ctime_ns],
                     "HELD_RAW_CHANGED", "Raw file changed during final retention")
                info, chunks = blob_identity(raw), []
                for offset in range(0, len(raw), 1 << 20):
                    chunks.append(self.store.put_bytes(raw[offset:offset + (1 << 20)],
                        "held-native-original-byte-chunk", {"file": info, "offset": offset,
                        "relative_path": path.relative_to(self.root).as_posix(),
                        "generation": self.generation, "binding_id": self.binding_id}))
                if not raw:
                    chunks.append(self.store.put_bytes(b"", "held-native-original-byte-chunk",
                        {"file": info, "offset": 0, "relative_path": path.relative_to(self.root).as_posix(),
                         "generation": self.generation, "binding_id": self.binding_id}))
                entries.append({"path": path.relative_to(self.root).as_posix(),
                                **info, "chunks": chunks})
        return {"schema": "hepta.weight.held-raw-custody.v2", "complete": False,
                "observed_file_inventory_complete": True,
                "stream_capture_complete": False, "files": entries, "bytes": total,
                "cutoff": "Before final generation seal/abort record; that record is a separate artifact"}

    def finish(self):
        need(self.state == "live" and not self.poisoned and self.attempted >= 1,
             "HELD_FINISH_STATE", "Only a live generation with at least one query may finish")
        try:
            self._within("HELD_FINISH_LATE")
            self.state = "finishing"
            prepared = self.pipe.prepare_frame(wire.finish(self.session, self.attempted),
                                                "finish", self.deadline)
            deadline = min(self.deadline, time.monotonic() + LIMITS["finish_seconds"])
            self.pipe.send_prepared(prepared, deadline)
            self.pipe.close_stdin()
            final, frame = self.pipe.receive("final", deadline)
            wire.validate_final(final, self.session, self.ctypes_ns, self.attempted)
            self.pipe.await_exit(deadline)
            need(self.process_record.get("primary_exit_code") == 0,
                 "HELD_NONZERO_EXIT", "Helper did not exit normally")
            self.pipe.finish_capture(self.deadline)
            owned.cleanup(self.process_record, self.process, seconds=LIMITS["cleanup_seconds"])
            need(self.process_record["complete_owned_cost_available"] and
                 self.process_record["owned_tree_empty"] and
                 not self.process_record["terminal_unknown"] and not self.pipe.capture_errors and
                 len(self.process_record["wait4"]) == 1 and
                 self.process_record["wait4"][0]["pid"] == self.process.pid and
                 all(s.complete for s in self.pipe.sinks.values()),
                 "HELD_FINAL_CUSTODY", "Terminal/complete streams/owned-empty evidence is incomplete")
            for path, expected, expected_stat in self.snapshots:
                need(stat_identity(path) == expected_stat,
                     "HELD_POSTEXIT_SNAPSHOT", "Snapshot identity changed after native reply")
                read_exact(path, expected, self.io)
            self.closure.check()
            check_source(self.sources, self.source_pin, self.io)
            need(runtime_identity(self.io) == self.runtime,
                 "HELD_RUNTIME_CHANGED", "Interpreter identity changed before seal")
            self._within("HELD_FINAL_RETENTION_LATE")
            self.pipe.close()
            capture = self._capture_evidence(True, [])
            need(capture["stream_capture_complete"], "HELD_FINAL_STREAM_CAPTURE",
                 "Complete raw streams require EOF, intact closed sinks, and clean known cleanup")
            raw_custody = self._retain_all_raw()
            raw_custody.update(complete=True, stream_capture_complete=True, capture=capture,
                               live_process_may_append=False)
            self.finish_record = {"schema": "hepta.weight.held-helper-terminal.v1",
                "binding": self.binding, "final_frame": final, "frame": frame,
                "process": self.process_record, "reply_count": len(self.records),
                "ctypes_ns_sum": str(self.ctypes_ns), "accepted_queries": 0,
                "status": "helper_terminal_pending_model_seal", "termination_confirmed": True,
                "raw": raw_custody, "io_cutoff": dict(self.io)}
            self.store.put_json(self.finish_record, "held-helper-terminal")
            self.state = "helper_finalized"
            return self.finish_record
        except BaseException as error:
            self.poisoned = True
            self.abort("finish_failed", error)
            raise

    def prepare_acceptance(self, probe_receipts, budget, probe_custody):
        need(self.state == "helper_finalized" and not self.poisoned and not self.accepted,
             "HELD_SEAL_STATE", "No acceptance before helper and model finalization")
        self._within("HELD_SEAL_LATE")
        need(all(r["returned"] and r["status"] == "reply_observed_provisional"
                 for r in self.records) and len(self.records) == self.attempted,
             "HELD_PROVISIONAL_PREFIX", "Incomplete query prefix cannot be sealed")
        seal = {"schema": "hepta.weight.held-generation-seal.v1", "binding": self.binding,
            "helper_terminal": self.finish_record, "probe_receipts": probe_receipts,
            "complete_probe_custody": probe_custody,
            "budget": budget, "accepted_queries": self.attempted,
            "generation_finalized": False, "termination_confirmed": True,
            "external_runtime_generation_authority": False, "production_activation": False,
            "status": "eligible_pending_local_commit", "all_76_parent_fields_restored": True}
        # This artifact is eligible, never accepted. Only the existing Runtime
        # Dispatcher seal.done commits acceptance after response encoding succeeds.
        seal["accepted_queries"] = 0
        reference = self.store.put_json(seal, "held-generation-seal-candidate")
        self._within("HELD_SEAL_RETENTION_LATE")
        self.state = "seal_prepared"
        return {"candidate": reference, "accepted_queries": 0,
                "generation_finalized": False, "requires_durable_request_done": True}

    def mark_done_committed(self, done_identity):
        need(self.state == "seal_prepared" and not self.poisoned and not self.accepted,
             "HELD_SEAL_STATE", "Journal cannot commit an unprepared generation")
        # No new I/O here. Retain the directory lock through close, so failure to
        # send a committed response never opens a second local generation.
        self.done_identity = dict(done_identity)
        self.accepted, self.closed, self.state = True, True, "sealed"

    def abort(self, reason, error=None):
        if self.state in ("aborted", "sealed"):
            return self.finish_record
        self.poisoned = True
        errors = []
        capture_finished = False
        if self.process_record["start_attempted"]:
            cleanup_deadline = time.monotonic() + LIMITS["cleanup_seconds"]
            try:
                if self.pipe is not None:
                    self.pipe.close_stdin()
            except BaseException as exc:
                errors.append(error_record(exc, "abort_stdin_close"))
            try:
                owned.cleanup(self.process_record, self.process,
                              seconds=max(0, cleanup_deadline - time.monotonic()))
            except BaseException as exc:
                errors.append(error_record(exc, "abort_owned_cleanup"))
            if (not self.process_record.get("handle_returned") or
                    not self.process_record.get("primary_terminal_received") or
                    not self.process_record.get("owned_tree_empty")):
                self.process_record["terminal_unknown"] = True
            try:
                if self.pipe is not None:
                    self.pipe.finish_capture(cleanup_deadline)
                    capture_finished = True
            except BaseException as exc:
                errors.append(error_record(exc, "abort_cleanup"))
            finally:
                if self.pipe is not None:
                    try:
                        self.pipe.close()
                    except BaseException as exc:
                        errors.append(error_record(exc, "abort_pipe_close"))
        else:
            self.process_record.update(terminal_unknown=False, owned_tree_empty=True)
        capture = self._capture_evidence(capture_finished, errors)
        result = {"schema": "hepta.weight.held-generation-abort.v2", "binding_id": self.binding_id,
            "reason": reason, "primary_error": error_record(error, reason) if error else None,
            "process": self.process_record, "cleanup_errors": errors,
            "accepted_queries": 0, "provisional_queries": sum(r["returned"] for r in self.records),
            "termination_confirmed": self.process_record.get("primary_terminal_received", False),
            "terminal_unknown": self.process_record["terminal_unknown"],
            "retry_allowed": False, "raw_retention_complete": False,
            "observed_file_inventory_complete": False,
            "stream_capture_complete": capture["stream_capture_complete"], "capture": capture}
        try:
            result["raw"] = self._retain_all_raw()
            result["observed_file_inventory_complete"] = True
            result["raw_retention_complete"] = capture["stream_capture_complete"]
            result["raw"].update(complete=result["raw_retention_complete"],
                stream_capture_complete=capture["stream_capture_complete"], capture=capture,
                live_process_may_append=bool(self.process_record["terminal_unknown"]))
        except BaseException as exc:
            result["retention_error"] = error_record(exc, "abort_raw_retention")
        try:
            self.store.put_json(result, "held-generation-abort")
            if self.binding_id is not None:
                wire.create_json(self.root / "GENERATION_ABORT.json", result, 1 << 20, self.io)
        finally:
            self.finish_record, self.closed, self.state = result, True, "aborted"
            self._release_lock()
        return result
