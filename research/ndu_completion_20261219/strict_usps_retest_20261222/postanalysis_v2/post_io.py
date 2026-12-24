"""Bounded saved-evidence IO for one postanalysis; no subprocess or model owner."""
import gzip
import hashlib
import json
import os
from pathlib import Path
import stat
import time
import zlib

LIMIT_READ, LIMIT_WRITE = 512 << 20, 32 << 20


def need(ok, name):
    if not ok:
        raise ValueError(name)


def signature(st):
    return tuple(getattr(st, k) for k in
                 ("st_dev", "st_ino", "st_mode", "st_nlink", "st_size", "st_mtime_ns", "st_ctime_ns"))


def canonical(path, runtime=False):
    p = Path(path)
    need(p.is_absolute() and p.resolve(strict=True) == p, "canonical_read")
    st = p.lstat()
    need(stat.S_ISREG(st.st_mode) and (runtime or st.st_nlink == 1), "ordinary_read_identity")
    return p, st


class PrimitiveBudget(dict):
    def __init__(self, checkpoint):
        super().__init__()
        self.total, self.denied, self.checkpoint = 0, None, checkpoint

    def __setitem__(self, key, value):
        old = self.get(key, 0)
        need(type(value) is int and value > old, "positive_original_counter_increment")
        proposed = self.total - old + value
        if proposed > 3000000:
            self.denied = dict(key=key, amount=value - old, proposed_total=proposed)
            raise ValueError("root_primitive_reservation_cap")
        if self.total // 4096 != proposed // 4096:
            self.checkpoint()
        super().__setitem__(key, value)
        self.total = proposed


class Writer:
    def __init__(self, io, name):
        io.check()
        p = io.output / name
        need(name not in io.outputs and not Path(name).is_absolute() and ".." not in Path(name).parts
             and len(io.outputs) < 16, "new_owned_output")
        p.parent.mkdir(parents=True, exist_ok=True)
        need(p.parent.resolve(strict=True) == p.parent, "owned_output_parent")
        self.io, self.name, self.path, self.size, self.digest = io, name, p, 0, hashlib.sha256()
        self.stream = p.open("xb")
        io.outputs[name] = self

    def write(self, data):
        self.io.check()
        need(self.io.write_reserved + len(data) <= LIMIT_WRITE, "write_reservation")
        self.io.write_reserved += len(data)
        n = self.stream.write(data)
        self.io.written += n
        self.size += n
        self.digest.update(data[:n])
        need(n == len(data), "complete_output_write")
        return n

    def flush(self):
        self.stream.flush()

    def close(self):
        if not self.stream.closed:
            self.stream.flush()
            os.fsync(self.stream.fileno())
            self.stream.close()

    def pin(self):
        return dict(bytes=self.size, sha256=self.digest.hexdigest())


class IO:
    def __init__(self, output, began, bootstrap):
        self.output, self.began, self.closing = output, began, False
        self.reads = dict(bootstrap)
        self.inputs, self.outputs, self.gzip, self.rows, self.raw_bytes = {}, {}, {}, {}, {}
        self.rechecked_inputs = 0
        self.errors, self.write_reserved, self.written = [], 0, 0
        need(output.is_absolute() and output.parent.resolve(strict=True) == output.parent
             and not output.exists() and not output.is_symlink(), "fresh_postanalysis_output")
        st = os.statvfs(output.parent)
        need(st.f_bavail * st.f_frsize >= 512 << 20, "initial_postanalysis_reserve")
        output.mkdir()
        self.check()

    def check(self):
        need(time.monotonic() - self.began < (280 if self.closing else 240), "postanalysis_deadline")
        st = os.statvfs(self.output)
        need(st.f_bavail * st.f_frsize >= 256 << 20, "postanalysis_free_space")

    def read(self, pin, cap=16 << 20, runtime=False, track=True):
        self.check()
        p, before = canonical(pin["path"], runtime)
        size = pin["bytes"]
        need(type(size) is int and 0 <= size <= cap and before.st_size == size, "bounded_saved_input")
        need(self.reads["attempts"] < 4096 and self.reads["reserved_bytes"] + size + 1 <= LIMIT_READ, "saved_read_reservation")
        self.reads["attempts"] += 1
        self.reads["reserved_bytes"] += size + 1
        pieces, seen = [], 0
        with p.open("rb") as stream:
            need(signature(os.fstat(stream.fileno())) == signature(before), "opened_input_identity")
            while block := stream.read(min(65536, size - seen + 1)):
                seen += len(block)
                self.reads["seen_bytes"] += len(block)
                need(seen <= size and self.reads["seen_bytes"] <= LIMIT_READ, "actual_input_read_cap")
                pieces.append(block)
                self.check()
            need(signature(os.fstat(stream.fileno())) == signature(before), "opened_input_stable")
        raw = b"".join(pieces)
        need(signature(canonical(p, runtime)[1]) == signature(before) and len(raw) == size
             and hashlib.sha256(raw).hexdigest() == pin["sha256"], "whole_saved_input_identity")
        self.reads["complete"] += 1
        self.reads["complete_bytes"] += size
        if track:
            need(str(p) not in self.inputs or self.inputs[str(p)] == pin, "single_input_version")
            self.inputs[str(p)] = dict(pin)
        return raw

    def json(self, pin):
        def nonfinite(value):
            raise ValueError("nonfinite_json:" + value)
        return json.loads(self.read(pin), parse_constant=nonfinite)

    def tree(self, root, expected):
        found = set()
        for p in sorted(root.rglob("*")):
            need(not p.is_symlink() and (p.is_file() or p.is_dir()), "ordinary_source_tree")
            if p.is_file():
                rel = str(p.relative_to(root))
                need(rel in expected and len(found) < 128, "exact_source_member")
                self.read(dict(path=str(p), **expected[rel]))
                found.add(rel)
        need(found == set(expected), "complete_source_tree")

    def rows_from(self, pin):
        raw = self.read(pin, 8 << 20)
        d = zlib.decompressobj(31)
        decoded = d.decompress(raw, (16 << 20) + 1)
        need(len(decoded) <= 16 << 20 and d.eof and not d.unused_data and not d.unconsumed_tail,
             "single_complete_bounded_gzip")
        need(decoded.endswith(b"\n"), "complete_jsonl_final_newline")
        lines = decoded.splitlines()
        need(len(lines) == 2007 and all(0 < len(line) <= 16384 for line in lines), "2007_bounded_CE_lines")
        for line in lines:
            self.check()
            def nonfinite(value):
                raise ValueError("nonfinite_CE_json:" + value)
            row = json.loads(line, parse_constant=nonfinite)
            need(row["scope"] == "Actual conditional endpoint intervals; retained for a separate uniform-root aggregation.",
                 "original_conditional_CE_scope")
            yield row

    def append(self, name, row):
        self.check()
        if name not in self.gzip:
            need(name in {str(s) + "/ROOT_MOMENTS.jsonl.gz" for s in (7103, 8207, 9301)}, "root_stream_name")
            writer = Writer(self, name)
            self.gzip[name] = gzip.GzipFile(filename="", mode="wb", fileobj=writer, mtime=0)
            self.rows[name], self.raw_bytes[name] = 0, 0
        raw = (json.dumps(row, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n").encode()
        need(len(raw) <= 16384 and self.rows[name] < 2007
             and self.raw_bytes[name] + len(raw) <= 16 << 20, "bounded_root_trace")
        need(self.gzip[name].write(raw) == len(raw), "complete_root_record")
        self.rows[name] += 1
        self.raw_bytes[name] += len(raw)

    def save(self, name, value):
        writer = Writer(self, name)
        try:
            writer.write((json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n").encode())
        finally:
            writer.close()

    def close(self):
        for name, stream in self.gzip.items():
            if not stream.closed:
                try:
                    stream.close()
                except BaseException as error:
                    self.errors.append(dict(name=name, error=repr(error)))
        for name, writer in self.outputs.items():
            try:
                writer.close()
            except BaseException as error:
                self.errors.append(dict(name=name, error=repr(error)))
        need(not self.errors, "persistent_output_close_error")

    def inventory(self):
        need(all(w.stream.closed for w in self.outputs.values()), "closed_postanalysis_streams")
        expected = {name: writer.pin() for name, writer in self.outputs.items()}
        found = set()
        for p in sorted(self.output.rglob("*")):
            need(not p.is_symlink() and (p.is_file() or p.is_dir()), "ordinary_output_tree")
            if p.is_file():
                n = str(p.relative_to(self.output))
                need(n in expected, "exact_postanalysis_output_name")
                self.read(dict(path=str(p), **expected[n]), track=False)
                found.add(n)
        need(found == set(expected), "complete_postanalysis_inventory")
        return expected

    def recheck_inputs(self):
        for pin in list(self.inputs.values()):
            self.read(pin)
            self.rechecked_inputs += 1

    def report(self):
        return dict(reads=dict(self.reads), writes_reserved_bytes=self.write_reserved,
                    actual_written_bytes=self.written, files=len(self.outputs), trace_rows=dict(self.rows),
                    trace_raw_bytes=dict(self.raw_bytes), rechecked_inputs=self.rechecked_inputs, errors=list(self.errors))
