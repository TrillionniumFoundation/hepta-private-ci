"""Fixed original matrices plus completed T files: explicit 36-input read profile."""
import gzip
import hashlib
import io
import json
import os
from pathlib import Path
import stat
import time
from vertex_lp_work import need

READ_BYTES, READ_CALLS, FILE_BYTES = 192 << 20, 72, 32 << 20
LINE_BYTES, STREAM_BYTES, STREAM_COUNT = 1 << 20, 128 << 20, 16


def strict_json(raw):
    def pairs(items):
        result = {}
        for key, value in items:
            need(key not in result, "duplicate_JSON_key")
            result[key] = value
        return result
    def reject(value):
        raise ValueError("nonfinite_JSON_constant:" + value)
    return json.loads(raw, object_pairs_hook=pairs, parse_constant=reject)



class ReadSet:
    def __init__(self, pins, checkpoint):
        self.pins, self.checkpoint = pins, checkpoint
        self.events, self.before, self.after, self.streams = [], {}, {}, []
        self.started, self.npz_events, self.npz_declared_bytes = set(), [], 0
        self.bytes, self.calls = 0, 0

    def read(self, role, final=False, checkpoint=None):
        check = checkpoint or self.checkpoint
        need(role in self.pins and (role, final) not in self.started,
             "each_declared_input_once_per_phase")
        pin = self.pins[role]
        need(type(pin["bytes"]) is int and 0 < pin["bytes"] <= FILE_BYTES,
             "bounded_fixed_input_bytes")
        need(self.calls < READ_CALLS, "input_read_call_cap")
        self.calls += 1
        self.started.add((role, final))
        event = dict(role=role, final=final, bytes=0, complete=False,
                     close_attempted=False, close_returned=False, close_failure=None)
        self.events.append(event)
        wall, cpu, fd = time.perf_counter_ns(), time.process_time_ns(), None
        primary = None
        def close_once():
            nonlocal fd
            closing, fd = fd, None
            event["close_attempted"] = True
            try:
                os.close(closing)
                event["close_returned"] = True
            except BaseException as error:
                event["close_failure"] = dict(type=type(error).__name__, message=str(error))
                raise
        try:
            check()
            path = Path(pin["path"])
            need(path.is_absolute() and path.resolve(strict=True) == path, "canonical_fixed_input")
            fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC)
            before = os.fstat(fd)
            need(stat.S_ISREG(before.st_mode) and before.st_size == pin["bytes"], "fixed_regular_size")
            chunks, digest = [], hashlib.sha256()
            while True:
                check()
                remaining = min(READ_BYTES-self.bytes, pin["bytes"]+1-event["bytes"])
                need(remaining > 0, "input_budget_before_read")
                block = os.read(fd, min(1 << 20, remaining))
                self.bytes += len(block)
                event["bytes"] += len(block)
                need(self.bytes <= READ_BYTES and event["bytes"] <= pin["bytes"], "input_byte_cap")
                if not block:
                    break
                chunks.append(block)
                digest.update(block)
            after = os.fstat(fd)
            fields = ("st_dev", "st_ino", "st_size", "st_mtime_ns", "st_ctime_ns")
            need(all(getattr(before, k) == getattr(after, k) for k in fields), "stable_open_input")
            observed = dict(bytes=event["bytes"], sha256=digest.hexdigest())
            need(observed == {k: pin[k] for k in ("bytes", "sha256")}, "complete_input_pin")
            result = b"".join(chunks)
            close_once()
            check()
            (self.after if final else self.before)[role] = observed
            event.update(complete=True, **observed)
            return result
        except BaseException as error:
            primary = error
            event.update(error_type=type(error).__name__, error=str(error))
            raise
        finally:
            try:
                if fd is not None:
                    try:
                        close_once()
                    except BaseException:
                        if primary is None:
                            raise
            finally:
                event.update(wall_ns=time.perf_counter_ns()-wall, cpu_ns=time.process_time_ns()-cpu)

    def json(self, role):
        need(self.pins[role]["bytes"] <= 1 << 20, "saved_JSON_cap")
        return strict_json(self.read(role))

    def lines_from_bytes(self, raw, role):
        need(type(raw) is bytes and 0 < len(raw) <= FILE_BYTES
             and len(self.streams) < STREAM_COUNT, "fixed_replay_stream_cap")
        item = Lines(raw, role, 2049, STREAM_BYTES, self.checkpoint)
        self.streams.append(item)
        return item

    def T_lines_from_bytes(self, raw, role):
        need(type(raw) is bytes and 0 < len(raw) <= FILE_BYTES
             and len(self.streams) < STREAM_COUNT, "fixed_T_replay_stream_cap")
        item = Lines(raw, role, 512, 32 << 20, self.checkpoint, line_cap=65536)
        self.streams.append(item)
        return item

    def recheck(self, checkpoint):
        for role in sorted(self.before):
            self.read(role, final=True, checkpoint=checkpoint)
        need(self.before == self.after, "all_read_inputs_same_final_bytes")

    def report(self):
        return dict(calls=self.calls, bytes=self.bytes, caps=dict(calls=READ_CALLS, bytes=READ_BYTES),
            before=dict(self.before), after=dict(self.after), events=self.events,
            saved_streams=[s.report() for s in self.streams],
            saved_stream_totals=dict(streams=len(self.streams),
                data_returned_decompressed_bytes=sum(s.bytes for s in self.streams),
                eof_probe_returned_bytes=sum(s.eof_probe_bytes for s in self.streams),
                returned_decompressed_bytes=sum(s.bytes+s.eof_probe_bytes for s in self.streams)),
            NPZ_reads=0, stream_count_cap=STREAM_COUNT,
            all_streams_returned_decompressed_upper=STREAM_COUNT*(STREAM_BYTES+1),
            normal_profile_returned_upper=10*STREAM_BYTES+6*(32 << 20)+16,
            scope="Actual bytes returned by os.read; JSON/ZIP/gzip internal work is separate.")


class Lines:
    def __init__(self, raw, role, expected, cap, checkpoint, line_cap=LINE_BYTES):
        need(type(line_cap) is int and 0 < line_cap <= LINE_BYTES, "bounded_stream_line_profile")
        self.line_cap = line_cap
        self.role, self.expected, self.cap, self.checkpoint = role, expected, cap, checkpoint
        self.stream = gzip.GzipFile(fileobj=io.BytesIO(raw), mode="rb")
        self.rows, self.bytes, self.eof, self.closed = 0, 0, False, False
        self.eof_probe_attempted, self.eof_probe_bytes, self.failure = False, 0, None

    def next(self):
        need(self.failure is None, "saved_stream_failed_no_retry")
        try:
            self.checkpoint()
            need(not self.eof and not self.closed and self.rows < self.expected, "saved_stream_row_cap")
            remaining = self.cap - self.bytes
            need(remaining > 0, "complete_bounded_saved_JSON_line")
            raw = self.stream.readline(min(self.line_cap+1, remaining))
            self.bytes += len(raw)
            need(0 < len(raw) <= self.line_cap and raw.endswith(b"\n") and self.bytes <= self.cap,
                 "complete_bounded_saved_JSON_line")
            result = strict_json(raw)
            self.rows += 1
            return result
        except BaseException as error:
            self.failure = dict(type=type(error).__name__, message=str(error))
            raise

    def finish(self):
        need(self.failure is None, "saved_stream_failed_no_retry")
        try:
            self.checkpoint()
            need(self.rows == self.expected and not self.eof and not self.closed
                 and not self.eof_probe_attempted, "all_saved_stream_rows")
            self.eof_probe_attempted = True
            extra = self.stream.read(1)
            self.eof_probe_bytes = len(extra)
            need(not extra and self.bytes <= self.cap, "saved_stream_exact_EOF")
            self.eof = True
            self.close()
        except BaseException as error:
            self.failure = dict(type=type(error).__name__, message=str(error))
            raise

    def close(self):
        if not self.closed:
            self.stream.close()
            self.closed = True

    def report(self):
        return dict(role=self.role, rows=self.rows, expected=self.expected,
            data_returned_decompressed_bytes=self.bytes, raw_cap=self.cap, line_cap=self.line_cap,
            eof_probe_attempted=self.eof_probe_attempted, eof_probe_returned_bytes=self.eof_probe_bytes,
            eof_probe_cap=1, returned_decompressed_bytes=self.bytes+self.eof_probe_bytes,
            eof_verified=self.eof, closed=self.closed, failure=self.failure,
            scope="API-returned data bytes and one separate EOF probe; zlib internal work is not counted.")
