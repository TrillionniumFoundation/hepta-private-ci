"""Bounded direct gzip/ZIP evidence; no uncompressed spool and no failed-write retry."""
import gzip
import io
import json
import os
from pathlib import Path, PurePosixPath
import time
import traceback
import numpy as np
from forward_ledger import need

MAX_TOTAL_BYTES = 1 << 32
FILE_BYTES = 1 << 27
LINE_BYTES = 1 << 24
STREAM_RAW_BYTES = 1 << 27
ARRAY_BYTES = 1 << 26


class Sink:
    def __init__(self, owner, path):
        self.owner, self.position = owner, 0
        self.file = path.open("xb")

    def write(self, data):
        try:
            need(self.position + len(data) <= FILE_BYTES
                 and self.owner.written + len(data) <= self.owner.total_bytes, "compressed_output_cap")
            count = self.file.write(data)
            self.position += count
            self.owner.written += count
            need(count == len(data), "complete_output_write")
            return count
        except BaseException:
            self.owner.latch()
            raise

    def read(self, size=-1):
        raise io.UnsupportedOperation("write-only evidence sink")

    def tell(self):
        return self.position

    def flush(self):
        self.file.flush()

    def close(self):
        for action in (self.file.flush, lambda: os.fsync(self.file.fileno()), self.file.close):
            try:
                action()
            except BaseException:
                self.owner.latch()


class Output:
    def __init__(self, root, total_bytes):
        need(type(total_bytes) is int and (1 << 26) <= total_bytes <= MAX_TOTAL_BYTES, "fixed_usps_total_quota")
        self.total_bytes = total_bytes - (8 << 20)
        self.root, self.errors, self.streams = Path(root), [], {}
        self.written, self.wall_ns, self.cpu_ns = 0, 0, 0
        self.raw_sizes, self.records, self.closed = {}, {}, set()
        need(self.root.is_absolute() and self.root.resolve(strict=True) == self.root, "ordinary_output_root")

    def latch(self):
        self.errors.append(traceback.format_exc())

    def path(self, name):
        relative = PurePosixPath(name)
        need(not relative.is_absolute() and ".." not in relative.parts and 1 <= len(relative.parts) <= 3,
             "fixed_relative_output")
        path = self.root / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        need(path.parent.resolve(strict=True) == path.parent and not path.is_symlink(), "ordinary_output_parent")
        return path

    def append(self, name, record):
        wall, cpu = time.perf_counter_ns(), time.process_time_ns()
        try:
            need(name.endswith(".jsonl.gz") and name not in self.closed, "open_trace_name")
            data = (json.dumps(record, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n").encode()
            size = self.raw_sizes.get(name, 0) + len(data)
            need(len(data) <= LINE_BYTES and size <= STREAM_RAW_BYTES, "raw_trace_cap")
            self.raw_sizes[name] = size
            if name not in self.streams:
                sink = Sink(self, self.path(name))
                self.streams[name] = (sink, None)
                self.streams[name] = (sink, gzip.GzipFile(filename="", mode="wb", fileobj=sink,
                                                       compresslevel=6, mtime=0))
            sink, stream = self.streams[name]
            stream.write(data)
            stream.flush()
            sink.flush()
            self.records[name] = self.records.get(name, 0) + 1
        except BaseException:
            self.latch()
            raise
        finally:
            self.wall_ns += time.perf_counter_ns() - wall
            self.cpu_ns += time.process_time_ns() - cpu

    def one(self, name, writer):
        wall, cpu, sink, errors = time.perf_counter_ns(), time.process_time_ns(), None, len(self.errors)
        try:
            sink = Sink(self, self.path(name))
            writer(sink)
        except BaseException:
            self.latch()
            raise
        finally:
            if sink is not None:
                sink.close()
            self.wall_ns += time.perf_counter_ns() - wall
            self.cpu_ns += time.process_time_ns() - cpu
        need(len(self.errors) == errors, "output_close_failure")

    def json(self, name, value):
        try:
            data = (json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n").encode()
            need(len(data) <= LINE_BYTES, "single_json_cap")
            self.one(name, lambda sink: sink.write(data))
        except BaseException:
            self.latch()
            raise

    def arrays(self, name, values):
        try:
            need(name.endswith(".npz") and values and all(k.isidentifier() and k != "file" for k in values), "array_names")
            need(all(isinstance(v, np.ndarray) and not v.dtype.hasobject for v in values.values())
                 and sum(v.nbytes for v in values.values()) <= ARRAY_BYTES, "array_payload_cap")
            self.one(name, lambda sink: np.savez_compressed(sink, **values))
        except BaseException:
            self.latch()
            raise

    def close_stream(self, name):
        if name in self.closed or name not in self.streams:
            return
        wall, cpu = time.perf_counter_ns(), time.process_time_ns()
        sink, stream = self.streams[name]
        if stream is not None:
            try:
                stream.close()
            except BaseException:
                self.latch()
        sink.close()
        self.closed.add(name)
        self.wall_ns += time.perf_counter_ns() - wall
        self.cpu_ns += time.process_time_ns() - cpu

    def close(self):
        for name in self.streams:
            self.close_stream(name)

    def report(self):
        return dict(errors=list(self.errors), compressed_written_bytes=self.written,
                    raw_reserved_bytes=dict(self.raw_sizes), records_written=dict(self.records),
                    streams_closed=sorted(self.closed), write_wall_ns=self.wall_ns, write_cpu_ns=self.cpu_ns,
                    caps=dict(total_bytes=self.total_bytes, file_bytes=FILE_BYTES, line_bytes=LINE_BYTES,
                              stream_raw_bytes=STREAM_RAW_BYTES, array_payload_bytes=ARRAY_BYTES))
