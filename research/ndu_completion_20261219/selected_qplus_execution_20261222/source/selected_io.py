"""Create-only bounded output; any I/O failure remains a failure."""
import gzip
import json
import os


def encoded(value):
    return (json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n").encode()


class Output:
    def __init__(self, root):
        self.root, self.errors, self.streams, self.raw_sizes = root, [], {}, {}

    def failed(self, name, error):
        self.errors.append(dict(file=name, type=type(error).__name__, message=str(error)))

    def append(self, name, value):
        try:
            data = encoded(value)
            if len(data) > 1048576 or self.raw_sizes.get(name, 0) + len(data) > 33554432:
                raise ValueError("bounded_trace_output")
            if name not in self.streams:
                raw = (self.root / name).open("xb")
                self.streams[name] = (raw, None)
                self.streams[name] = (raw, gzip.GzipFile(filename="", mode="wb", fileobj=raw, mtime=0))
            raw, compressed = self.streams[name]
            self.raw_sizes[name] = self.raw_sizes.get(name, 0) + len(data)
            compressed.write(data)
            compressed.flush()
            raw.flush()
            os.fsync(raw.fileno())
        except BaseException as error:
            self.failed(name, error)
            raise

    def json(self, name, value):
        try:
            data = encoded(value)
            if len(data) > 2097152:
                raise ValueError("bounded_json_output")
            with (self.root / name).open("xb") as stream:
                stream.write(data)
                stream.flush()
                os.fsync(stream.fileno())
        except BaseException as error:
            self.failed(name, error)
            raise

    def arrays(self, name, values):
        import numpy as np
        try:
            if any(v.dtype.hasobject for v in values.values()) or sum(v.nbytes for v in values.values()) > 1048576:
                raise ValueError("bounded_delivered_arrays")
            with (self.root / name).open("xb") as stream:
                np.savez_compressed(stream, **values)
                stream.flush()
                os.fsync(stream.fileno())
        except BaseException as error:
            self.failed(name, error)
            raise

    def close(self):
        for name, (raw, compressed) in self.streams.items():
            actions = ([] if compressed is None else [compressed.close]) + [raw.flush, lambda r=raw: os.fsync(r.fileno()), raw.close]
            for action in actions:
                try:
                    action()
                except BaseException as error:
                    self.failed(name, error)
