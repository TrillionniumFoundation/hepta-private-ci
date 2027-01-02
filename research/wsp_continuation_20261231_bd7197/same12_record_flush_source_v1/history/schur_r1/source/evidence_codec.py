"""Lossless canonical JSON string-token storage inside the original Evidence limits.
Every emitted reference rereads and compares its full previously-fsynced token.
Binary payloads and RESULT.private.json keep their original byte format.
"""
import hashlib
import os
import re
import stat
from . import evidence_decode as D

TOKEN = re.compile(rb'"(?:[^"\\]|\\.)*"')
CHUNK_TARGET = 262144
MAX_CHECKPOINTS = 18

class DurableTokenEvidence:
    def __init__(self, control, root, encoder):
        self.C, self.encoder = control, encoder
        self.base = control.Evidence(root, self._encode_value)
        self.index, self.locations = {}, []
        self.object_fd = None
        self.object_chunk = self.object_size = 0
        self.object_name = None
        self.checkpoint_ordinal = 0
        self.previous_checkpoint = None
        self.checkpointed = set()
        self.closed = False
        self.counts = {k: 0 for k in (
            "logical_encodes_attempted","logical_encodes_returned","logical_bytes",
            "encoded_bytes","object_records_attempted","object_records_returned",
            "object_raw_bytes","object_file_bytes","object_read_calls",
            "object_read_bytes","references_attempted","references_verified",
            "reconstructed_logical_records","checkpoint_attempts","checkpoint_returns")}

    def _encode_value(self, value):
        return self._encode(self.encoder(value))

    def _close_objects(self):
        if self.object_fd is not None:
            fd, self.object_fd = self.object_fd, None
            try:
                os.fsync(fd)
            finally:
                os.close(fd)
            self.C.fsync_dir(self.base.root)
            raw = self.C.read(self.base.root/self.object_name,
                              maximum=self.C.RESOURCE["science_file_bytes"])
            self.base.written[self.object_name] = self.C.digest(raw)

    def _read_object(self, ordinal):
        self.C.need(type(ordinal) is int and 0 <= ordinal < len(self.locations),
                    "TOKEN_EXISTING_ORDINAL")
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
                 "TOKEN_PREVIOUS_DURABLE_LOCATION")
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
        record = self.C.json_bytes({"id":ordinal,"raw_ascii":token.decode("ascii"),
                                   "sha256":digest,"bytes":len(token)})
        self.C.need(len(record) <= self.C.RESOURCE["science_file_bytes"],
                    "TOKEN_RECORD_PHYSICAL_CAP")
        new_chunk = self.object_fd is None or self.object_size+len(record) > CHUNK_TARGET
        self.base._reserve(len(record), new_chunk)
        if new_chunk:
            self._close_objects()
            self.object_chunk += 1
            self.object_name = "TOKENS_%03d.private.jsonl" % self.object_chunk
            self.object_size = 0
            self.object_fd = os.open(self.base.root/self.object_name,
                os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
            self.base.files += 1
            self.C.fsync_dir(self.base.root)
        offset = self.object_size
        view = memoryview(record)
        while view:
            count = os.write(self.object_fd, view)
            self.C.need(count > 0, "TOKEN_WRITE_PROGRESS")
            view = view[count:]
            self.object_size += count
            self.base.bytes += count
            self.counts["object_file_bytes"] += count
        os.fsync(self.object_fd)
        bound = os.fstat(self.object_fd)
        self.C.need(bound.st_size == self.object_size and stat.S_ISREG(bound.st_mode)
                    and bound.st_nlink == 1, "TOKEN_FSYNC_SIZE")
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
            next_reference = 0
            def get_object(ordinal):
                nonlocal next_reference
                self.counts["references_attempted"] += 1
                self.C.need(next_reference < len(expected)
                            and ordinal == expected[next_reference][0],
                            "TOKEN_EXACT_REFERENCE_ORDER")
                token = self._read_object(ordinal)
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

    def save_bytes(self, name, raw):
        self.C.need(not self.closed and not name.startswith(("TOKENS_","CHECKPOINT_")),
                    "TOKEN_RESERVED_MEMBER_PREFIX")
        return self.base.save_bytes(name,raw)

    def save(self, name, value):
        self.C.need(not self.closed and not name.startswith(("TOKENS_","CHECKPOINT_")),
                    "TOKEN_RESERVED_MEMBER_PREFIX")
        raw = self.encoder(value)
        packed = self._encode(raw,preserve_raw=(name == "RESULT.private.json"))
        result = self.base.save_bytes(name,packed)
        match = re.fullmatch(r"BP_PROJECTION_([0-9]{3})\.private\.json",name)
        if match is not None:
            step = int(match.group(1))
            self.C.need(1 <= step <= 128, "TOKEN_FIXED_PROJECTION_NUMBER")
            if step % 8 == 0:
                self._checkpoint(step)
        return result

    def emit(self, kind, payload):
        self.C.need(not self.closed, "TOKEN_EVIDENCE_NOT_CLOSED")
        return self.base.emit(kind,payload)

    def _checkpoint(self, step):
        self.counts["checkpoint_attempts"] += 1
        self.C.need(self.checkpoint_ordinal < MAX_CHECKPOINTS, "TOKEN_CHECKPOINT_CAP")
        try:
            self._close_objects()
        finally:
            self.base._close_journal()
        members = {name:descriptor for name,descriptor in self.base.written.items()
                   if name not in self.checkpointed}
        self.checkpoint_ordinal += 1
        name = "CHECKPOINT_%03d.private.json" % self.checkpoint_ordinal
        raw = self.C.json_bytes({"schema":"hepta.same12.durable-evidence-checkpoint.v1",
             "execution_id":self.C.KEY,"ordinal":self.checkpoint_ordinal,
             "after_projection_step":step,"previous":self.previous_checkpoint,
             "immutable_closed_members":members,
             "logical_objects_created":len(self.locations),
             "journal_records_fsynced":self.base.ordinal,
             "library_upload_performed_by_worker":False,
             "not_an_authoritative_success_terminal":True})
        self.C.need(len(raw) <= 65536, "TOKEN_CHECKPOINT_DESCRIPTOR_CAP")
        descriptor = self.base.save_bytes(name,raw)
        self.checkpointed.update(members)
        self.checkpointed.add(name)
        self.previous_checkpoint = {"name":name,**descriptor}
        self.counts["checkpoint_returns"] += 1

    def close(self):
        self.C.need(not self.closed, "TOKEN_CLOSE_ONCE")
        self.closed = True
        # All opened data files close before a final checkpoint can hit a size cap.
        self._checkpoint(None)
        summary = self.base.close()
        return {**summary,"lossless_codec":{"schema":D.SCHEMA,
            "minimum_token_bytes":D.MIN_TOKEN_BYTES,"maximum_unique_tokens":D.MAX_TOKENS,
            "object_chunk_target_bytes":CHUNK_TARGET,
            "unique_tokens":len(self.locations),"counts":dict(self.counts),
            "counts_cover_successful_calls_and_recorded_prefixes":True,
            "object_read_bytes_scope":"per-reference record reads, excludes close/final inventories",
            "all_completed_envelopes_reconstructed_before_write":True,
            "a_partial_final_physical_record_may_be_incomplete_after_IO_failure":True,
            "final_result_and_binary_formats_unchanged":True,
            "references_include_numeric_source_tokens_without_rounding":True,
            "latest_immutable_checkpoint":self.previous_checkpoint}}
