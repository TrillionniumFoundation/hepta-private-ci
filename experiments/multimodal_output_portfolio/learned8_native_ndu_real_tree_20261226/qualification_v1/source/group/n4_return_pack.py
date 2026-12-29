"""Pure-research group commit; structural append is separate from durable ACK."""
import hashlib
import json
import math
import os
from pathlib import Path
import re
import struct
import time
from fractions import Fraction
import n4_fraction

MAGIC = b"HN4GC04\n"
GROUP_FRAMES = 32
GROUP_BYTES = 8 << 20
PURE_PROFILE = "pure_research_group_commit_v4"
FRAME_MAGIC = b"N4FRAME2"
FRAME = struct.Struct("<8sBQQ32s32s")
RECORD = struct.Struct("<BQ32s")
KINDS = {"npy": 1, "node": 2, "graph": 3, "bytes": 4}
NAMES = {value: key for key, value in KINDS.items()}
COMMIT = 255
EVENT, CAPTURE = 1, 2
MAX_PACK = (64 << 20) - 1
MAX_RECORDS = 250000
MAX_TOTAL_RECORDS = 2000000
MAX_CAPTURES = 32768
MAX_FRAMES = 200000
MAX_META = 8 << 20
MAX_CAPTURE_META = 1 << 20
MAX_LOG = (3 << 30) + (64 << 20) + (1 << 20)
FILE = "RETURNS.frames"
NAME = re.compile(r"[A-Za-z0-9_]+\Z")
HEX = re.compile(r"[0-9a-f]{64}\Z")


def _plain(value, depth=0):
    if depth > 256:
        raise ValueError("Metadata recursion bound")
    if type(value) is Fraction:
        return n4_fraction.encode(value)
    if isinstance(value, Fraction):
        raise TypeError("Fraction subclasses are outside the profile")
    if value is None or type(value) in (str, bool, int, float):
        return value
    if type(value) in (tuple, list):
        return [_plain(x, depth + 1) for x in value]
    if type(value) is dict and all(type(k) is str for k in value):
        return {k: _plain(v, depth + 1) for k, v in value.items()}
    raise TypeError("Unsupported frame metadata type")


def compact(value):
    return (json.dumps(_plain(value), ensure_ascii=False, sort_keys=True,
                       separators=(",", ":"), allow_nan=False) + "\n").encode("utf-8")


def parse_json(raw):
    def reject(value):
        raise ValueError("Nonstandard JSON number: " + value)
    def pairs(items):
        out = {}
        for key, value in items:
            if key in out:
                raise ValueError("Duplicate JSON field")
            out[key] = value
        return out
    result = json.loads(raw, parse_constant=reject, object_pairs_hook=pairs)
    def validate(value, depth=0):
        if depth > 256:
            raise ValueError("Decoded metadata recursion bound")
        if type(value) is float and not math.isfinite(value):
            raise ValueError("Nonfinite decoded JSON number")
        if type(value) is dict:
            if set(value) == n4_fraction.FIELDS:
                n4_fraction.decode(value)
            for item in value.values(): validate(item, depth + 1)
        elif type(value) is list:
            for item in value: validate(item, depth + 1)
    validate(result)
    return result


def content_key(kind, raw):
    if kind not in KINDS or type(raw) is not bytes:
        raise TypeError("Exact immutable typed record bytes required")
    return kind + ":" + hashlib.sha256(raw).hexdigest()


def admit_name(name):
    if type(name) is not str or len(name) > 160 or NAME.fullmatch(name) is None:
        raise ValueError("One bounded safe capture name is required")
    return name


def _read_exact(fd, size, offset):
    out = bytearray()
    while len(out) < size:
        piece = os.pread(fd, min(1 << 20, size - len(out)), offset + len(out))
        if not piece:
            raise ValueError("Truncated retained bytes")
        out.extend(piece)
    return bytes(out)


class FrameLog:
    """Pure-research append frames; only flush() advances the durable frontier."""
    def __init__(self, path):
        self.path = Path(path)
        self.fd = os.open(self.path, os.O_RDWR | os.O_APPEND | os.O_CREAT | os.O_EXCL, 0o600)
        self._write, self._sync, self._read = os.write, os.fsync, _read_exact
        self.written = 0
        self.sequence = 0
        self.previous = bytes(32)
        self.open_frame = False
        self.poisoned = False
        self.closed = False
        self.sync_attempts = self.sync_returned = self.frames_acknowledged = 0
        self.frames_completed = 0
        self.pending = []
        self.groups = []
        self.ack_offset = len(MAGIC)
        self.ack_sha256 = bytes(32).hex()
        self.whole_file_sha256 = None
        self.timing = {}
        try:
            self._write_all(MAGIC)
            self._timed("header_fsync", self._sync, self.fd)
            if self._read(self.fd, len(MAGIC), 0) != MAGIC:
                raise OSError("Aggregate header readback differs")
            directory_fd = os.open(self.path.parent, os.O_RDONLY | os.O_DIRECTORY)
            try:self._timed("log_directory_fsync",self._sync,directory_fd)
            finally:os.close(directory_fd)
        except BaseException:
            self.poisoned = True
            try: os.close(self.fd)
            finally: self.closed = True
            raise

    def _timed(self, label, function, *args):
        row = self.timing.setdefault(label, {"attempted": 0, "returned": 0,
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

    def _write_all(self, raw):
        return self._timed("write_all", self._write_raw, raw)

    def _write_raw(self, raw):
        self.whole_file_sha256 = None
        at = 0
        while at < len(raw):
            stop = min(len(raw), at + 65536)
            count = self._write(self.fd, memoryview(raw)[at:stop])
            if type(count) is not int or not 0 < count <= stop - at:
                raise OSError("Invalid or non-progressing aggregate write")
            at += count
            self.written += count

    def _push(self, raw):
        if self.written - self.start + len(raw) > MAX_PACK:
            raise ValueError("One aggregate frame exceeded its fixed bound")
        try:
            # A frame is streamed without knowing its final size in advance.
            # Flush only earlier complete frames before this append would put
            # their group over 8 MiB. The open frame is never acknowledged.
            if self.pending and self.written - self.pending[0]["offset"] + len(raw) > GROUP_BYTES:
                self.flush("byte_boundary_before_append")
            self._write_all(raw)
        except BaseException:
            self.poisoned = True
            raise
        self.digest.update(raw)

    def begin(self, kind, metadata):
        if self.closed or self.poisoned or self.open_frame:
            raise RuntimeError("Closed, failed or unfinished aggregate log")
        if kind not in (EVENT, CAPTURE) or self.sequence >= MAX_FRAMES:
            raise ValueError("Aggregate kind/count bound")
        self.maybe_flush()
        if os.fstat(self.fd).st_size != self.written:
            raise OSError("Aggregate log extent changed")
        raw = compact(metadata)
        if len(raw) > (MAX_CAPTURE_META if kind == CAPTURE else MAX_META):
            raise ValueError("Begin metadata exceeds its bound")
        self.sequence += 1
        self.start = self.written
        self.digest = hashlib.sha256()
        self.new_records = 0
        self.open_frame = True
        self.kind = kind
        self.begin_sha = hashlib.sha256(raw).hexdigest()
        self._push(FRAME.pack(FRAME_MAGIC, kind, self.sequence, len(raw),
                              bytes.fromhex(self.begin_sha), self.previous))
        self._push(raw)
        return self.sequence

    def append(self, kind, raw):
        if self.closed or self.poisoned or not self.open_frame or self.kind != CAPTURE:
            raise RuntimeError("An active capture frame is required")
        key = content_key(kind, raw)
        if (self.new_records >= MAX_RECORDS
                or self.written - self.start + RECORD.size + len(raw) > MAX_PACK - MAX_CAPTURE_META):
            raise ValueError("Content count/bytes exceed the fixed commit reserve")
        self._push(RECORD.pack(KINDS[kind], len(raw), bytes.fromhex(key.split(":")[1])))
        self._push(raw)
        self.new_records += 1
        return key

    def _commit_metadata(self, metadata):
        manifest = dict(metadata)
        manifest.update(frame_sequence=self.sequence, begin_sha256=self.begin_sha,
                        frame_prefix_bytes=self.written - self.start,
                        frame_prefix_sha256=self.digest.hexdigest(),
                        new_content_records=self.new_records)
        raw = compact(manifest)
        if len(raw) > MAX_CAPTURE_META:
            raise ValueError("Commit metadata exceeds its bound")
        return manifest, raw

    def finish(self, metadata):
        if self.closed or self.poisoned or not self.open_frame:
            raise RuntimeError("Only a complete active frame may be finalized")
        manifest, raw = self._timed("commit_metadata", self._commit_metadata, metadata)
        try:
            self._push(RECORD.pack(COMMIT, len(raw), hashlib.sha256(raw).digest()))
            self._push(raw)
        except BaseException:
            self.poisoned = True
            raise
        self.previous = self.digest.digest()
        self.open_frame = False
        self.frames_completed += 1
        receipt = {"path": FILE, "offset": self.start, "bytes": self.written - self.start,
            "sha256": self.previous.hex(), "manifest_sha256": hashlib.sha256(raw).hexdigest(),
            "frame_sequence": self.sequence}
        self.pending.append(dict(receipt))
        if len(self.pending) > GROUP_FRAMES or (len(self.pending) > 1 and
                self.pending[-1]["offset"] + self.pending[-1]["bytes"] - self.pending[0]["offset"] > GROUP_BYTES):
            self.poisoned = True
            raise OSError("The bounded pending-frame group was exceeded")
        # This return means a structurally complete append, not durable ACK.
        # The Store installs pending content before asking maybe_flush().
        return manifest, receipt

    def _verify_ranges(self, ranges, prefix=None):
        """One contiguous pread stream, checking every expected range digest."""
        if not ranges:
            raise ValueError("Nonempty bounded ranges required")
        begin = ranges[0]["offset"]
        end = ranges[-1]["offset"] + ranges[-1]["bytes"]
        before = os.fstat(self.fd)
        if before.st_size != self.written or not len(MAGIC) <= begin < end <= self.written:
            raise OSError("Group extent changed before readback")
        for previous, current in zip(ranges, ranges[1:]):
            if previous["offset"] + previous["bytes"] != current["offset"]:
                raise ValueError("Group ranges are not contiguous")
        combined, current_hash = hashlib.sha256(), hashlib.sha256()
        whole = None if prefix is None else hashlib.sha256(prefix)
        at, index = begin, 0
        while at < end:
            piece = self._read(self.fd, min(1 << 20, end - at), at)
            if not piece or len(piece) > end - at:
                raise OSError("Non-progressing or overlong group readback")
            combined.update(piece)
            if whole is not None:
                whole.update(piece)
            position = 0
            while position < len(piece):
                row = ranges[index]
                stop = row["offset"] + row["bytes"]
                count = min(len(piece) - position, stop - (at + position))
                if count <= 0:
                    raise OSError("Group readback range ordering differs")
                current_hash.update(memoryview(piece)[position:position + count])
                position += count
                if at + position == stop:
                    if current_hash.hexdigest() != row["sha256"]:
                        raise OSError("Group readback digest differs")
                    index += 1
                    current_hash = hashlib.sha256()
            at += len(piece)
        after = os.fstat(self.fd)
        token = lambda s: (s.st_dev, s.st_ino, s.st_size, s.st_mtime_ns, s.st_ctime_ns)
        if index != len(ranges) or token(before) != token(after):
            raise OSError("Group readback extent or metadata changed")
        result = {"offset": begin, "bytes": end - begin, "sha256": combined.hexdigest()}
        if whole is not None:
            result["whole_file_sha256"] = whole.hexdigest()
        return result

    def maybe_flush(self):
        if self.pending:
            length = self.pending[-1]["offset"] + self.pending[-1]["bytes"] - self.pending[0]["offset"]
            if len(self.pending) >= GROUP_FRAMES or length >= GROUP_BYTES:
                self.flush("count_or_byte_boundary")

    def flush(self, reason="explicit"):
        if type(reason) is not str or not 1 <= len(reason) <= 256:
            raise ValueError("Bounded explicit group-commit reason required")
        if self.closed or self.poisoned:
            raise OSError("A closed or poisoned log cannot retry a group commit")
        if not self.pending:
            return self.frontier()
        rows = tuple(dict(x) for x in self.pending)
        length = rows[-1]["offset"] + rows[-1]["bytes"] - rows[0]["offset"]
        if (not 1 <= len(rows) <= GROUP_FRAMES or length > MAX_PACK
                or length > GROUP_BYTES and len(rows) != 1
                or rows[0]["offset"] != self.ack_offset
                or rows[0]["frame_sequence"] != self.frames_acknowledged + 1):
            self.poisoned = True
            raise OSError("Group bound or durable-prefix continuity differs")
        try:
            self.sync_attempts += 1
            self._timed("group_fsync", self._sync, self.fd)
            self.sync_returned += 1
            observed = self._timed("group_readback_and_hash", self._verify_ranges, rows)
        except BaseException:
            self.poisoned = True
            raise
        # No frontier or durable cache can advance before both operations return.
        self.groups.append({**observed, "group_sequence": len(self.groups) + 1,
            "first_frame": rows[0]["frame_sequence"], "last_frame": rows[-1]["frame_sequence"],
            "frame_count": len(rows), "oversized_singleton": length > GROUP_BYTES,
            "reason": reason})
        self.frames_acknowledged = rows[-1]["frame_sequence"]
        self.ack_offset = observed["offset"] + observed["bytes"]
        self.ack_sha256 = rows[-1]["sha256"]
        self.pending.clear()
        return self.frontier()

    def frontier(self):
        return {"schema": "hepta.pure-group-frontier.v4",
            "durable_frames": self.frames_acknowledged, "durable_bytes": self.ack_offset,
            "last_durable_frame_sha256": self.ack_sha256,
            "completed_frames": self.frames_completed, "append_bytes": self.written,
            "pending_complete_frames": [dict(x) for x in self.pending],
            "open_frame": None if not self.open_frame else {
                "sequence": self.sequence, "offset": self.start,
                "known_written_end": self.written, "not_a_complete_return": True},
            "groups_acknowledged": len(self.groups), "poisoned": self.poisoned,
            "closed": self.closed}

    def verify_all(self):
        if self.poisoned or self.open_frame or self.pending or self.frames_acknowledged != self.sequence:
            raise OSError("Full verification requires a wholly acknowledged prefix")
        before = os.fstat(self.fd)
        header = self._read(self.fd, len(MAGIC), 0)
        if header != MAGIC:
            raise OSError("Header changed before final full readback")
        # Recheck all acknowledged groups in one contiguous stream, computing
        # the whole-file digest from those same observed bytes plus the header.
        if self.groups:
            observed = self._verify_ranges(tuple(self.groups), prefix=header)
            whole_sha256 = observed["whole_file_sha256"]
        else:
            if self.written != len(MAGIC):
                raise OSError("Nonempty file lacks acknowledged groups")
            whole_sha256 = hashlib.sha256(header).hexdigest()
        after = os.fstat(self.fd)
        token = lambda s: (s.st_dev, s.st_ino, s.st_size, s.st_mtime_ns, s.st_ctime_ns)
        if token(before) != token(after) or after.st_size != self.written:
            raise OSError("Full-file snapshot changed")
        self.whole_file_sha256 = whole_sha256
        return {"bytes": self.written, "sha256": self.whole_file_sha256}

    def close(self):
        if self.closed:
            return
        failure = None
        try:
            if self.poisoned:
                raise OSError("Poisoned group retained without a commit retry")
            self.flush("final_complete_prefix")
            if self.open_frame:
                raise OSError("Unfinished tail retained outside durable frontier")
            self._timed("final_full_readback", self.verify_all)
        except BaseException as error:
            failure = error
        finally:
            try: os.close(self.fd)
            except BaseException as error:
                if failure is None: failure = error
            self.closed = True
        if failure is not None:
            raise failure


def scan_log(path, *, allow_failed=False, acknowledged_groups=None):
    """Structural/hash validation only; framing alone never establishes durability."""
    path = Path(path)
    if path.is_symlink() or not path.is_file():
        raise ValueError("Aggregate must be a regular retained file")
    size = path.stat().st_size
    if not len(MAGIC) <= size <= MAX_LOG:
        raise ValueError("Aggregate total size bound")
    fd = os.open(path, os.O_RDONLY)
    records, captures, events = {}, {}, []
    previous, offset, sequence, capseq, evseq = bytes(32), len(MAGIC), 0, 0, 0
    previous_return = None
    whole = hashlib.sha256(MAGIC)
    group_digest = hashlib.sha256()
    group_index, group_start = 0, len(MAGIC)
    def observed(raw):
        whole.update(raw)
        if acknowledged_groups is not None:
            group_digest.update(raw)
    try:
        before = os.fstat(fd)
        if before.st_size != size:
            raise ValueError("Aggregate extent changed before opening snapshot")
        if _read_exact(fd, len(MAGIC), 0) != MAGIC:
            raise ValueError("Wrong aggregate magic")
        while offset < size:
            start = offset
            if sequence >= MAX_FRAMES or size - offset < FRAME.size:
                raise ValueError("Partial or excessive frame header")
            header = _read_exact(fd, FRAME.size, offset); offset += FRAME.size
            observed(header)
            magic, kind, number, begin_len, begin_hash, prior = FRAME.unpack(header)
            if (magic != FRAME_MAGIC or kind not in (EVENT, CAPTURE) or number != sequence + 1
                    or begin_len > (MAX_CAPTURE_META if kind == CAPTURE else MAX_META)
                    or prior != previous or begin_len > size - offset):
                raise ValueError("Frame header/kind/sequence/chain differs")
            begin_offset = offset
            raw = _read_exact(fd, begin_len, offset); offset += begin_len
            observed(raw)
            if hashlib.sha256(raw).digest() != begin_hash:
                raise ValueError("Begin metadata hash differs")
            begin = parse_json(raw)
            if type(begin) is not dict:
                raise ValueError("Begin metadata must be an object")
            digest = hashlib.sha256(header); digest.update(raw)
            pending, count = {}, 0
            while True:
                if offset - start > MAX_PACK or size - offset < RECORD.size:
                    raise ValueError("Partial or oversized frame content")
                rh = _read_exact(fd, RECORD.size, offset); offset += RECORD.size
                observed(rh)
                code, length, expected = RECORD.unpack(rh)
                if (code not in NAMES and code != COMMIT) or (kind == EVENT and code != COMMIT):
                    raise ValueError("Unknown record kind before payload read")
                if (length > MAX_PACK or length > size - offset
                        or offset - start + length > MAX_PACK or (code == COMMIT and length > MAX_CAPTURE_META)):
                    raise ValueError("Record length exceeds frame/file bounds")
                record_offset = offset
                value = _read_exact(fd, length, offset); offset += length
                observed(value)
                if hashlib.sha256(value).digest() != expected:
                    raise ValueError("Content record hash differs")
                if code == COMMIT:
                    if length > MAX_CAPTURE_META:
                        raise ValueError("Commit metadata bound")
                    end = parse_json(value)
                    if (type(end) is not dict or type(end.get("frame_sequence")) is not int
                            or end.get("frame_sequence") != number
                            or end.get("begin_sha256") != begin_hash.hex()
                            or type(end.get("frame_prefix_bytes")) is not int
                            or end["frame_prefix_bytes"] != record_offset - RECORD.size - start
                            or end.get("frame_prefix_sha256") != digest.hexdigest()
                            or type(end.get("new_content_records")) is not int
                            or end["new_content_records"] != count):
                        raise ValueError("Commit prefix/record identity differs")
                    digest.update(rh); digest.update(value)
                    break
                if code not in NAMES or kind != CAPTURE or count >= MAX_RECORDS:
                    raise ValueError("Unknown content kind or content in an event")
                key = content_key(NAMES[code], value)
                if key in records or key in pending:
                    raise ValueError("Duplicate supposedly new immutable content")
                pending[key] = {"path": path, "offset": record_offset, "bytes": length,
                                "frame_sequence": number}
                count += 1
                if len(records) + count > MAX_TOTAL_RECORDS:
                    raise ValueError("Global immutable-record bound")
                digest.update(rh); digest.update(value)
            if end.get("status") not in ("complete", "failed"):
                raise ValueError("Unknown commit status")
            if end.get("status") != "complete" and not allow_failed:
                raise ValueError("Failed capture frame cannot be successful input")
            frame = {"path": FILE, "offset": start, "bytes": offset - start, "sha256": digest.hexdigest(),
                     "manifest_sha256": hashlib.sha256(value).hexdigest()}
            if kind == EVENT:
                evseq += 1
                if (count != 0 or set(begin) != {"event_sequence", "tag", "data"}
                        or type(begin.get("event_sequence")) is not int
                        or type(begin.get("tag")) is not str or not begin["tag"]
                        or begin.get("event_sequence") != evseq
                        or end.get("schema") != "hepta.natural400.event-commit.v2"
                        or type(end.get("event_sequence")) is not int
                        or end.get("event_sequence") != evseq or end.get("status") != "complete"):
                    raise ValueError("Event commit/sequence differs")
                events.append({"offset": begin_offset, "bytes": begin_len,
                               "sha256": begin_hash.hex(), "frame": frame})
            else:
                capseq += 1
                name = admit_name(begin.get("name"))
                if (capseq > MAX_CAPTURES or name in captures
                        or set(begin) != {"capture_sequence", "name", "computation_returned", "role"}
                        or begin.get("role") != "actual_capture_begin_not_a_success_ack"
                        or type(begin.get("capture_sequence")) is not int
                        or begin["capture_sequence"] != capseq
                        or type(end.get("capture_sequence")) is not int
                        or end.get("capture_sequence") != capseq or end.get("name") != name
                        or end.get("schema") != "hepta.natural400.return.v2"):
                    raise ValueError("Capture name/sequence/schema differs")
                if end.get("previous_return_sha256") != previous_return:
                    raise ValueError("Returned-capture chain differs")
                if end.get("status") == "complete":
                    graph = end.get("graph")
                    if (type(graph) is not str or not graph.startswith("graph:")
                            or graph not in records and graph not in pending
                            or any(type(end.get(k)) is not int or end[k] < 0 for k in
                                   ("reused_content_records", "array_objects", "unique_array_contents"))
                            or end["unique_array_contents"] > end["array_objects"]):
                        raise ValueError("Complete graph/count declaration differs")
                    previous_return = frame["manifest_sha256"]
                captures[name] = {**end, "frame": frame,
                    "begin_locator": {"offset": begin_offset, "bytes": begin_len,
                                      "sha256": begin_hash.hex()}}
            records.update(pending)
            if acknowledged_groups is not None:
                if group_index >= len(acknowledged_groups):
                    raise ValueError("Complete tail exceeds the acknowledged group plan")
                group = acknowledged_groups[group_index]
                if number > group["last_frame"]:
                    raise ValueError("Acknowledged group boundary was skipped")
                if number == group["last_frame"]:
                    if (group_start != group["offset"] or offset - group_start != group["bytes"]
                            or group_digest.hexdigest() != group["sha256"]):
                        raise ValueError("Acknowledged group bytes differ")
                    group_index += 1
                    group_start, group_digest = offset, hashlib.sha256()
            sequence += 1; previous = digest.digest()
        after = os.fstat(fd)
        if (before.st_dev, before.st_ino, before.st_size, before.st_mtime_ns) != (
                after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns):
            raise ValueError("Aggregate changed during complete snapshot scan")
        if acknowledged_groups is not None and group_index != len(acknowledged_groups):
            raise ValueError("Acknowledged group plan exceeds complete data")
        return {"path": path, "records": records, "captures": captures, "events": events,
                "bytes": size, "sha256": whole.hexdigest(), "frame_count": sequence,
                "last_frame_sha256": previous.hex(), "content_integrity_only": True,
                "durability_must_be_bound_to_actual_writer_checkpoint": True}
    finally:
        os.close(fd)


def admit_group_checkpoint(marker):
    """Validate writer-attestation shape; caller still checks every data byte."""
    if (type(marker) is not dict or marker.get("schema") not in (
            "hepta.pure-group-readback-checkpoint.v4", "hepta.pure-group-close.v4")
            or marker.get("pure_profile") != PURE_PROFILE
            or marker.get("status") != "ACKNOWLEDGED_COMPLETE"
            or marker.get("storage_failed") is not False or marker.get("error") is not None):
        raise ValueError("Successful actual group checkpoint is required")
    file, frontier, groups = marker.get("file"), marker.get("frontier"), marker.get("groups")
    if (type(file) is not dict or set(file) != {"name", "bytes", "sha256"}
            or file["name"] != FILE or type(file["bytes"]) is not int
            or not len(MAGIC) <= file["bytes"] <= MAX_LOG
            or type(file["sha256"]) is not str or HEX.fullmatch(file["sha256"]) is None
            or type(frontier) is not dict or frontier.get("schema") != "hepta.pure-group-frontier.v4"
            or type(groups) is not list or len(groups) > MAX_FRAMES):
        raise ValueError("Bounded complete file/frontier/group identities")
    integer_fields = ("durable_frames", "durable_bytes", "completed_frames", "append_bytes", "groups_acknowledged")
    if any(type(frontier.get(k)) is not int or frontier[k] < 0 for k in integer_fields):
        raise ValueError("Exact nonnegative frontier counts required")
    if (frontier["durable_frames"] != frontier["completed_frames"]
            or not 0 <= frontier["durable_frames"] <= MAX_FRAMES
            or frontier["append_bytes"] != file["bytes"]
            or frontier["durable_bytes"] != file["bytes"]
            or frontier.get("pending_complete_frames") != [] or frontier.get("open_frame") is not None
            or frontier.get("poisoned") is not False
            or frontier["groups_acknowledged"] != len(groups)
            or type(frontier.get("closed")) is not bool
            or marker["schema"] == "hepta.pure-group-close.v4" and not frontier["closed"]):
        raise ValueError("Checkpoint must cover the entire completed data snapshot")
    for recorded, durable in (("captures_recorded", "captures_durable"), ("events_recorded", "events_durable")):
        if (type(marker.get(recorded)) is not int or type(marker.get(durable)) is not int
                or marker[recorded] != marker[durable] or marker[durable] < 0):
            raise ValueError("Checkpoint recorded/durable counts must converge")
    if (marker["captures_durable"] + marker["events_durable"] != frontier["durable_frames"]
            or marker.get("pending_content_records") != 0
            or marker.get("pending_array_cache_entries") != 0):
        raise ValueError("Unacknowledged content cannot be published")
    offset, next_frame = len(MAGIC), 1
    required = {"offset", "bytes", "sha256", "group_sequence", "first_frame", "last_frame",
                "frame_count", "oversized_singleton", "reason"}
    for number, group in enumerate(groups, 1):
        if type(group) is not dict or set(group) != required:
            raise ValueError("Exact group receipt fields required")
        if any(type(group[k]) is not int for k in ("offset", "bytes", "group_sequence", "first_frame", "last_frame", "frame_count")):
            raise ValueError("Exact group integer fields required")
        if (group["group_sequence"] != number or group["first_frame"] != next_frame
                or group["offset"] != offset or not 1 <= group["frame_count"] <= GROUP_FRAMES
                or group["last_frame"] != next_frame + group["frame_count"] - 1
                or not 1 <= group["bytes"] <= MAX_PACK
                or type(group["oversized_singleton"]) is not bool
                or group["oversized_singleton"] != (group["bytes"] > GROUP_BYTES)
                or group["bytes"] > GROUP_BYTES and group["frame_count"] != 1
                or type(group["sha256"]) is not str or HEX.fullmatch(group["sha256"]) is None
                or type(group["reason"]) is not str or not 1 <= len(group["reason"]) <= 256):
            raise ValueError("Group bounds or prefix continuity differ")
        offset += group["bytes"]
        next_frame = group["last_frame"] + 1
    if offset != file["bytes"] or next_frame - 1 != frontier["durable_frames"]:
        raise ValueError("Acknowledged group plan does not cover the exact snapshot")
    return groups


class RecordReader:
    def __init__(self, path):
        self.fd = os.open(path, os.O_RDONLY)
    def raw(self, locator, digest):
        value = _read_exact(self.fd, locator["bytes"], locator["offset"])
        if hashlib.sha256(value).hexdigest() != digest:
            raise ValueError("Retained content changed after index validation")
        return value
    def content(self, locator, key):
        return self.raw(locator, key.split(":")[1])
    def close(self):
        os.close(self.fd)
