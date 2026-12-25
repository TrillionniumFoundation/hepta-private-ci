"""Pre-reserved bounded reads; returned bytes and the first failure are never discarded."""
import hashlib
import io
import math
import os
from pathlib import Path
import stat
import time
import zipfile
from bounded_npz import npy, identity, HEADER_LIMIT, ARCHIVE_LIMIT, PAYLOAD_LIMIT
from exact_cost import need

CAPS = dict(input_file_read_attempts=900, input_file_read_returned=900, input_bytes_read=8 << 30,
    NPZ_open_attempts=336, NPZ_open_returned=336, NPY_member_read_attempts=9408,
    NPY_member_read_returned=9408, NPY_uncompressed_bytes_read=3 << 30)
STAT = ("st_dev", "st_ino", "st_mode", "st_nlink", "st_size", "st_mtime_ns", "st_ctime_ns")
FILE_LIMIT = 1 << 27
BYTE_KEYS = ("input_bytes_read", "NPY_uncompressed_bytes_read")


def close_preserving(stream, failures, stage):
    if stream is None:
        return None
    try:
        stream.close()
    except BaseException as error:
        failures.append(dict(stage=stage, type=type(error).__name__, message=str(error)))
        return error
    return None


def trace_line(stream, evidence, line_limit=1 << 24, volume_limit=1 << 27):
    allowance = min(line_limit, volume_limit - evidence["data_bytes"])
    need(type(line_limit) is type(volume_limit) is int
         and 0 < line_limit <= 1 << 24 and 0 < volume_limit <= 1 << 27
         and allowance >= 0 and evidence["sentinel_bytes"] == 0, "remaining_original_trace_extent")
    evidence["line_read_calls"] += 1
    raw = stream.readline(allowance + 1)
    evidence["bytes_read"] += len(raw)
    evidence["data_bytes"] += min(len(raw), allowance)
    evidence["sentinel_bytes"] += max(0, len(raw) - allowance)
    need(raw.endswith(b"\n") and len(raw) <= allowance and evidence["bytes_read"] <= volume_limit,
         "bounded_complete_original_baseline_trace_row")
    evidence["lines"] += 1
    return raw


def trace_eof(stream, evidence, volume_limit=1 << 27):
    need(type(volume_limit) is int and 0 < volume_limit <= 1 << 27 and evidence["sentinel_bytes"] == 0
         and evidence["data_bytes"] <= volume_limit, "one_reserved_trace_EOF_sentinel")
    evidence["eof_read_calls"] += 1
    tail = stream.read(1)
    evidence["bytes_read"] += len(tail)
    evidence["sentinel_bytes"] += len(tail)
    need(tail == b"", "whole_original_trace_EOF")
    evidence["eof_checked"] = True


class Reads:
    def __init__(self, checkpoint, caps=None):
        self.checkpoint, self.caps = checkpoint, dict(CAPS if caps is None else caps)
        self.actual, self.events, self.cleanup_failures = dict.fromkeys(self.caps, 0), [], []
        self.wall_ns = self.cpu_ns = 0
        self.byte_reservations = {k: dict(attempted=0, admitted=0, completed=0, failed=0, refused=0,
            reserved_bytes=0, returned_bytes=0, released_unused_bytes=0,
            outstanding_bytes=0, maximum_outstanding_bytes=0) for k in BYTE_KEYS if k in self.caps}
        self.first_rejection = None

    def reject(self, kind, key, amount, tag):
        if self.first_rejection is None:
            self.first_rejection = dict(kind=kind, field=key, amount=amount, tag=tag,
                actual=self.actual.get(key), cap=self.caps.get(key))

    def bump(self, key, value):
        need(key in self.caps and type(value) is int and value >= 0, "registered_cache_counter")
        if key in self.byte_reservations:
            self.actual[key] += value
            self.byte_reservations[key]["returned_bytes"] += value
            self.reject("unreserved_returned_bytes", key, value, None)
            raise ValueError("cache_bytes_require_prior_reservation")
        if self.actual[key] + value > self.caps[key]:
            self.reject("counter_request_refused", key, value, None)
            raise ValueError("bounded_baseline_evidence_read_work")
        self.actual[key] += value

    def admit(self, key, amount, tag):
        need(key in self.byte_reservations and type(amount) is int and amount >= 0,
             "byte_reservation_request")
        row = self.byte_reservations[key]
        row["attempted"] += 1
        if self.actual[key] + row["outstanding_bytes"] + amount > self.caps[key]:
            row["refused"] += 1
            self.reject("byte_request_refused_before_read", key, amount, tag)
            raise ValueError("reserved_baseline_byte_capacity")
        row["admitted"] += 1
        row["reserved_bytes"] += amount
        row["outstanding_bytes"] += amount
        row["maximum_outstanding_bytes"] = max(row["maximum_outstanding_bytes"], row["outstanding_bytes"])
        return dict(key=key, reserved=amount, returned=0, released=False, tag=tag)

    def consume(self, ticket, amount):
        need(ticket["released"] is False and type(amount) is int and amount >= 0,
             "live_byte_reservation")
        key, row = ticket["key"], self.byte_reservations[ticket["key"]]
        covered = min(amount, max(0, ticket["reserved"] - ticket["returned"]))
        self.actual[key] += amount
        row["returned_bytes"] += amount
        ticket["returned"] += amount
        row["outstanding_bytes"] -= covered
        if ticket["returned"] > ticket["reserved"] or self.actual[key] > self.caps[key]:
            self.reject("returned_bytes_exceed_admission", key, amount, ticket["tag"])
            raise ValueError("actual_byte_overrun_retained")

    def release(self, ticket, complete):
        need(ticket["released"] is False and type(complete) is bool, "one_byte_reservation_release")
        row = self.byte_reservations[ticket["key"]]
        unused = max(0, ticket["reserved"] - ticket["returned"])
        row["outstanding_bytes"] -= unused
        row["released_unused_bytes"] += unused
        row["completed" if complete else "failed"] += 1
        ticket["released"] = True

    def read(self, path, expected=None, limit=FILE_LIMIT):
        path = Path(path)
        need(path.is_absolute() and path.resolve(strict=True) == path
             and type(limit) is int and 0 < limit <= FILE_LIMIT,
             "canonical_owned_baseline_evidence")
        event = dict(path=str(path), expected=expected, complete=False, bytes_read=0, reserved_bytes=None)
        self.events.append(event)
        self.bump("input_file_read_attempts", 1)
        wall, cpu = time.perf_counter_ns(), time.process_time_ns()
        ticket = stream = primary = None
        try:
            self.checkpoint()
            before = path.lstat()
            need(stat.S_ISREG(before.st_mode) and before.st_nlink == 1 and before.st_size <= limit,
                 "single_link_bounded_baseline_original")
            if expected is not None:
                need(type(expected) is dict and set(expected) == {"bytes", "sha256"}
                     and type(expected["bytes"]) is int and before.st_size == expected["bytes"],
                     "origin_file_declared_extent")
            ticket = self.admit("input_bytes_read", before.st_size + 1, str(path))
            event["reserved_bytes"] = ticket["reserved"]
            chunks, digest = [], hashlib.sha256()
            fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
            try:
                stream = os.fdopen(fd, "rb")
            except BaseException as error:
                try:
                    os.close(fd)
                except BaseException as cleanup:
                    self.cleanup_failures.append(dict(stage="raw_fd", type=type(cleanup).__name__, message=str(cleanup)))
                raise error
            opened = os.fstat(stream.fileno())
            need(all(getattr(opened, k) == getattr(before, k) for k in STAT), "same_origin_open_inode")
            while True:
                self.checkpoint()
                block = stream.read(min(1 << 20, ticket["reserved"] - ticket["returned"]))
                event["bytes_read"] += len(block)
                self.consume(ticket, len(block))
                if not block:
                    break
                need(event["bytes_read"] <= before.st_size, "origin_read_extent_cap")
                chunks.append(block)
                digest.update(block)
            last_fd, last = os.fstat(stream.fileno()), path.lstat()
            need(all(getattr(before, k) == getattr(last_fd, k) == getattr(last, k) for k in STAT),
                 "whole_origin_file_stable")
            raw = b"".join(chunks)
            observed = dict(bytes=len(raw), sha256=digest.hexdigest())
            need(len(raw) == before.st_size and (expected is None or observed == expected),
                 "entire_baseline_origin_bytes")
            self.bump("input_file_read_returned", 1)
            event.update(observed=observed, complete=True)
            return raw, observed
        except BaseException as error:
            primary = error
            event["failure"] = dict(type=type(error).__name__, message=str(error))
            raise
        finally:
            error = close_preserving(stream, self.cleanup_failures, "file:" + str(path))
            if error is not None:
                event["cleanup_failure"] = self.cleanup_failures[-1]
                event["complete"] = False
            if ticket is not None:
                self.release(ticket, event["complete"])
            event.update(wall_ns=time.perf_counter_ns()-wall, cpu_ns=time.process_time_ns()-cpu)
            self.wall_ns += event["wall_ns"]
            self.cpu_ns += event["cpu_ns"]
            if primary is None and error is not None:
                raise error

    def selected(self, raw, inventory, layouts, checkpoint):
        need(type(raw) is bytes and len(raw) <= ARCHIVE_LIMIT and type(inventory) is set
             and 1 <= len(inventory) <= 256 and set(layouts) <= inventory, "bounded_NPZ_contract")
        self.bump("NPZ_open_attempts", 1)
        archive = primary = None
        try:
            archive = zipfile.ZipFile(io.BytesIO(raw))
            infos = archive.infolist()
            names = [item.filename for item in infos]
            need(len(infos) == len(inventory) and len(set(names)) == len(names) and set(names) == inventory,
                 "exact_NPZ_inventory_no_duplicates")
            need(sum(i.file_size for i in infos) <= PAYLOAD_LIMIT + 256*(HEADER_LIMIT+12),
                 "NPZ_declared_payload_cap")
            for info in infos:
                name, mode = info.filename, stat.S_IFMT(info.external_attr >> 16)
                need(name.endswith(".npy") and name[:-4] and name[:-4].isascii()
                     and all(c.isalnum() or c == "_" for c in name[:-4])
                     and not info.is_dir() and mode in (0, stat.S_IFREG) and not (info.flag_bits & 1)
                     and info.compress_type in (zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED)
                     and 0 <= info.compress_size <= ARCHIVE_LIMIT
                     and 0 <= info.file_size <= PAYLOAD_LIMIT + HEADER_LIMIT + 12, "ordinary_NPZ_member")
            by_name = dict(zip(names, infos))
            outputs, evidence = {}, {}
            for name in sorted(layouts):
                checkpoint()
                descr, shape = layouts[name]
                info, extent = by_name[name], 8*math.prod(shape)
                need(extent <= info.file_size <= extent + HEADER_LIMIT + 12, "declared_selected_NPY_extent")
                self.bump("NPY_member_read_attempts", 1)
                ticket = self.admit("NPY_uncompressed_bytes_read", info.file_size + 1, name)
                stream = member_primary = None
                complete = False
                try:
                    pieces = []
                    stream = archive.open(info)
                    while True:
                        checkpoint()
                        block = stream.read(min(1 << 20, ticket["reserved"] - ticket["returned"]))
                        self.consume(ticket, len(block))
                        if not block:
                            break
                        need(ticket["returned"] <= info.file_size, "selected_NPY_stream_extent")
                        pieces.append(block)
                    member = b"".join(pieces)
                    need(len(member) == info.file_size, "actual_selected_NPY_extent")
                    payload = npy(member, descr, shape)
                    outputs[name] = payload
                    evidence[name] = dict(npy=identity(member), payload=identity(payload),
                        dtype=descr, shape=list(shape), crc32=info.CRC, compression=info.compress_type)
                    self.bump("NPY_member_read_returned", 1)
                    complete = True
                except BaseException as error:
                    member_primary = error
                    raise
                finally:
                    error = close_preserving(stream, self.cleanup_failures, "NPY:" + name)
                    self.release(ticket, complete and error is None)
                    if member_primary is None and error is not None:
                        raise error
            self.bump("NPZ_open_returned", 1)
            return outputs, evidence
        except BaseException as error:
            primary = error
            raise
        finally:
            error = close_preserving(archive, self.cleanup_failures, "NPZ")
            if primary is None and error is not None:
                raise error

    def require_closed(self):
        need(self.first_rejection is None and not self.cleanup_failures
             and all(self.actual[k] <= self.caps[k] for k in self.caps), "closed_byte_work_without_hidden_failure")
        for key, row in self.byte_reservations.items():
            need(row["attempted"] == row["admitted"] == row["completed"]
                 and row["failed"] == row["refused"] == row["outstanding_bytes"] == 0
                 and row["returned_bytes"] == self.actual[key]
                 and row["reserved_bytes"] == row["returned_bytes"] + row["released_unused_bytes"],
                 "all_byte_reservations_closed")

    def report(self):
        return dict(registered_caps=dict(self.caps), registered_work=dict(self.actual), events=list(self.events),
            read_wall_ns=self.wall_ns, read_cpu_ns=self.cpu_ns,
            byte_reservations={k:dict(v) for k,v in self.byte_reservations.items()},
            first_rejection=self.first_rejection, cleanup_failures=list(self.cleanup_failures),
            byte_scope="Actual bytes returned to Python; each read reserves declared extent plus one EOF byte. Internal codec CPU is process cost.",
            physical_model_calls=0, exp_log_calls=0)
