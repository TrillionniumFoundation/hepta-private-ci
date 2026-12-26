"""Bounded private bytes and lossless logical objects under the original CPU600 Owner."""
import hashlib
import json
import os
from pathlib import Path
import stat
import time

MIB = 1 << 20
PART_BYTES = 4 * MIB - 4096
PARTS = 24
LOGICAL_BYTES = 97714176
JOURNAL_BYTES = 131072
MANIFEST_BYTES = 65536
OUTPUT_NAMESPACE = "ndu-usps-next512-at-evaluation-282018167c22-v1/context_records_v1"
ARTIFACTS = tuple("STREAM_%02d.bin" % i for i in range(PARTS)) + (
    "STORAGE_JOURNAL.jsonl", "STORAGE_MANIFEST.json",
    "hepta-input-attestation.json", "hepta-process-resources.json")


def need(ok, code):
    if not ok:
        raise ValueError(code)


def pin(raw):
    return dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())


def unique(raw):
    def pairs(items):
        result = {}
        for k, v in items:
            need(k not in result, "duplicate_JSON_key")
            result[k] = v
        return result
    return json.loads(raw, object_pairs_hook=pairs,
                      parse_constant=lambda _: need(False, "nonfinite_JSON"))


def canonical(value, cap):
    output = bytearray()
    for part in json.JSONEncoder(sort_keys=True, separators=(",", ":"),
                                 ensure_ascii=True, allow_nan=False).iterencode(value):
        need(len(output) + len(part) + 1 <= cap, "bounded_JSON_output")
        output.extend(part.encode("ascii"))
    output.extend(b"\n")
    return bytes(output)


def stamp(st):
    return [st.st_dev, st.st_ino, st.st_mode, st.st_uid, st.st_gid, st.st_nlink,
            st.st_size, str(st.st_mtime_ns), str(st.st_ctime_ns)]


class IO:
    """Explicit named application I/O. Imports/native I/O and original Owner transport are separate."""
    def __init__(self, deadline):
        self.deadline = deadline
        self.work = dict(read_bytes=0, written_bytes=0, read_calls=0, write_calls=0,
                         opens=0, fsyncs=0, mkdir_calls=0, mkdir_returned=0,
                         requested_read_bytes=0, requested_write_bytes=0)
        self.caps = dict(read_bytes=8 << 30, written_bytes=100663296,
                         read_calls=160000, write_calls=4096, opens=32768, fsyncs=4096, mkdir_calls=8)

    def tick(self):
        need(time.monotonic() < self.deadline, "outer_absolute_deadline")

    def reserve(self, key, n=1):
        self.tick()
        need(type(n) is int and n >= 0 and self.work[key] + n <= self.caps[key],
             "physical_IO_limit:" + key)
        self.work[key] += n

    def parent(self, path):
        p = Path(path)
        need(p.is_absolute() and str(p) == str(path) and ".." not in p.parts
             and p.name not in ("", ".", ".."), "absolute_normalized_path")
        self.reserve("opens")
        fd = os.open("/", os.O_RDONLY | os.O_DIRECTORY | os.O_CLOEXEC)
        try:
            for component in p.parts[1:-1]:
                self.reserve("opens")
                other = os.open(component, os.O_RDONLY | os.O_DIRECTORY |
                                os.O_NOFOLLOW | os.O_CLOEXEC, dir_fd=fd)
                os.close(fd)
                fd = other
            return fd, p.name
        except BaseException:
            os.close(fd)
            raise

    def opened(self, path, flags, mode=0o600):
        parent, name = self.parent(path)
        try:
            self.reserve("opens")
            return os.open(name, flags | os.O_NOFOLLOW | os.O_CLOEXEC, mode, dir_fd=parent)
        finally:
            os.close(parent)

    def sync(self, fd):
        self.reserve("fsyncs")
        os.fsync(fd)

    def write(self, fd, raw):
        view = memoryview(raw)
        offset = 0
        while offset < len(raw):
            self.tick()
            n = min(65536, len(raw) - offset)
            need(self.work["written_bytes"] + n <= self.caps["written_bytes"], "physical_write_bytes")
            self.reserve("write_calls")
            self.work["requested_write_bytes"] += n
            actual = os.write(fd, view[offset:offset+n])
            self.work["written_bytes"] += actual
            need(actual > 0, "positive_write_progress")
            offset += actual

    def read(self, path, maximum, expected=None, *, private=False):
        self.tick()
        fd = self.opened(path, os.O_RDONLY | os.O_NONBLOCK)
        try:
            before = os.fstat(fd)
            need(stat.S_ISREG(before.st_mode) and 0 <= before.st_size <= maximum,
                 "bounded_regular_input")
            if private:
                need(before.st_uid == os.geteuid() and before.st_nlink == 1
                     and not before.st_mode & 0o077, "private_single_link_input")
            chunks, left = [], before.st_size
            while left:
                n = min(65536, left)
                need(self.work["read_bytes"] + n <= self.caps["read_bytes"], "physical_read_bytes")
                self.reserve("read_calls")
                self.work["requested_read_bytes"] += n
                raw = os.read(fd, n)
                self.work["read_bytes"] += len(raw)
                need(raw, "unexpected_input_EOF")
                chunks.append(raw)
                left -= len(raw)
            after = os.fstat(fd)
            current = Path(path).lstat()
            need(stamp(before) == stamp(after) == stamp(current), "input_changed_during_read")
            body = b"".join(chunks)
            observed = pin(body)
            if expected is not None:
                need(observed == expected, "whole_input_pin")
            return body, dict(path=str(path), pin=observed, metadata=stamp(before))
        finally:
            os.close(fd)


    def proc(self, path, maximum):
        need(path in ("/proc/self/maps", "/proc/cpuinfo") and maximum <= 4*MIB,
             "fixed_noncredential_proc_file")
        # /proc/self is a symlink; bind the same process through its numeric PID.
        actual = "/proc/%d/maps" % os.getpid() if path == "/proc/self/maps" else path
        fd = self.opened(actual, os.O_RDONLY | os.O_NONBLOCK)
        try:
            output = bytearray()
            while True:
                n = min(65536, maximum + 1 - len(output))
                need(n > 0 and self.work["read_bytes"] + n <= self.caps["read_bytes"],
                     "bounded_proc_read")
                self.reserve("read_calls")
                self.work["requested_read_bytes"] += n
                raw = os.read(fd, n)
                self.work["read_bytes"] += len(raw)
                output.extend(raw)
                need(len(output) <= maximum, "proc_file_size_cap")
                if not raw:
                    return bytes(output)
        finally:
            os.close(fd)

    def mkdir(self, path):
        parent, name = self.parent(path)
        try:
            self.reserve("mkdir_calls")
            os.mkdir(name, 0o700, dir_fd=parent)
            self.work["mkdir_returned"] += 1
            self.reserve("opens")
            fd = os.open(name, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW | os.O_CLOEXEC,
                         dir_fd=parent)
            try:
                st = os.fstat(fd)
                need(stat.S_ISDIR(st.st_mode) and st.st_uid == os.geteuid()
                     and not st.st_mode & 0o077, "new_private_owned_directory")
                self.sync(fd)
            finally:
                os.close(fd)
            self.sync(parent)
        finally:
            os.close(parent)

    def new(self, path, raw):
        fd = self.opened(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL)
        try:
            self.write(fd, raw)
            self.sync(fd)
        finally:
            os.close(fd)
        observed, identity = self.read(path, len(raw), pin(raw), private=True)
        need(observed == raw, "new_file_full_readback")
        parent, _ = self.parent(path)
        try:
            self.sync(parent)
        finally:
            os.close(parent)
        return identity


class SegmentedOutput:
    """One owned append-only byte stream; each logical name is admitted once."""
    def __init__(self, io, root, allowed, *, stage, group):
        need(type(allowed) is dict and 1 <= len(allowed) <= 48
             and all(type(n) is str and Path(n).name == n and
                     type(c) is int and 0 < c <= 16*MIB for n, c in allowed.items()),
             "fixed_logical_output_inventory")
        self.io, self.root, self.allowed = io, Path(root), dict(allowed)
        self.stage, self.group = stage, group
        self.output_namespace = OUTPUT_NAMESPACE
        self.total, self.documents, self.journal = 0, [], bytearray()
        self.sizes = [0] * PARTS
        self.hashers = [hashlib.sha256() for _ in range(PARTS)]
        self.identities = []
        self.closed = False
        for name in ARTIFACTS[:PARTS]:
            self.identities.append(io.new(self.root / name, b""))
        self.journal_identity = io.new(self.root / "STORAGE_JOURNAL.jsonl", b"")

    def journal_row(self, value):
        raw = canonical(value, 8192)
        need(len(self.journal) + len(raw) <= JOURNAL_BYTES, "physical_journal_cap")
        path = self.root / "STORAGE_JOURNAL.jsonl"
        fd = self.io.opened(path, os.O_WRONLY | os.O_APPEND)
        try:
            need(stamp(os.fstat(fd)) == self.journal_identity["metadata"], "journal_current_identity")
            self.io.write(fd, raw)
            self.io.sync(fd)
        finally:
            os.close(fd)
        self.journal.extend(raw)
        body, self.journal_identity = self.io.read(path, JOURNAL_BYTES, pin(self.journal), private=True)
        need(body == self.journal, "whole_journal_readback")

    def __call__(self, name, raw):
        need(not self.closed and type(raw) is bytes and name in self.allowed
             and 0 < len(raw) <= self.allowed[name]
             and not any(r["name"] == name for r in self.documents), "one_logical_create_only_write")
        need(self.total + len(raw) <= LOGICAL_BYTES, "group_logical_output_cap")
        expected = pin(raw)
        position, remaining, ranges = self.total, len(raw), []
        while remaining:
            part, offset = divmod(position, PART_BYTES)
            need(part < PARTS and offset == self.sizes[part], "physical_stream_position")
            amount = min(remaining, PART_BYTES - offset)
            ranges.append(dict(part=part, offset=offset, bytes=amount))
            position += amount
            remaining -= amount
        record = dict(name=name, pin=expected, ranges=ranges, complete=False, returned_bytes=0)
        self.documents.append(record)
        self.journal_row(dict(event="START", ordinal=len(self.documents)-1, **record))
        self.total += len(raw)  # reservation survives a partial write
        source_offset = 0
        for item in ranges:
            i, offset, n = item["part"], item["offset"], item["bytes"]
            path = self.root / ARTIFACTS[i]
            fd = self.io.opened(path, os.O_RDWR)
            try:
                before = os.fstat(fd)
                need(stamp(before) == self.identities[i]["metadata"]
                     and before.st_nlink == 1 and before.st_size == offset,
                     "owned_part_before_append")
                os.lseek(fd, offset, os.SEEK_SET)
                piece = raw[source_offset:source_offset+n]
                self.io.write(fd, piece)
                self.io.sync(fd)
            finally:
                os.close(fd)
            self.sizes[i] += n
            self.hashers[i].update(piece)
            whole, identity = self.io.read(path, PART_BYTES,
                dict(bytes=self.sizes[i], sha256=self.hashers[i].hexdigest()), private=True)
            need(whole[offset:offset+n] == piece, "logical_piece_full_bytes_readback")
            self.identities[i] = identity
            record["returned_bytes"] += n
            source_offset += n
        need(source_offset == len(raw), "whole_logical_readback_length")
        record["complete"] = True
        self.journal_row(dict(event="COMPLETE", ordinal=len(self.documents)-1,
                              name=name, pin=expected))
        return expected

    def finish(self, success, first_error):
        need(not self.closed, "one_output_finalization")
        self.closed = True
        physical = {}
        for i, name in enumerate(ARTIFACTS[:PARTS]):
            expected = dict(bytes=self.sizes[i], sha256=self.hashers[i].hexdigest())
            _, row = self.io.read(self.root / name, PART_BYTES, expected, private=True)
            need(row == self.identities[i], "part_final_full_identity")
            physical[name] = expected
        journal = pin(self.journal)
        _, row = self.io.read(self.root / "STORAGE_JOURNAL.jsonl", JOURNAL_BYTES, journal, private=True)
        need(row == self.journal_identity, "journal_final_full_identity")
        physical["STORAGE_JOURNAL.jsonl"] = journal
        need(not success or all(r["complete"] for r in self.documents), "no_partial_success")
        result = dict(schema="hepta.usps-cloud.lossless-logical-storage.v1", stage=self.stage,
            group=self.group, output_namespace=self.output_namespace, complete=bool(success),
            first_error=first_error, logical_bytes_reserved=self.total,
            logical_bytes_returned=sum(r["returned_bytes"] for r in self.documents),
            documents=self.documents, physical=physical, part_bytes=PART_BYTES,
            physical_IO_before_manifest=dict(self.io.work), append_only=True,
            uncommitted_START_is_not_retry_permission=True)
        raw = canonical(result, MANIFEST_BYTES)
        self.io.new(self.root / "STORAGE_MANIFEST.json", raw)
        return result, pin(raw)
