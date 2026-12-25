"""One additional bounded proof-products stream; original final/compressed byte limits retained."""
import gzip
import json
import time
from e96_arithmetic import need
from e96_io import Output, Sink, LINE_BYTES, STREAM_RAW_BYTES

PRODUCTS = "CHECK_PRODUCTS.jsonl.gz"
PRODUCT_RAW_CAP = 256 << 20


class LPOutput(Output):
    def append(self, name, record):
        if name != PRODUCTS:
            return super().append(name,record)
        wall, cpu = time.perf_counter_ns(), time.process_time_ns()
        try:
            need(name not in self.closed, "open_products_stream")
            raw = (json.dumps(record,sort_keys=True,separators=(",",":"),allow_nan=False)+"\n").encode()
            size = self.raw_sizes.get(name,0)+len(raw)
            need(len(raw)<=LINE_BYTES and size<=PRODUCT_RAW_CAP,"complete_products_raw_cap")
            self.raw_sizes[name] = size
            if name not in self.streams:
                sink = Sink(self,self.path(name))
                self.streams[name] = (sink,None)
                self.streams[name] = (sink,gzip.GzipFile(filename="",mode="wb",fileobj=sink,
                                                        compresslevel=6,mtime=0))
            sink, stream = self.streams[name]
            stream.write(raw)
            stream.flush()
            sink.flush()
            self.records[name] = self.records.get(name,0)+1
        except BaseException:
            self.latch()
            raise
        finally:
            self.wall_ns += time.perf_counter_ns()-wall
            self.cpu_ns += time.process_time_ns()-cpu

    def report(self):
        value = super().report()
        value["caps"]["proof_product_raw_bytes"] = PRODUCT_RAW_CAP
        value["caps"]["ordinary_event_stream_raw_bytes"] = STREAM_RAW_BYTES
        return value
