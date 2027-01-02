"""Lossless canonical JSON string-token storage inside the original Evidence limits.
Every emitted reference rereads and compares its full completed token.
Durability is established separately by a data-first batch commit marker.
Binary payloads and RESULT.private.json keep their original byte format.
"""
import hashlib
import os
import re
import stat
from . import evidence_decode as D
from . import durability_batch as B

TOKEN = re.compile(rb'"(?:[^"\\]|\\.)*"')
CHUNK_TARGET = 262144
MAX_CHECKPOINTS = 64
MAX_PERFORMANCE_SNAPSHOTS = 18
BATCH_LOGICAL_CALLS = 128
BATCH_ATTEMPT_BYTES = 1 << 20
BARRIER_LABELS = frozenset((
    "fixtures_acceptance", "shared_acceptance", "DIRECT_acceptance", "BP_acceptance",
))

class DurableTokenEvidence:
    def __init__(self, control, root, encoder, observer=None):
        self.C, self.encoder, self.metrics = control, encoder, observer
        self.base = B.JournalBatch(control, root, self._encode_value, observer)
        self.index, self.locations = {}, []
        self.object_fd = None
        self.object_chunk = self.object_size = 0
        self.object_name = None
        self.object_dirty = False
        self.fsynced_token_frontier = 0
        self.committed_token_frontier = 0
        self.committed_journal_frontier = 0
        self.complete_logical_calls = self.committed_logical_calls = 0
        self.committed_attempt_bytes = 0
        self.performance_ordinal = 0
        self.pending_objects = {}
        self.object_hash = None
        self.poisoned = False
        self.poison_reason = None
        self.abort_errors = []
        self.checkpoint_ordinal = 0
        self.previous_checkpoint = None
        self.checkpointed = set()
        self.closed = False
        self.counts = {k: 0 for k in (
            "logical_encodes_attempted","logical_encodes_returned","logical_bytes",
            "encoded_bytes","object_records_attempted","object_records_returned",
            "object_raw_bytes","object_file_bytes","object_read_calls",
            "object_read_bytes","references_attempted","references_verified",
            "reconstructed_logical_records","checkpoint_attempts","checkpoint_returns",
            "object_flush_attempts","object_flush_returns","clean_flush_calls_skipped",
            "public_operations_returned","barrier_attempts","barrier_returns",
            "empty_barriers_skipped")}

    def _call(self, kind, operation, *args, **kwargs):
        return self.C.observed_io(self.metrics, kind, operation, *args, **kwargs)

    def _encode_value(self, value):
        raw = self._call("token_serialize", self.encoder, value)
        return self._call("token_encode_restore", self._encode, raw)

    def _flush_objects(self):
        # All token files are closed and exact-byte checked before any commit.
        self.C.need(self.object_fd is None, "BATCH_OBJECTS_CLOSED_BEFORE_SYNC")
        if not self.pending_objects:
            self.counts["clean_flush_calls_skipped"] += 1
        for name, (expected, closed_identity) in self.pending_objects.items():
            self.counts["object_flush_attempts"] += 1
            B.sync_closed_file(self.C, self.base.root, name, expected,
                              closed_identity, self.metrics, "token_fsync")
            self.counts["object_flush_returns"] += 1

    def _close_objects(self):
        if self.object_fd is None:
            return
        fd, self.object_fd = self.object_fd, None
        try:
            before = os.fstat(fd)
            self.C.need(stat.S_ISREG(before.st_mode) and before.st_nlink == 1
                        and before.st_size == self.object_size,
                        "TOKEN_COMPLETE_FILE_CLOSE_SIZE")
            if self.locations and self.locations[-1][1] == self.object_name:
                self.C.need((before.st_dev,before.st_ino) == self.locations[-1][-2:],
                            "TOKEN_COMPLETE_FILE_CLOSE_IDENTITY")
        finally:
            os.close(fd)
        expected = {"bytes":self.object_size,"sha256":self.object_hash.hexdigest()}
        self._call("token_close_readback", self.C.read,
                   self.base.root/self.object_name, expected,
                   self.C.RESOURCE["science_file_bytes"])
        named = (self.base.root/self.object_name).lstat()
        self.C.need(B.identity(before) == B.identity(named), "TOKEN_CLOSED_STABLE")
        self.base.written[self.object_name] = expected
        self.pending_objects[self.object_name] = (expected,B.identity(named))
        self.object_dirty = False

    def _read_object(self, ordinal):
        self.C.need(type(ordinal) is int
                    and 0 <= ordinal < len(self.locations),
                    "TOKEN_PREVIOUSLY_COMPLETE_ORDINAL")
        location = self.locations[ordinal]
        identity, name, offset, size, record_sha, dev, ino = location
        path = self.base.root/name
        fd = os.open(path, os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK)
        self.counts["object_read_calls"] += 1
        try:
            before = os.fstat(fd)
            self.C.need(identity == ordinal and stat.S_ISREG(before.st_mode)
                 and before.st_nlink == 1 and (before.st_dev,before.st_ino) == (dev,ino)
                 and offset >= 0 and offset+size <= before.st_size
                 and before.st_size <= self.C.RESOURCE["science_file_bytes"],
                 "TOKEN_COMPLETE_VISIBLE_LOCATION")
            chunks, read_count = [], 0
            while read_count < size:
                block = os.pread(fd, min(65536,size-read_count), offset+read_count)
                self.C.need(bool(block), "TOKEN_READ_PROGRESS")
                chunks.append(block)
                read_count += len(block)
                self.counts["object_read_bytes"] += len(block)
            after, named = os.fstat(fd), path.lstat()
            keys = ("st_dev","st_ino","st_size","st_mtime_ns","st_ctime_ns","st_mode","st_nlink")
            self.C.need(all(getattr(before,k)==getattr(after,k)==getattr(named,k)
                            for k in keys), "TOKEN_STABLE_SEGMENT_READ")
            record = b"".join(chunks)
            self.C.need(len(record) == size
                        and hashlib.sha256(record).hexdigest() == record_sha,
                        "TOKEN_COMPLETE_RECORD_IDENTITY")
            return D.decode_object(record, ordinal)
        finally:
            os.close(fd)

    def _intern(self, token):
        digest = hashlib.sha256(token).hexdigest()
        if digest in self.index:
            return self.index[digest]
        self.C.need(len(self.locations) < D.MAX_TOKENS, "TOKEN_UNIQUE_COUNT_CAP")
        ordinal = len(self.locations)
        self.counts["object_records_attempted"] += 1
        record = self._call("token_serialize", self.C.json_bytes,
                            {"id":ordinal,"raw_ascii":token.decode("ascii"),
                             "sha256":digest,"bytes":len(token)})
        self.C.need(len(record) <= self.C.RESOURCE["science_file_bytes"],
                    "TOKEN_RECORD_PHYSICAL_CAP")
        new_chunk = self.object_fd is None or self.object_size+len(record) > CHUNK_TARGET
        self.base._reserve(len(record), new_chunk)
        if new_chunk:
            self._close_objects()
        self.base._charge(len(record), new_chunk)
        if new_chunk:
            self.object_chunk += 1
            self.object_name = "TOKENS_%03d.private.jsonl" % self.object_chunk
            self.object_size = 0
            self.object_fd = os.open(self.base.root/self.object_name,
                os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
            self.object_hash = hashlib.sha256()
        offset = self.object_size
        view = memoryview(record)
        self.object_dirty = True
        while view:
            count = self._call("token_write", os.write, self.object_fd, view)
            self.C.need(count > 0, "TOKEN_WRITE_PROGRESS")
            view = view[count:]
            self.object_size += count
            self.counts["object_file_bytes"] += count
        bound = os.fstat(self.object_fd)
        self.C.need(bound.st_size == self.object_size and stat.S_ISREG(bound.st_mode)
                    and bound.st_nlink == 1, "TOKEN_STAGED_RECORD_SIZE")
        self.object_hash.update(record)
        self.locations.append((ordinal,self.object_name,offset,len(record),
            hashlib.sha256(record).hexdigest(),bound.st_dev,bound.st_ino))
        self.index[digest] = ordinal
        self.counts["object_records_returned"] += 1
        self.counts["object_raw_bytes"] += len(token)
        if self.object_size >= CHUNK_TARGET:
            self._close_objects()
        return ordinal

    def _encode(self, raw, preserve_raw=False):
        self.C.need(not self.closed and type(raw) is bytes
                    and len(raw) <= self.C.RESOURCE["science_file_bytes"],
                    "TOKEN_LOGICAL_RECORD_CAP")
        self.C.need(not self.poisoned, "NO_ENCODING_AFTER_BATCH_FAILURE")
        self.counts["logical_encodes_attempted"] += 1
        value = D.parse(raw)
        self.C.need(D.canonical(value) == raw, "TOKEN_ORIGINAL_CANONICAL_BYTES")
        self.C.need(not (type(value) is dict and value.get("schema") == D.SCHEMA),
                    "TOKEN_RESERVED_ENVELOPE_SCHEMA")
        segments, expected, position = [], [], 0
        if not preserve_raw:
            for match in TOKEN.finditer(raw):
                token = match.group(0)
                if len(token) < D.MIN_TOKEN_BYTES:
                    continue
                if match.start() > position:
                    segments.append(raw[position:match.start()].decode("ascii"))
                ordinal = self._intern(token)
                segments.append(ordinal)
                expected.append((ordinal,token))
                position = match.end()
        if not expected:
            packed = raw
        else:
            if position < len(raw):
                segments.append(raw[position:].decode("ascii"))
            self.C.need(len(segments) <= D.MAX_SEGMENTS, "TOKEN_SEGMENT_COUNT")
            packed = self.C.json_bytes({"schema":D.SCHEMA,"logical_bytes":len(raw),
                "logical_sha256":hashlib.sha256(raw).hexdigest(),"segments":segments})
            self.C.need(len(packed) <= self.C.RESOURCE["science_file_bytes"],
                        "TOKEN_ENVELOPE_PHYSICAL_CAP")
            # These are complete, exact visible token bytes. They are NOT claimed
            # durable until the separate data-first checkpoint commit returns.
            # Every occurrence still invokes the original full-file segment reader.
            next_reference = 0
            def get_object(ordinal):
                nonlocal next_reference
                self.counts["references_attempted"] += 1
                self.C.need(next_reference < len(expected)
                            and ordinal == expected[next_reference][0],
                            "TOKEN_EXACT_REFERENCE_ORDER")
                token = self._call("token_reference_read", self._read_object, ordinal)
                self.C.need(token == expected[next_reference][1],
                            "TOKEN_REFERENCE_EXACT_SAME_BYTES")
                next_reference += 1
                self.counts["references_verified"] += 1
                return token
            self.C.need(D.restore(packed,get_object) == raw
                        and next_reference == len(expected),
                        "TOKEN_FULL_LOGICAL_BYTE_RECONSTRUCTION")
            self.counts["reconstructed_logical_records"] += 1
        self.counts["logical_encodes_returned"] += 1
        self.counts["logical_bytes"] += len(raw)
        self.counts["encoded_bytes"] += len(packed)
        return packed

    def _abort_handles(self):
        if self.object_fd is not None:
            fd, self.object_fd = self.object_fd, None
            try:
                os.close(fd)
            except BaseException as error:
                self.abort_errors.append(type(error).__name__[:80])
        try:
            self.base.abort_close()
        except BaseException as error:
            self.abort_errors.append(type(error).__name__[:80])
        self.abort_errors = self.abort_errors[:2]

    def _public(self, operation, *args):
        self.C.need(not self.closed and not self.poisoned, "BATCH_EVIDENCE_USABLE")
        try:
            result = operation(*args)
            self.counts["public_operations_returned"] += 1
            return result
        except BaseException as error:
            self.poisoned = True
            self.poison_reason = {"type":type(error).__name__,
                                  "message":str(error)[:512]}
            self._abort_handles()
            raise

    def _complete(self, reason=None, step=None):
        self.complete_logical_calls += 1
        reasons = []
        if reason is not None:
            reasons.append(reason)
        if self.complete_logical_calls-self.committed_logical_calls >= BATCH_LOGICAL_CALLS:
            reasons.append("completed_logical_call_threshold")
        if self.base.bytes-self.committed_attempt_bytes >= BATCH_ATTEMPT_BYTES:
            reasons.append("precharged_byte_threshold")
        if reasons:
            self._checkpoint(reasons, step)

    def save_bytes(self, name, raw):
        return self._public(self._save_bytes, name, raw)

    def _save_bytes(self, name, raw):
        self.C.need(not name.startswith(("TOKENS_","CHECKPOINT_","PERFORMANCE_")),
                    "TOKEN_RESERVED_MEMBER_PREFIX")
        result = self.base.save_bytes(name,raw)
        self._complete()
        return result

    def save(self, name, value):
        return self._public(self._save, name, value)

    def _save(self, name, value):
        self.C.need(not name.startswith(("TOKENS_","CHECKPOINT_","PERFORMANCE_")),
                    "TOKEN_RESERVED_MEMBER_PREFIX")
        raw = self._call("token_serialize", self.encoder, value)
        packed = self._call("token_encode_restore", self._encode, raw,
                            preserve_raw=(name == "RESULT.private.json"))
        result = self.base.save_bytes(name,packed)
        match = re.fullmatch(r"BP_PROJECTION_([0-9]{3})\.private\.json",name)
        step, reason = None, None
        if match is not None:
            step = int(match.group(1))
            self.C.need(1 <= step <= 128, "TOKEN_FIXED_PROJECTION_NUMBER")
            if step % 8 == 0:
                reason = "projection_file_multiple_of_eight"
        if name == "RESULT.private.json":
            reason = "result_written"
        self._complete(reason, step if reason == "projection_file_multiple_of_eight" else None)
        return result

    def emit(self, kind, payload):
        return self._public(self._emit, kind, payload)

    def _emit(self, kind, payload):
        result = self.base.emit(kind,payload)
        self._complete("arm_resolution" if kind == "ARM_RESOLVED" else None)
        return result

    def commit_barrier(self, label):
        return self._public(self._barrier, label)

    def _barrier(self, label):
        self.C.need(label in BARRIER_LABELS, "FIXED_ACCEPTANCE_BARRIER")
        self.counts["barrier_attempts"] += 1
        if self.complete_logical_calls == self.committed_logical_calls:
            self.counts["empty_barriers_skipped"] += 1
        else:
            self._checkpoint([label], None)
        self.counts["barrier_returns"] += 1

    def _checkpoint(self, reasons, step, final=False):
        self.C.need(not self.poisoned, "NO_COMMIT_AFTER_BATCH_FAILURE")
        self.counts["checkpoint_attempts"] += 1
        self.C.need(self.checkpoint_ordinal < MAX_CHECKPOINTS, "TOKEN_CHECKPOINT_CAP")
        # Close both append streams even if a close/readback fails. Failure poisons
        # the public call; no later finally path retries or promotes this batch.
        try:
            self._close_objects()
        finally:
            self.base._close_journal()
        observed_members = {}
        for path in self.base.root.iterdir():
            bound = path.lstat()
            self.C.need(stat.S_ISREG(bound.st_mode) and bound.st_nlink == 1,
                        "BATCH_ONLY_KNOWN_REGULAR_MEMBERS")
            observed_members[path.name] = True
        self.C.need(set(observed_members) == set(self.base.written),
                    "BATCH_NO_UNKNOWN_OR_UNREGISTERED_FILES")
        take_performance = final or "projection_file_multiple_of_eight" in reasons
        if take_performance and self.metrics is not None:
            self.C.need(self.performance_ordinal < MAX_PERFORMANCE_SNAPSHOTS,
                        "PERFORMANCE_SNAPSHOT_COUNT_CAP")
            performance_raw = self.C.json_bytes(self.metrics.snapshot())
            self.C.need(len(performance_raw) <= 65536, "PERFORMANCE_SNAPSHOT_CAP")
            self.performance_ordinal += 1
            self.base.save_bytes("PERFORMANCE_%03d.private.json" %
                                 self.performance_ordinal, performance_raw)
        members = {name:descriptor for name,descriptor in self.base.written.items()
                   if name not in self.checkpointed}
        ordinal = self.checkpoint_ordinal+1
        name = "CHECKPOINT_%03d.private.json" % ordinal
        raw = self.C.json_bytes({
             "schema":"hepta.same12.durable-evidence-checkpoint.v2",
             "execution_id":self.C.KEY,"ordinal":ordinal,"reasons":list(reasons),
             "after_projection_file_step":step,
             "projection_file_is_not_full_BP_step_completion":True,
             "previous":self.previous_checkpoint,
             "immutable_closed_members":members,
             "complete_logical_calls":self.complete_logical_calls,
             "complete_token_records":len(self.locations),
             "complete_journal_records":self.base.ordinal,
             "data_sync_operations_return_before_this_marker_write":True,
             "named_files_use_original_eager_fsync_and_full_readback":True,
             "token_reads_before_batch_commit_are_visible_not_durable":True,
             "this_marker_presence_alone_is_not_an_external_success_terminal":True,
             "library_upload_performed_by_worker":False})
        self.C.need(len(raw) <= 65536, "TOKEN_CHECKPOINT_DESCRIPTOR_CAP")
        # Fail before any expensive sync if the marker cannot fit. The write's
        # full charge is still performed by the original named-file writer.
        self.base._reserve(len(raw), True)
        # Dependency order: all referenced token files, then journal files, then
        # directory entries; only then the immutable marker and its own dir sync.
        self._flush_objects()
        self.base.sync_pending()
        self._call("batch_directory_fsync", self.C.fsync_dir, self.base.root)
        self.fsynced_token_frontier = len(self.locations)
        descriptor = self.base.save_bytes(name,raw)
        self.checkpoint_ordinal = ordinal
        self.checkpointed.update(members)
        self.checkpointed.add(name)
        self.previous_checkpoint = {"name":name,**descriptor}
        self.committed_token_frontier = len(self.locations)
        self.committed_journal_frontier = self.base.ordinal
        self.committed_logical_calls = self.complete_logical_calls
        self.committed_attempt_bytes = self.base.bytes
        self.pending_objects.clear()
        self.base.acknowledge_commit()
        self.counts["checkpoint_returns"] += 1

    def failure_state(self):
        """Read-only in-memory prefix report; performs no write, sync, or retry."""
        return {"files":self.base.files,"bytes":self.base.bytes,
                "journal_records_complete":self.base.ordinal,
                "complete_logical_calls":self.complete_logical_calls,
                "complete_token_records":len(self.locations),
                "committed_logical_calls":self.committed_logical_calls,
                "committed_token_frontier":self.committed_token_frontier,
                "committed_journal_frontier":self.committed_journal_frontier,
                "latest_returned_commit":self.previous_checkpoint,
                "poisoned":self.poisoned,"poison_reason":self.poison_reason,
                "abort_close_errors":list(self.abort_errors),
                "all_complete_records_committed_before_success":False,
                "authoritative_success":False,
                "byte_file_counts":"PRECHARGED_ATTEMPT_BOUNDS_NOT_FINAL_INVENTORY",
                "uncommitted_or_partial_tail_must_be_preserved":True,
                "on_disk_marker_presence_does_not_override_this_failed_terminal":True}

    def close(self):
        self.C.need(not self.closed, "TOKEN_CLOSE_ONCE")
        self.closed = True
        if self.poisoned:
            self._abort_handles()
            raise RuntimeError("BATCH_POISONED_NO_FINAL_COMMIT")
        try:
            self._checkpoint(["final_close"], None, final=True)
            self.C.need(self.committed_logical_calls == self.complete_logical_calls
                        and self.committed_token_frontier == len(self.locations)
                        and self.committed_journal_frontier == self.base.ordinal,
                        "ALL_COMPLETE_RECORDS_COMMITTED_BEFORE_SUCCESS")
            summary = self.base.close()
        except BaseException as error:
            self.poisoned = True
            self.poison_reason = {"type":type(error).__name__,"message":str(error)[:512]}
            self._abort_handles()
            raise
        return {**summary,"lossless_codec":{"schema":D.SCHEMA,
            "minimum_token_bytes":D.MIN_TOKEN_BYTES,"maximum_unique_tokens":D.MAX_TOKENS,
            "object_chunk_target_bytes":CHUNK_TARGET,
            "unique_tokens":len(self.locations),"counts":dict(self.counts),
            "token_fsync_policy":"CLOSED_FILE_BATCH_DATA_FIRST_COMMIT",
            "complete_logical_calls":self.complete_logical_calls,
            "committed_logical_calls":self.committed_logical_calls,
            "complete_token_frontier":len(self.locations),
            "fsynced_token_frontier":self.fsynced_token_frontier,
            "committed_token_frontier":self.committed_token_frontier,
            "committed_journal_frontier":self.committed_journal_frontier,
            "object_records_returned_mean_complete_staged_records":True,
            "every_completed_logical_call_passed_fsync_frontier":False,
            "all_complete_records_committed_before_success":True,
            "maximum_checkpoint_count":MAX_CHECKPOINTS,
            "completed_call_commit_threshold":BATCH_LOGICAL_CALLS,
            "precharged_byte_commit_threshold":BATCH_ATTEMPT_BYTES,
            "threshold_checked_after_complete_call_not_during_partial_write":True,
            "performance_snapshot_count":self.performance_ordinal,
            "performance_snapshots_charged_to_same_science_limits":True,
            "counts_cover_successful_calls_and_recorded_prefixes":True,
            "object_read_bytes_scope":"per-reference record reads, excludes close/final inventories",
            "all_completed_envelopes_reconstructed_before_write":True,
            "uncommitted_tail_never_an_authoritative_scientific_result":True,
            "a_partial_final_physical_record_may_be_incomplete_after_IO_failure":True,
            "final_result_and_binary_formats_unchanged":True,
            "references_include_numeric_source_tokens_without_rounding":True,
            "latest_immutable_checkpoint":self.previous_checkpoint}}
