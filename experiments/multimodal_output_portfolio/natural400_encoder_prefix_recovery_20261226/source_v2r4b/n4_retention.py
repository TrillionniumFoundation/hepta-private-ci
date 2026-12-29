"""Pure-research grouped retention: written, recorded and durable are distinct."""
from dataclasses import fields, is_dataclass
from fractions import Fraction
import hashlib
import io
import os
from pathlib import Path
import struct
import time
from types import ModuleType
import numpy as np
import n4_fraction
from n4_return_pack import (
    CAPTURE, EVENT, FILE, MAX_CAPTURES, MAX_RECORDS, MAX_TOTAL_RECORDS,
    MAX_META, PURE_PROFILE, FrameLog, admit_name, compact, content_key)

TAIL_EVENT_RESERVE = 1 << 20


def write_complete(path, raw):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    failure = None
    try:
        view = memoryview(raw)
        while view:
            n = os.write(fd, view)
            if type(n) is not int or not 0 < n <= len(view):
                raise OSError("Non-progressing or invalid metadata write")
            view = view[n:]
        os.fsync(fd)
    except BaseException as error:
        failure = error
    finally:
        try: os.close(fd)
        except BaseException as error:
            if failure is None: failure = error
    if failure is not None:
        raise failure
    if path.read_bytes() != raw:
        raise OSError("Metadata bytes failed readback")


def encoded(value):
    return compact(value)


def sync_directory(path, sync=os.fsync):
    fd=os.open(path,os.O_RDONLY|os.O_DIRECTORY)
    try:sync(fd)
    finally:os.close(fd)


def publish_checkpoint(path, raw, *, write, sync):
    """Create-only atomic name publication; partial originals remain on failure."""
    path=Path(path);temporary=path.with_name("."+path.name+".pending")
    if path.exists() or path.is_symlink():
        raise FileExistsError("Checkpoint is create-only and may be published only once")
    fd=os.open(temporary,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
    failure=None
    try:
        view=memoryview(raw)
        while view:
            n=write(fd,view)
            if type(n) is not int or not 0<n<=len(view):raise OSError("Invalid checkpoint write")
            view=view[n:]
        sync(fd)
    except BaseException as error:failure=error
    finally:
        try:os.close(fd)
        except BaseException as error:
            if failure is None:failure=error
    if failure is not None:raise failure
    if temporary.read_bytes()!=raw:raise OSError("Checkpoint staging readback differs")
    # Atomic no-replace publication; remove the duplicate so final nlink is one.
    os.link(temporary,path,follow_symlinks=False)
    os.unlink(temporary)
    sync_directory(path.parent,sync)
    if path.read_bytes()!=raw:raise OSError("Published checkpoint readback differs")
    if path.stat().st_nlink!=1:raise OSError("Final checkpoint must have one link")
    return {"name":path.name,"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}


class Store:
    def __init__(self, root, *, pure_profile, seconds=90.0, raw_cap=256 << 20):
        if pure_profile != PURE_PROFILE:
            raise ValueError("Explicit pure-research group-commit profile required")
        self.pure_profile = pure_profile
        if type(raw_cap) is not int or not 1 <= raw_cap <= 3 << 30:
            raise ValueError("Declared raw cap must be between one byte and 3 GiB")
        if type(seconds) not in (int, float) or not 0 < seconds <= 3600:
            raise ValueError("Positive bounded cooperative seconds required")
        self.root = Path(root)
        self.root.mkdir(parents=False, exist_ok=False)
        self.deadline = time.monotonic() + seconds
        self.cap = raw_cap
        self.sequence = self.capture_sequence = self.captures_retained = 0
        # Only acknowledged contents are published in these two dictionaries.
        self.records = {}
        self.array_cache = {}
        self.pending_records = {}
        self.pending_array_cache = {}
        self.pending_frames = {}
        self.promoted_frame_sequence = 0
        self.capture_status = {}
        self.captures_recorded = self.events_recorded = self.events_durable = 0
        self.failed_frames_recorded = self.failed_frames_durable = 0
        self.last_durable_return_sha256 = None
        self.close_attempted = False
        self.close_error = None
        self.close_report = None
        self.storage_timing = {}
        self._checkpoint_write,self._checkpoint_sync=os.write,os.fsync
        self.names = set()
        self.last_return_sha256 = None
        self.failed = False
        self.failure_retention_errors = []
        self._measure("store_parent_directory_fsync",sync_directory,self.root.parent)
        self.writer = FrameLog(self.root / FILE)
        self.bytes = self.writer.written
        self.tail_event_bytes = 0

    def _measure(self, label, function, *args):
        row = self.storage_timing.setdefault(label, {"attempted": 0, "returned": 0,
            "failed": 0, "wall_seconds": 0.0, "cpu_seconds": 0.0})
        row["attempted"] += 1
        wall, cpu = time.monotonic(), time.process_time()
        try:
            value = function(*args)
        except BaseException:
            row["failed"] += 1
            raise
        else:
            row["returned"] += 1
            return value
        finally:
            row["wall_seconds"] += time.monotonic() - wall
            row["cpu_seconds"] += time.process_time() - cpu

    def timing_report(self):
        self._promote_acknowledged()
        return {"schema": "hepta.natural400.storage-timing.v4",
            "capture_sequence": self.capture_sequence,
            "captures_recorded": self.captures_recorded,
            "captures_retained": self.captures_retained,
            "events_recorded": self.events_recorded, "events_durable": self.events_durable,
            "array_cache_entries": len(self.array_cache),
            "pending_array_cache_entries": len(self.pending_array_cache),
            "pending_content_records": len(self.pending_records),
            "group_frontier": self.writer.frontier(),
            "physical_bytes_observed": self.bytes,
            "store_failed": self.failed, "writer_poisoned": self.writer.poisoned,
            "writer_closed": self.writer.closed,
            "array_operations": {k: dict(v) for k, v in self.storage_timing.items()},
            "frame_operations": {k: dict(v) for k, v in self.writer.timing.items()},
            "group_fsync_attempted": self.writer.sync_attempts,
            "group_fsync_returned": self.writer.sync_returned,
            "frames_acknowledged": self.writer.frames_acknowledged,
            "measurement_scope": "Timers are observed elapsed/CPU, not an explanation of scheduler or device waits.",
            "timing_layers_overlap": "Array/write timings are included in capture precommit; do not add nested layers."}

    def _promote_acknowledged(self):
        acknowledged = self.writer.frames_acknowledged
        if acknowledged == self.promoted_frame_sequence:
            return
        if acknowledged < self.promoted_frame_sequence:
            raise OSError("Durable frontier cannot move backwards")
        for key, (length, sequence) in list(self.pending_records.items()):
            if sequence <= acknowledged:
                self.records[key] = length
                del self.pending_records[key]
        for key, (content, length, sequence) in list(self.pending_array_cache.items()):
            if sequence <= acknowledged:
                if self.records.get(content) != length:
                    raise OSError("Durable array cache lacks acknowledged content")
                self.array_cache[key] = (content, length)
                del self.pending_array_cache[key]
        for sequence in sorted(self.pending_frames):
            if sequence > acknowledged:
                break
            row = self.pending_frames.pop(sequence)
            if row["kind"] == EVENT:
                self.events_durable += 1
            elif row["status"] == "complete":
                self.captures_retained += 1
                self.last_durable_return_sha256 = row["manifest_sha256"]
                self.capture_status[row["name"]]["durable"] = True
            else:
                self.failed_frames_durable += 1
        self.promoted_frame_sequence = acknowledged

    def capture_descriptor(self, name):
        self._promote_acknowledged()
        row = self.capture_status.get(name)
        return None if row is None else dict(row)

    def _record_length(self, key, local):
        self._promote_acknowledged()
        if key in local:
            return local[key]
        if key in self.records:
            return self.records[key]
        row = self.pending_records.get(key)
        if row is None:
            return None
        length, sequence = row
        if not self.writer.frames_acknowledged < sequence <= self.writer.frames_completed:
            raise OSError("Pending content is outside the current unacknowledged prefix")
        return length

    def _cached_array(self, key, local):
        self._promote_acknowledged()
        if key in local:
            return local[key]
        if key in self.array_cache:
            return self.array_cache[key]
        row = self.pending_array_cache.get(key)
        if row is None:
            return None
        content, length, sequence = row
        if not self.writer.frames_acknowledged < sequence <= self.writer.frames_completed:
            raise OSError("Pending array cache is outside the unacknowledged prefix")
        return content, length

    def _after_complete_frame(self):
        try:
            self.writer.maybe_flush()
        finally:
            self._promote_acknowledged()
            self._refresh()

    def flush(self, reason="explicit_pure_research_boundary"):
        try:
            return self.writer.flush(reason)
        except BaseException as error:
            self._failure("group_flush", reason, None, error)
            raise
        finally:
            self._promote_acknowledged()
            self._refresh()

    def _checkpoint_document(self, schema, error=None):
        self._promote_acknowledged()
        frontier = self.writer.frontier()
        complete = (error is None and not self.failed and not self.writer.poisoned
            and not self.writer.open_frame and not self.writer.pending
            and self.writer.frames_acknowledged == self.writer.frames_completed
            and self.writer.whole_file_sha256 is not None)
        return {"schema": schema, "pure_profile": self.pure_profile,
            "status": "ACKNOWLEDGED_COMPLETE" if complete else "FAILED_OR_UNACKNOWLEDGED",
            "file": {"name": FILE, "bytes": self.writer.written,
                     "sha256": self.writer.whole_file_sha256},
            "frontier": frontier, "groups": [dict(x) for x in self.writer.groups],
            "captures_recorded": self.captures_recorded, "captures_durable": self.captures_retained,
            "events_recorded": self.events_recorded, "events_durable": self.events_durable,
            "failed_frames_recorded": self.failed_frames_recorded,
            "failed_frames_durable": self.failed_frames_durable,
            "pending_content_records": len(self.pending_records),
            "pending_array_cache_entries": len(self.pending_array_cache),
            "pending_capture_names": [name for name, row in self.capture_status.items() if not row["durable"]],
            "storage_failed": self.failed,
            "error": None if error is None else {"type": type(error).__name__, "message": str(error)},
            "attestation_scope": "Actual writer source-bound sync/readback returns; file framing alone is not durability.",
            "abrupt_process_loss_without_checkpoint": "No durable frontier may be inferred from complete tail frames."}

    def readback_checkpoint(self):
        """Exactly one create-only checkpoint per Store; further appends stale it."""
        # No next-computation deadline gate: paid returns must be finalized first.
        try:
            self.flush("before_complete_typed_readback")
            self._measure("checkpoint_full_readback", self.writer.verify_all)
            row = self._checkpoint_document("hepta.pure-group-readback-checkpoint.v4")
            if row["status"] != "ACKNOWLEDGED_COMPLETE":
                raise OSError("A successful readback checkpoint needs the full durable prefix")
            raw = compact(row)
            if len(raw) > MAX_META:
                raise ValueError("Checkpoint metadata bound")
            self._measure("checkpoint_atomic_publication",lambda:publish_checkpoint(
                self.root/"READBACK_CHECKPOINT.json",raw,
                write=self._checkpoint_write,sync=self._checkpoint_sync))
            return row
        except BaseException as error:
            self._failure("readback_checkpoint", "READBACK_CHECKPOINT", None, error)
            raise

    def _refresh(self):
        self.bytes = max(self.writer.written, (self.root / FILE).stat().st_size)

    def gate(self):
        if (self.failed or self.writer.poisoned or self.writer.closed
                or time.monotonic() >= self.deadline or self.bytes >= self.cap):
            raise RuntimeError("Cooperative or failed-storage boundary before next operation")

    def _failure(self, stage, name, completed_call, error):
        self.failed = True
        try: self._refresh()
        except BaseException as secondary:
            self.failure_retention_errors.append({"stage": "size", "error": repr(secondary)})
        row = {"schema": "hepta.natural400.aggregate-storage-failure.v2",
               "stage": stage, "name": name, "capture_sequence": self.capture_sequence,
               "computation_returned": completed_call,
               "capture_retained_acknowledged": self.captures_retained,
               "captures_recorded": self.captures_recorded,
               "group_frontier": self.writer.frontier(),
               "pending_content_records": len(self.pending_records),
               "pending_array_cache_entries": len(self.pending_array_cache),
               "error": {"type": type(error).__name__, "message": str(error)},
               "frame_poisoned": self.writer.poisoned, "physical_bytes_observed": self.bytes,
               "last_return_sha256": self.last_return_sha256,
               "frame_fsync_attempted": self.writer.sync_attempts,
               "frame_fsync_returned": self.writer.sync_returned,
               "acknowledged_frames": self.writer.frames_acknowledged}
        try:
            path = self.root / "STORAGE_FAILURE.json"
            if not path.exists():
                write_complete(path, compact(row))
        except BaseException as secondary:
            self.failure_retention_errors.append({"stage": "failure_marker", "error": repr(secondary)})

    def event(self, tag, data):
        if type(tag) is not str or not tag or len(tag) > 256:
            raise ValueError("Bounded event tag required")
        self.sequence += 1
        begin = {"event_sequence": self.sequence, "tag": tag, "data": data}
        estimate = len(compact(begin)) + 4096
        if self.bytes >= self.cap and self.tail_event_bytes + estimate > TAIL_EVENT_RESERVE:
            raise RuntimeError("Post-cap event reserve exhausted")
        before = self.writer.written
        try:
            self.writer.begin(EVENT, begin)
            manifest, receipt = self.writer.finish({"schema": "hepta.natural400.event-commit.v2",
                                "status": "complete", "event_sequence": self.sequence})
            self.events_recorded += 1
            self.pending_frames[receipt["frame_sequence"]] = {"kind": EVENT, "status": "complete"}
            self._after_complete_frame()
        except BaseException as error:
            self._failure("event", tag, None, error)
            raise
        finally:
            self._refresh()
        if self.bytes > self.cap:
            self.tail_event_bytes += self.bytes - max(before, self.cap)
            if before < self.cap:
                self.failed = True
                raise RuntimeError("Event retained but raw cap crossed before the next operation")

    def capture(self, name, value, *, completed_call=None):
        admit_name(name)
        if self.failed or name in self.names or self.capture_sequence >= MAX_CAPTURES:
            raise RuntimeError("Failed store, duplicate name or capture-count bound")
        wall, cpu = time.monotonic(), time.process_time()
        self.capture_sequence += 1
        self.names.add(name)
        begin = {"capture_sequence": self.capture_sequence, "name": name,
                 "computation_returned": completed_call,
                 "role": "actual_capture_begin_not_a_success_ack"}
        pending, seen, nodes = {}, {}, []
        pending_arrays = {}
        array_count = reused = 0
        array_keys = set()

        def intern(kind, raw):
            nonlocal reused
            key = content_key(kind, raw)
            prior = self._record_length(key, pending)
            if prior is not None:
                if prior != len(raw):
                    raise OSError("Content identity has inconsistent length")
                reused += 1
            else:
                if len(self.records) + len(self.pending_records) + len(pending) >= MAX_TOTAL_RECORDS:
                    raise ValueError("Total content-index bound exceeded")
                self.writer.append(kind, raw)
                pending[key] = len(raw)
            return key

        def array_content(x):
            nonlocal reused
            # Only exact unstructured metadata-free C-order F64 words use this
            # cache. No object id, writeable flag, or claimed owner seal is trusted.
            eligible = (x.dtype == np.dtype("<f8") and x.dtype.metadata is None
                        and x.dtype.fields is None and x.flags.c_contiguous)
            if eligible:
                def read_words():
                    raw_words = x.tobytes(order="C")
                    return raw_words, hashlib.sha256(raw_words).hexdigest()
                raw_words, word_sha = self._measure("fresh_F64_words_and_hash", read_words)
                word_key = (x.dtype.str, tuple(x.shape), word_sha)
                prior = self._cached_array(word_key, pending_arrays)
                if prior is not None:
                    key, length = prior
                    if self._record_length(key, pending) != length:
                        raise OSError("Array cache must reference durable, current-group or current-frame content")
                    reused += 1
                    row = self.storage_timing.setdefault("npy_cache_hit", {"attempted": 0,
                        "returned": 0, "failed": 0, "wall_seconds": 0.0, "cpu_seconds": 0.0})
                    row["attempted"] += 1; row["returned"] += 1
                    return key, length
                # Serialize the very words just hashed, rather than read the
                # mutable caller array a second time.
                saved = np.frombuffer(raw_words, dtype="<f8").reshape(x.shape)
            else:
                word_key, saved = None, x
            def serialize():
                stream = io.BytesIO()
                np.save(stream, saved, allow_pickle=False)
                return stream.getvalue()
            raw = self._measure("numpy_save", serialize)
            key = intern("npy", raw)
            if word_key is not None:
                pending_arrays[word_key] = (key, len(raw))
            return key, len(raw)

        def walk(x, depth=0):
            nonlocal array_count
            if depth > 256:
                raise ValueError("Typed graph recursion bound")
            if type(x) is Fraction:
                return n4_fraction.encode(x)
            if isinstance(x, Fraction):
                raise TypeError("Fraction subclasses cannot be retained")
            if x is None or type(x) in (str, bool, int):
                return x
            if type(x) is bytes:
                return {"python_bytes": intern("bytes", x), "length": len(x)}
            if type(x) is float:
                return {"python_float_hex": x.hex(),
                        "ieee754_le_hex": struct.pack("<d", x).hex()}
            if isinstance(x, ModuleType):
                filename = getattr(x, "__file__", None)
                return {"module": x.__name__, "source_file": filename,
                        "sha256": None if filename is None else
                        hashlib.sha256(Path(filename).read_bytes()).hexdigest()}
            if isinstance(x, np.generic):
                if x.dtype.hasobject or x.dtype.fields is not None:
                    raise TypeError("Object/structured NumPy scalar outside this profile")
                return {"numpy_scalar_dtype": x.dtype.str, "raw_hex": x.tobytes().hex()}
            if isinstance(x, (np.ndarray, dict, tuple, list)) or is_dataclass(x) or hasattr(x, "__dict__"):
                identity = id(x)
                if identity in seen:
                    return {"object_ref": seen[identity]}
                if len(nodes) >= MAX_RECORDS:
                    raise ValueError("Typed object graph bound exceeded")
                token = len(nodes)
                seen[identity] = token
                nodes.append(None)
                if type(x) is np.ndarray:
                    if x.dtype.hasobject:
                        raise TypeError("Object array cannot be retained")
                    key, raw_length = array_content(x)
                    array_count += 1
                    array_keys.add(key)
                    row = {"kind": "array", "content": key, "bytes": raw_length,
                           "dtype": x.dtype.str, "shape": list(x.shape)}
                elif type(x) is dict:
                    row = {"kind": "dict", "items": [[walk(k, depth + 1), walk(v, depth + 1)]
                                                    for k, v in x.items()]}
                elif type(x) in (tuple, list):
                    row = {"kind": type(x).__name__, "items": [walk(v, depth + 1) for v in x]}
                else:
                    values = ({field.name: getattr(x, field.name) for field in fields(x)}
                              if is_dataclass(x) else vars(x))
                    row = {"kind": "class",
                           "class": type(x).__module__ + "." + type(x).__qualname__,
                           "fields": [[k, walk(v, depth + 1)] for k, v in values.items()]}
                nodes[token] = intern("node", compact(row))
                return {"object_ref": token}
            raise TypeError("Unsupported returned value type: " + str(type(x)))

        try:
            self.writer.begin(CAPTURE, begin)
            root = walk(value)
            graph = intern("graph", compact({"root": root, "nodes": nodes}))
            manifest, receipt = self.writer.finish({
                "schema": "hepta.natural400.return.v2", "status": "complete",
                "name": name, "capture_sequence": self.capture_sequence, "graph": graph,
                "reused_content_records": reused, "array_objects": array_count,
                "unique_array_contents": len(array_keys),
                "previous_return_sha256": self.last_return_sha256,
                "capture_before_commit_wall_seconds": time.monotonic() - wall,
                "capture_before_commit_process_cpu_seconds": time.process_time() - cpu})
            sequence = receipt["frame_sequence"]
            self.pending_records.update({key: (length, sequence) for key, length in pending.items()})
            self.pending_array_cache.update({key: (*row, sequence) for key, row in pending_arrays.items()})
            self.pending_frames[sequence] = {"kind": CAPTURE, "status": "complete", "name": name,
                                            "manifest_sha256": receipt["manifest_sha256"]}
            self.capture_status[name] = {"name": name, "frame_sequence": sequence,
                "recorded": True, "durable": False, "receipt": dict(receipt)}
            self.last_return_sha256 = receipt["manifest_sha256"]
            self.captures_recorded += 1
            # Install provisional keys before a size/count boundary can ACK them.
            self._after_complete_frame()
        except BaseException as error:
            # On logical failure retain already written content in a failed frame.
            # On I/O failure preserve the actual unfinished tail without appending.
            if self.writer.open_frame and not self.writer.poisoned:
                try:
                    failed_manifest, failed_receipt = self.writer.finish({"schema": "hepta.natural400.return.v2",
                        "status": "failed", "name": name, "capture_sequence": self.capture_sequence,
                        "previous_return_sha256": self.last_return_sha256,
                        "error": {"type": type(error).__name__, "message": str(error)},
                        "partial_nodes_seen": len(nodes), "array_objects_seen": array_count,
                        "partial_raw_contents": len(pending), "complete_graph_available": False})
                    self.failed_frames_recorded += 1
                    self.pending_frames[failed_receipt["frame_sequence"]] = {"kind": CAPTURE, "status": "failed"}
                except BaseException as secondary:
                    self.failure_retention_errors.append({"stage": "failed_frame",
                                                         "error": repr(secondary)})
            self._failure("capture", name, completed_call, error)
            raise
        self._refresh()
        # A structurally complete return may still belong to a pending group.
        # No caller may equate this successful append with durable retention.
        if self.bytes > self.cap:
            self.event("cap_crossed_after_retention", {"name": name, "cap": self.cap,
                "complete_return_recorded": True,
                "durable": self.capture_descriptor(name)["durable"],
                "capture_sequence": self.capture_sequence})
            self.failed = True
            raise RuntimeError("Completed return recorded; next computation prohibited until finalization")

    def close(self):
        if self.close_attempted:
            if self.close_error is not None:
                raise OSError("Previous group close failed; no automatic retry")
            return self.close_report
        self.close_attempted = True
        failure = None
        try:
            self.writer.close()
        except BaseException as error:
            failure = error
            self._failure("close", "GROUP_CLOSE", None, error)
        finally:
            self._promote_acknowledged()
            self._refresh()
        if failure is None and self.failed:
            failure = OSError("Earlier storage failure remains fatal after prefix finalization")
        row = self._checkpoint_document("hepta.pure-group-close.v4", failure)
        try:
            raw = compact(row)
            if len(raw) > MAX_META:
                raise ValueError("Close metadata bound")
            self._measure("close_atomic_publication",lambda:publish_checkpoint(
                self.root/"GROUP_CLOSE.json",raw,
                write=self._checkpoint_write,sync=self._checkpoint_sync))
        except BaseException as error:
            self._failure("close_metadata_publication", "GROUP_CLOSE", None, error)
            if failure is None:
                failure = error
            else:
                self.failure_retention_errors.append({"stage": "group_close_marker", "error": repr(error)})
        self.close_report = row if failure is None else self._checkpoint_document("hepta.pure-group-close.v4",failure)
        self.close_error = failure
        if failure is not None:
            raise failure
        return row
