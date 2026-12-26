"""Append-only typed frames. A successful frame has one fsync and exact readback."""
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

MAGIC = b"HN4AF02\n"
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
    def __init__(self, path):
        self.path = Path(path)
        self.fd = os.open(self.path, os.O_RDWR | os.O_APPEND | os.O_CREAT | os.O_EXCL, 0o600)
        self._write, self._sync = os.write, os.fsync
        self.written = 0
        self.sequence = 0
        self.previous = bytes(32)
        self.open_frame = False
        self.poisoned = False
        self.closed = False
        self.sync_attempts = self.sync_returned = self.frames_acknowledged = 0
        self.timing = {}
        try:
            self._write_all(MAGIC)
            self._timed("header_fsync", self._sync, self.fd)
            if _read_exact(self.fd, len(MAGIC), 0) != MAGIC:
                raise OSError("Aggregate header readback differs")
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

    def _verify_current_frame(self):
        length = self.written - self.start
        actual = hashlib.sha256()
        at = 0
        while at < length:
            piece = _read_exact(self.fd, min(1 << 20, length - at), self.start + at)
            actual.update(piece)
            at += len(piece)
        if actual.digest() != self.digest.digest() or os.fstat(self.fd).st_size != self.written:
            raise OSError("Current aggregate frame readback or extent differs")
        return length

    def finish(self, metadata):
        if self.closed or self.poisoned or not self.open_frame:
            raise RuntimeError("Only a complete active frame may be finalized")
        manifest, raw = self._timed("commit_metadata", self._commit_metadata, metadata)
        try:
            self._push(RECORD.pack(COMMIT, len(raw), hashlib.sha256(raw).digest()))
            self._push(raw)
            self.sync_attempts += 1
            self._timed("frame_fsync", self._sync, self.fd)
            self.sync_returned += 1
            length = self._timed("frame_readback_and_hash", self._verify_current_frame)
        except BaseException:
            self.poisoned = True
            raise
        self.previous = self.digest.digest()
        self.open_frame = False
        self.frames_acknowledged += 1
        return manifest, {"path": FILE, "offset": self.start, "bytes": length,
            "sha256": self.previous.hex(), "manifest_sha256": hashlib.sha256(raw).hexdigest()}

    def close(self):
        if self.closed:
            return
        bad = self.open_frame or self.poisoned
        try: os.close(self.fd)
        finally: self.closed = True
        if bad:
            raise OSError("Aggregate close retains an unfinished or failed frame")


def scan_log(path, *, allow_failed=False):
    """Validate one complete observed file snapshot; partial tails always reject."""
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
            magic, kind, number, begin_len, begin_hash, prior = FRAME.unpack(header)
            if (magic != FRAME_MAGIC or kind not in (EVENT, CAPTURE) or number != sequence + 1
                    or begin_len > (MAX_CAPTURE_META if kind == CAPTURE else MAX_META)
                    or prior != previous or begin_len > size - offset):
                raise ValueError("Frame header/kind/sequence/chain differs")
            begin_offset = offset
            raw = _read_exact(fd, begin_len, offset); offset += begin_len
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
                code, length, expected = RECORD.unpack(rh)
                if (code not in NAMES and code != COMMIT) or (kind == EVENT and code != COMMIT):
                    raise ValueError("Unknown record kind before payload read")
                if (length > MAX_PACK or length > size - offset
                        or offset - start + length > MAX_PACK or (code == COMMIT and length > MAX_CAPTURE_META)):
                    raise ValueError("Record length exceeds frame/file bounds")
                record_offset = offset
                value = _read_exact(fd, length, offset); offset += length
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
            sequence += 1; previous = digest.digest()
        after = os.fstat(fd)
        if (before.st_dev, before.st_ino, before.st_size, before.st_mtime_ns) != (
                after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns):
            raise ValueError("Aggregate changed during complete snapshot scan")
        return {"path": path, "records": records, "captures": captures, "events": events,
                "bytes": size, "frame_count": sequence, "last_frame_sha256": previous.hex()}
    finally:
        os.close(fd)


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
