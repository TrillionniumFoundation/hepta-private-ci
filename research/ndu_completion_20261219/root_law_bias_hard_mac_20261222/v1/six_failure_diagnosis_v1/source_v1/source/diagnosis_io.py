"""One create-only diagnostic output; bounded file/NPY reads and durable complete streams."""
from fractions import Fraction
import gzip
import hashlib
import json
import os
from pathlib import Path
import stat
import time
from bounded_npz import read_pinned, read_json, selected
from diagnosis_math import need, record

CAPS = dict(input_file_read_attempts=384, input_file_read_returned=384, input_bytes_read=1 << 29,
    NPZ_open_attempts=99, NPZ_open_returned=99, NPY_member_read_attempts=3093,
    NPY_member_read_returned=3093, NPY_uncompressed_bytes_read=1 << 29)
LIMITS = dict(outer_seconds=900, work_seconds=870, cleanup_seconds=895,
    memory_max_bytes=1 << 29, CPU_percent=100, raw_output_bytes=1 << 28,
    output_bytes=1 << 27, start_free_bytes=1 << 29, keep_free_bytes=1 << 28,
    maximum_output_files=32, maximum_record_bytes=1 << 22,
    maximum_input_file_bytes=1 << 27, maximum_fsync_calls=4096, source_read_bytes=1 << 25,
    source_file_reads=128, fraction_bits=16384, fraction_operations=100000000)


def safe(value):
    if type(value) is Fraction:
        return record(value)
    if type(value) is dict:
        return {str(k): safe(v) for k, v in value.items()}
    if type(value) in (list, tuple):
        return [safe(v) for v in value]
    need(value is None or type(value) in (str, bool, int), "JSON_evidence_scalar_type")
    return value


def encoded(value):
    return (json.dumps(safe(value), sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n").encode()


class Sink:
    def __init__(self, runtime, name):
        need(name not in runtime.names and "/" not in name and name not in ("", ".", ".."),
             "one_owned_output_name")
        self.runtime, self.name, self.closed, self.size = runtime, name, False, 0
        self.path = runtime.output / name
        self.raw = self.path.open("xb", buffering=0)
        runtime.names.add(name)
        runtime.sinks.append(self)

    def write(self, data):
        need(not self.closed and type(data) in (bytes, bytearray, memoryview), "open_output_sink")
        self.runtime.check()
        need(self.runtime.output_bytes + len(data) <= LIMITS["output_bytes"], "reserved_total_output_bytes")
        view = memoryview(data)
        total = 0
        while total < len(view):
            count = self.raw.write(view[total:])
            need(type(count) is int and count > 0, "output_write_progress")
            total += count
            self.size += count
            self.runtime.output_bytes += count
            self.runtime.output_write_calls += 1
        return total

    def flush(self):
        self.raw.flush()

    def tell(self):
        return self.size

    def durable_close(self):
        if self.closed:
            return
        self.raw.flush()
        os.fsync(self.raw.fileno())
        self.runtime.fsync_calls += 1
        need(self.runtime.fsync_calls <= LIMITS["maximum_fsync_calls"], "fsync_cap")
        self.raw.close()
        self.closed = True


class Runtime:
    def __init__(self, output, inputs, started, boot_cost):
        self.output, self.inputs = Path(output), inputs
        self.started, self.boot_cost = started, boot_cost
        self.names, self.sinks, self.streams = set(), [], {}
        self.work = dict.fromkeys(CAPS, 0)
        self.output_bytes = self.raw_bytes = self.output_write_calls = self.fsync_calls = 0
        self.hash_output_bytes = 0
        self.closing = False
        self.first_reads, self.reads = {}, []
        need(self.output.is_absolute() and self.output.parent.resolve(strict=True) == self.output.parent
             and not self.output.exists() and not self.output.is_symlink(), "new_owned_diagnostic_output")
        disk = os.statvfs(self.output.parent)
        need(disk.f_bavail * disk.f_frsize >= LIMITS["start_free_bytes"], "diagnostic_start_free")
        self.output.mkdir(mode=0o700)
        self.syncdir(self.output.parent)
        self.check()

    def syncdir(self, path=None):
        fd = os.open(self.output if path is None else path, os.O_RDONLY | os.O_DIRECTORY)
        try:
            os.fsync(fd)
            self.fsync_calls += 1
            need(self.fsync_calls <= LIMITS["maximum_fsync_calls"], "fsync_cap")
        finally:
            os.close(fd)

    def check(self, sweep=False):
        limit = LIMITS["cleanup_seconds"] if self.closing else LIMITS["work_seconds"]
        need(time.monotonic_ns() - self.started[0] < limit * 1000000000, "diagnostic_cooperative_deadline")
        disk = os.statvfs(self.output)
        need(disk.f_bavail * disk.f_frsize >= LIMITS["keep_free_bytes"], "diagnostic_keep_free")
        if sweep:
            total, names = 0, set()
            for path in self.output.iterdir():
                info = path.lstat()
                need(stat.S_ISREG(info.st_mode) and info.st_nlink == 1, "ordinary_owned_output")
                names.add(path.name)
                total += info.st_size
            need(names == self.names and len(names) <= LIMITS["maximum_output_files"]
                 and total <= LIMITS["output_bytes"] and total == self.output_bytes,
                 "complete_bounded_output_sweep")

    def bump(self, name, amount):
        need(name in CAPS and type(amount) is int and amount >= 0
             and self.work[name] + amount <= CAPS[name], "diagnostic_registered_read_cap")
        self.work[name] += amount

    def read(self, key, as_json=False):
        need(key in self.inputs, "fixed_selected_input")
        item = self.inputs[key]
        pin = {k: item[k] for k in ("bytes", "sha256")}
        self.check()
        need(self.work["input_bytes_read"] + pin["bytes"] + 1 <= CAPS["input_bytes_read"],
             "whole_input_reserved_before_read")
        fn = read_json if as_json else read_pinned
        value = fn(item["path"], pin, self, self.check, limit=LIMITS["maximum_input_file_bytes"])
        self.first_reads.setdefault(key, pin)
        self.reads.append(key)
        return value

    def npz(self, key, inventory, layouts):
        raw = self.read(key)
        values, evidence = selected(raw, inventory, layouts, self, self.check)
        self.append("NPY_EVIDENCE.jsonl.gz", dict(input=key, archive=self.first_reads[key], members=evidence))
        return values, evidence

    def reserve_raw(self, raw):
        need(type(raw) is bytes and len(raw) <= LIMITS["maximum_record_bytes"]
             and self.raw_bytes + len(raw) <= LIMITS["raw_output_bytes"], "reserved_raw_evidence_bytes")
        self.raw_bytes += len(raw)

    def save(self, name, value):
        raw = encoded(value)
        self.reserve_raw(raw)
        sink = Sink(self, name)
        sink.write(raw)
        sink.durable_close()
        self.syncdir()
        self.check(sweep=True)

    def append(self, name, value):
        raw = encoded(value)
        self.reserve_raw(raw)
        if name not in self.streams:
            sink = Sink(self, name)
            self.streams[name] = (gzip.GzipFile(filename="", mode="wb", fileobj=sink, mtime=0), sink)
        self.streams[name][0].write(raw)

    def checkpoint_volume(self):
        for stream, sink in self.streams.values():
            stream.flush()
            sink.raw.flush()
            os.fsync(sink.raw.fileno())
            self.fsync_calls += 1
            need(self.fsync_calls <= LIMITS["maximum_fsync_calls"], "fsync_cap")
        self.syncdir()
        self.check(sweep=True)

    def close_streams(self):
        errors = []
        for name, (stream, sink) in self.streams.items():
            try:
                stream.close()
                sink.durable_close()
            except BaseException as error:
                errors.append(dict(file=name, type=type(error).__name__, message=str(error)))
        self.streams.clear()
        need(not errors, "diagnostic_stream_close_failure:" + json.dumps(errors))

    def final_inputs(self):
        need(set(self.first_reads) == set(self.inputs), "every_planned_selected_input_consumed")
        before = len(self.reads)
        for key in sorted(self.inputs):
            self.read(key)
        need(len(self.reads) - before == len(self.inputs), "all_selected_inputs_complete_final_read")
        self.save("INPUT_READBACK.json", dict(files=self.first_reads, read_order=self.reads,
            first_and_last_whole_bytes_equal=True, omitted_original_trace_payloads=True))

    def output_manifest(self):
        records = {}
        for name in sorted(self.names):
            self.check()
            path = self.output / name
            st = path.lstat()
            need(stat.S_ISREG(st.st_mode) and st.st_nlink == 1, "single_link_output_hash")
            digest, length = hashlib.sha256(), 0
            with path.open("rb") as stream:
                while True:
                    block = stream.read(1 << 20)
                    if not block:
                        break
                    digest.update(block)
                    length += len(block)
                    self.hash_output_bytes += len(block)
                    need(self.hash_output_bytes <= LIMITS["output_bytes"], "output_hash_read_bound")
                    self.check()
            after = path.lstat()
            need(length == st.st_size and all(getattr(after, k) == getattr(st, k) for k in
                 ("st_dev", "st_ino", "st_mode", "st_nlink", "st_size", "st_mtime_ns", "st_ctime_ns")),
                 "stable_full_output_hash")
            records[name] = dict(bytes=length, sha256=digest.hexdigest())
        self.save("MANIFEST.json", records)

    def report(self):
        return dict(registered_input_caps=CAPS, actual_input_work=self.work, limits=LIMITS,
            source_byte_io=self.boot_cost, raw_evidence_bytes=self.raw_bytes,
            output_bytes_written=self.output_bytes, output_write_calls=self.output_write_calls,
            output_fsync_calls=self.fsync_calls, output_hash_bytes_read=self.hash_output_bytes,
            elapsed_wall_ns=time.monotonic_ns() - self.started[0],
            process_cpu_ns=time.process_time_ns() - self.started[1],
            scope="This diagnostic process only; source/terminal-H work is reported separately where stated.")
