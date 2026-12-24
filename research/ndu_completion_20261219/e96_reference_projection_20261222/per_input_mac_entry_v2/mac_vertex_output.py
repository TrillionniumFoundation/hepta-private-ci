"""Explicit raw-stream cap for this saved-value output; original writer semantics retained."""
import gzip
import json
import time
from e96_arithmetic import need
from e96_io import Output, Sink, LINE_BYTES

RAW_STREAM_BYTES = 128 << 20


class VertexOutput(Output):
    def append(self, name, record):
        wall, cpu = time.perf_counter_ns(), time.process_time_ns()
        try:
            need(name.endswith(".jsonl.gz") and name not in self.closed, "open_trace_name")
            data = (json.dumps(record, sort_keys=True, separators=(",",":"), allow_nan=False)+"\n").encode()
            size = self.raw_sizes.get(name, 0)+len(data)
            need(len(data) <= LINE_BYTES and size <= RAW_STREAM_BYTES, "raw_vertex_stream_cap")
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
            self.records[name] = self.records.get(name, 0)+1
        except BaseException:
            self.latch()
            raise
        finally:
            self.wall_ns += time.perf_counter_ns()-wall
            self.cpu_ns += time.process_time_ns()-cpu

    def report(self):
        value = super().report()
        value["caps"]["stream_raw_bytes"] = RAW_STREAM_BYTES
        value["profile_delta"] = "Raw gzip stream limit 32MiB to 128MiB only; original 184MiB data total/64MiB file/16MiB line limits retained."
        return value
