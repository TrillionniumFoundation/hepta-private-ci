"""SOURCE_ONLY exact streamed JSON in deterministically bounded gzip stored blocks."""
from fractions import Fraction
import hashlib
import json
import os
import struct
import zlib
from bridge_native_io import need, issue, direct, close_fd, sync_directory

PART = 4*1048576
LOGICAL_CAP = 2*1024**3
PHYSICAL_CAP = LOGICAL_CAP + 256*1024
STREAM_CAP = 16


class Budget:
    def __init__(self):
        self.logical = self.physical = self.streams = self.parts = 0

    def report(self):
        return dict(logical_bytes=self.logical, physical_bytes=self.physical,
                    streams_started=self.streams, parts_started=self.parts,
                    logical_cap=LOGICAL_CAP, physical_cap=PHYSICAL_CAP,
                    stream_cap=STREAM_CAP, part_bytes=PART, part_count_cap=528)


def json_fragments(value, counters, depth=0):
    need(depth <= 80, "exact JSON depth")
    counters["nodes"] += 1
    need(counters["nodes"] <= 30000000, "exact JSON node cap")
    if value is None:
        yield b"null"
    elif type(value) is bool:
        yield b"true" if value else b"false"
    elif type(value) is int:
        need(value.bit_length() <= 65536, "bounded exact integer")
        if value.bit_length() <= 53:
            yield str(value).encode("ascii")
        else:
            yield b'{"integer_hex":'
            yield json.dumps(hex(value)).encode("ascii")
            yield b"}"
    elif type(value) is Fraction:
        need(max(value.numerator.bit_length(), value.denominator.bit_length()) <= 65536,
             "bounded exact fraction")
        yield b'{"denominator_hex":'
        yield json.dumps(hex(value.denominator)).encode("ascii")
        yield b',"numerator_hex":'
        yield json.dumps(hex(value.numerator)).encode("ascii")
        yield b"}"
    elif type(value) is bytes:
        need(len(value) <= 4*1048576, "bounded actual raw leaf")
        yield b'{"bytes_hex":"'
        for start in range(0, len(value), 32768):
            yield value[start:start+32768].hex().encode("ascii")
        yield b'"}'
    elif type(value) is str:
        need(len(value) <= 1048576, "bounded exact text")
        yield json.dumps(value, ensure_ascii=True).encode("ascii")
    elif type(value) in (tuple, list):
        yield b"["
        for index, child in enumerate(value):
            if index:
                yield b","
            yield from json_fragments(child, counters, depth+1)
        yield b"]"
    elif type(value) is dict:
        need(all(type(k) is str and len(k) <= 256 for k in value), "bounded string keys")
        yield b"{"
        for index, key in enumerate(sorted(value)):
            if index:
                yield b","
            yield json.dumps(key, ensure_ascii=True).encode("ascii")
            yield b":"
            yield from json_fragments(value[key], counters, depth+1)
        yield b"}"
    else:
        raise TypeError("exact journal contains an unsupported object")


def small_exact(value, cap=4*1048576):
    pieces = []
    total = 0
    counters = {"nodes": 0}
    for fragment in json_fragments(value, counters):
        total += len(fragment)
        need(total+1 <= cap, "small exact JSON cap")
        pieces.append(fragment)
    return b"".join(pieces)+b"\n"


class StoredGzip:
    """One physical copy; actual-written prefix hashes survive interrupted writes.

    The logical prefix counts accepted serializer bytes, including pending bytes
    not yet written. Only COMPLETE identifies a full decodable gzip/JSON object.
    """
    def __init__(self, root, label, budget, row):
        need(type(label) is str and label.replace("_", "").isalnum()
             and len(label) <= 40, "fixed stream label")
        need(type(row) is dict and not row and budget.streams < STREAM_CAP, "fresh bounded stream")
        budget.streams += 1
        self.root, self.label, self.budget, self.row = root, label, budget, row
        self.fd = self.part = self.part_hash = None
        self.pending = bytearray()
        self.raw_hash, self.wire_hash = hashlib.sha256(), hashlib.sha256()
        self.crc, self.logical, self.physical, self.blocks = 0, 0, 0, 0
        self.ended = False
        row.update(status="STARTED", label=label, parts=[], logical_bytes_accepted=0,
            physical_bytes_written=0, stored_blocks=0, first_error=None,
            logical_hash_is_complete_artifact_only_if_status_COMPLETE=True,
            coding="canonical exact hex JSON newline; RFC1952 gzip with stored DEFLATE blocks")
    def start(self):
        self._write(b"\x1f\x8b\x08\x00\x00\x00\x00\x00\x00\xff")

    def _open(self):
        need(self.budget.parts < 528, "total segmented file count")
        name = self.label+".%04d.private.json.gzpart" % len(self.row["parts"])
        self.part = dict(name=name, status="OPENING", bytes=0, file_synced=False,
                         directory_synced=False, secondary_errors=[])
        self.row["parts"].append(self.part)
        self.budget.parts += 1
        path = direct(self.root, name)
        self.fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL |
                          os.O_NOFOLLOW | os.O_CLOEXEC, 0o600)
        self.part["status"] = "WRITING"
        self.part_hash = hashlib.sha256()

    def _close_part(self):
        if self.fd is None:
            return
        fd, self.fd = self.fd, None
        primary = None
        try:
            os.fsync(fd)
            self.part["file_synced"] = True
            sync_directory(self.root, self.part)
        except BaseException as error:
            primary = error
            self.part["first_error"] = issue(error)
        finally:
            primary = close_fd(fd, self.part, primary, "segment close")
            self.part["sha256"] = self.part_hash.hexdigest()
            self.part["status"] = "COMPLETE" if primary is None else "FAILED"
        if primary is not None:
            raise primary

    def _write(self, raw):
        offset = 0
        need(self.budget.physical+len(raw) <= PHYSICAL_CAP, "total gzip physical byte cap")
        while offset < len(raw):
            if self.fd is None:
                self._open()
            count = min(len(raw)-offset, PART-self.part["bytes"], 65536)
            written = os.write(self.fd, raw[offset:offset+count])
            need(type(written) is int and 0 < written <= count, "actual segment write progress")
            actual = raw[offset:offset+written]
            self.part_hash.update(actual)
            self.wire_hash.update(actual)
            self.part["bytes"] += written
            self.physical += written
            self.budget.physical += written
            offset += written
            self.row["physical_bytes_written"] = self.physical
            if self.part["bytes"] == PART:
                self._close_part()

    def _block(self, raw):
        need(0 < len(raw) <= 65535, "nonfinal stored block length")
        self._write(b"\0"+struct.pack("<HH", len(raw), len(raw)^65535))
        self._write(raw)
        self.blocks += 1
        self.row["stored_blocks"] = self.blocks

    def feed(self, raw):
        need(not self.ended and type(raw) is bytes, "active byte serializer")
        need(self.budget.logical+len(raw) <= LOGICAL_CAP, "total logical journal cap")
        self.logical += len(raw)
        self.budget.logical += len(raw)
        self.row["logical_bytes_accepted"] = self.logical
        self.raw_hash.update(raw)
        self.crc = zlib.crc32(raw, self.crc)
        offset = 0
        while offset < len(raw):
            take = min(65535-len(self.pending), len(raw)-offset)
            self.pending.extend(raw[offset:offset+take])
            offset += take
            if len(self.pending) == 65535:
                self._block(bytes(self.pending))
                self.pending.clear()

    def finish(self):
        need(not self.ended, "one gzip finish")
        self.ended = True
        if self.pending:
            self._block(bytes(self.pending))
            self.pending.clear()
        self._write(b"\x01\x00\x00\xff\xff")
        self._write(struct.pack("<II", self.crc & 0xffffffff, self.logical & 0xffffffff))
        self._close_part()
        self.row.update(status="COMPLETE", logical_bytes=self.logical,
            logical_sha256=self.raw_hash.hexdigest(), physical_bytes=self.physical,
            physical_sha256=self.wire_hash.hexdigest(), crc32=self.crc & 0xffffffff,
            complete_stored_blocks=self.blocks+1, no_whole_file_duplicate=True)
        need(self.physical == self.logical+5*self.blocks+23, "exact stored-gzip size")
        return dict(bytes=self.logical, sha256=self.raw_hash.hexdigest())

    def fail(self, error):
        self.ended = True
        self.row.update(status="FAILED", first_error=issue(error),
            logical_prefix_sha256=self.raw_hash.hexdigest(),
            physical_prefix_sha256=self.wire_hash.hexdigest(),
            pending_buffer_bytes_not_a_written_offset=len(self.pending))
        try:
            self._close_part()
        except BaseException as secondary:
            self.row.setdefault("secondary_errors", []).append(issue(secondary))
        return self.row


def retain_stream(root, label, value, budget, row):
    sink = None
    try:
        # Attach the row before constructing or serializing any journal.
        sink = StoredGzip(root, label, budget, row)
        sink.start()
        counters = row["serialization"] = {"nodes": 0}
        for fragment in json_fragments(value, counters):
            sink.feed(fragment)
        sink.feed(b"\n")
        return sink.finish()
    except BaseException as error:
        if sink is not None:
            sink.fail(error)
        else:
            row.update(status="FAILED_BEFORE_SINK_RETURN", first_error=issue(error))
        raise
