"""SOURCE_ONLY evidence writer: actual-prefix accounting and reserved closeout.
No target import, file operation, injection test or trial occurs at import.
"""
from __future__ import annotations
import hashlib
import io
import json
import os
from pathlib import Path, PurePosixPath
import time

MAX_FILE, MAX_TOTAL, MAX_OBJECTS = 1_048_576, 3_145_728, 256
CLOSE_MAX, MANIFEST_MAX = 32_768, 131_072
TERMINAL_RESERVE = CLOSE_MAX + MANIFEST_MAX
RESERVED = {"EVENTS.jsonl", "CLOSE_STATUS.json", "MANIFEST.json"}

def encoding(obj):
    return (json.dumps(obj, sort_keys=True, ensure_ascii=False,
                       allow_nan=False, separators=(",", ":")) + "\n").encode()

def pin(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}

class Artifacts:
    def __init__(self, root, np):
        self.root, self.np = Path(root), np
        self.root.mkdir(mode=0o700, parents=False, exist_ok=False)
        self.records, self.actual_total = {}, 0
        self.closed, self.closing, self.poisoned = False, False, False
        self.errors, self.error_count = [], 0
        self.write_calls = self.write_returned_bytes = self.short_returns = 0
        self.journal = self._open("EVENTS.jsonl", internal=True)

    def _poison(self, where, error):
        self.poisoned = True
        self.error_count += 1
        if len(self.errors) < 16:
            self.errors.append({"where": str(where)[:200],
                                "type": type(error).__name__,
                                "message": str(error)[:400]})

    def _path(self, name):
        rel = PurePosixPath(name)
        if (not isinstance(name, str) or not rel.parts or rel.is_absolute()
                or ".." in rel.parts or "\\" in name or len(name) > 200):
            raise ValueError("unsafe evidence name")
        target = self.root.joinpath(*rel.parts)
        target.parent.mkdir(parents=True, exist_ok=True)
        return target

    def _open(self, name, internal=False):
        if self.closed or name in self.records:
            raise ValueError("evidence lifecycle or duplicate")
        if not internal and (self.poisoned or name in RESERVED
                             or len(self.records) >= MAX_OBJECTS - 2):
            raise ValueError("poisoned, reserved or object limit")
        if len(self.records) >= MAX_OBJECTS:
            raise ValueError("total object limit")
        target = self._path(name)
        stream = target.open("xb", buffering=0)
        self.records[name] = {"name": name, "bytes": 0, "status": "OPEN",
                              "readback_verified": False, "write_failed": False}
        return stream

    def _observe(self, name, stream=None):
        rec = self.records[name]
        size = (os.fstat(stream.fileno()).st_size if stream is not None
                else self.root.joinpath(*PurePosixPath(name).parts).stat().st_size)
        if size < rec["bytes"]:
            raise ValueError("evidence shrank")
        self.actual_total += size - rec["bytes"]
        rec["bytes"] = size
        if size > MAX_FILE or self.actual_total > MAX_TOTAL:
            raise ValueError("actual evidence bound exceeded")
        return size

    def _write_all(self, name, stream, raw, *, terminal=False, file_limit=MAX_FILE):
        rec = self.records[name]
        base = self._observe(name, stream)
        cap = MAX_TOTAL if terminal else MAX_TOTAL - TERMINAL_RESERVE
        if base + len(raw) > file_limit or self.actual_total + len(raw) > cap:
            raise ValueError("pre-write evidence bound")
        offset, view = 0, memoryview(raw)
        try:
            while offset < len(raw):
                remain = len(raw) - offset
                self.write_calls += 1
                count = stream.write(view[offset:])
                actual = self._observe(name, stream)
                if (type(count) is not int or count <= 0 or count > remain
                        or actual != base + offset + count):
                    raise ValueError("invalid/zero write or observable prefix mismatch")
                self.write_returned_bytes += count
                self.short_returns += int(count < remain)
                offset += count
        except BaseException as error:
            rec["write_failed"] = True
            try:
                self._observe(name, stream)
            except BaseException as observed:
                self._poison(name + ":observe", observed)
            self._poison(name + ":write", error)
            raise

    def _put(self, name, raw, *, internal=False, file_limit=MAX_FILE):
        if not isinstance(raw, bytes):
            raise TypeError("encoded bytes required")
        stream = None
        try:
            stream = self._open(name, internal=internal)
            self._write_all(name, stream, raw, terminal=internal, file_limit=file_limit)
            stream.flush()
            os.fsync(stream.fileno())
            stream.close()
            stream = None
            target = self.root.joinpath(*PurePosixPath(name).parts)
            self._observe(name)
            if target.read_bytes() != raw:
                raise ValueError("evidence whole-byte readback")
            self.records[name].update(pin(raw), status="COMPLETE", readback_verified=True)
            return target
        except BaseException as error:
            self._poison(name + ":put", error)
            if name in self.records:
                self.records[name]["write_failed"] = True
                try:
                    self._observe(name, stream)
                except BaseException as observed:
                    self._poison(name + ":final-observe", observed)
            raise
        finally:
            if stream is not None:
                try:
                    stream.close()
                except BaseException as error:
                    self._poison(name + ":close", error)

    def json(self, name, obj):
        try:
            raw = encoding(obj)
        except BaseException as error:
            self._poison(name + ":encode", error)
            raise
        return self._put(name, raw)

    def arrays(self, name, arrays):
        try:
            for value in arrays.values():
                if value.dtype.hasobject:
                    raise ValueError("object dtype forbidden")
            memory = io.BytesIO()
            self.np.savez_compressed(memory, **arrays)
            raw = memory.getvalue()
        except BaseException as error:
            self._poison(name + ":serialize", error)
            raise
        return self._put(name, raw)

    def layer_arrays(self, name, pairs):
        values = {}
        for index, pair in enumerate(pairs):
            values["W%d" % index], values["b%d" % index] = pair
        return self.arrays(name, values)

    def model(self, name, model, network):
        try:
            memory = io.BytesIO()
            network.to_npz(model, memory)
            target = self._put(name, memory.getvalue())
            restored = network.from_npz(target)
            before = json.dumps(model["pre"], sort_keys=True, allow_nan=False,
                                separators=(",", ":"), ensure_ascii=False, default=float)
            after = json.dumps(restored["pre"], sort_keys=True, allow_nan=False,
                               separators=(",", ":"), ensure_ascii=False, default=float)
            if before != after:
                raise ValueError("stored pre mismatch")
            left_layers, right_layers = network.layers(model), network.layers(restored)
            if len(left_layers) != len(right_layers):
                raise ValueError("stored layer count")
            for pa, pb in zip(left_layers, right_layers):
                for left, right in zip(pa, pb):
                    if left.shape != right.shape or left.dtype != right.dtype:
                        raise ValueError("stored array metadata")
                    if left.tobytes(order="C") != right.tobytes(order="C"):
                        raise ValueError("stored array words")
            return restored
        except BaseException as error:
            self._poison(name + ":model", error)
            raise

    def event(self, event, **fields):
        if self.closed or self.poisoned:
            raise ValueError("closed or poisoned journal")
        try:
            raw = encoding({"event": event, "process_cpu_ns": time.process_time_ns(),
                            "monotonic_ns": time.monotonic_ns(), **fields})
            self._write_all("EVENTS.jsonl", self.journal, raw)
        except BaseException as error:
            self._poison("EVENTS.jsonl:event", error)
            raise

    def _capture_incomplete_prefixes(self):
        for name, rec in list(self.records.items()):
            if rec["status"] == "COMPLETE":
                continue
            try:
                self._observe(name)
                raw = self.root.joinpath(*PurePosixPath(name).parts).read_bytes()
                if len(raw) != rec["bytes"]:
                    raise ValueError("incomplete prefix length")
                rec.update(pin(raw), status="PREFIX_ONLY", readback_verified=True)
            except BaseException as error:
                self._poison(name + ":prefix-readback", error)

    def close(self, terminal_status=None):
        if self.closed or self.closing:
            raise ValueError("duplicate close")
        self.closing = True
        manifest_path = close_path = None
        try:
            try:
                self.journal.flush()
                os.fsync(self.journal.fileno())
                self._observe("EVENTS.jsonl", self.journal)
            except BaseException as error:
                self._poison("EVENTS.jsonl:flush", error)
            finally:
                try:
                    self.journal.close()
                except BaseException as error:
                    self._poison("EVENTS.jsonl:close", error)
            try:
                self._observe("EVENTS.jsonl")
                raw = (self.root / "EVENTS.jsonl").read_bytes()
                rec = self.records["EVENTS.jsonl"]
                if len(raw) != rec["bytes"]:
                    raise ValueError("journal prefix readback length")
                rec.update(pin(raw), readback_verified=True,
                           status="PREFIX_ONLY" if rec["write_failed"] else "COMPLETE")
            except BaseException as error:
                self._poison("EVENTS.jsonl:readback", error)
            self._capture_incomplete_prefixes()
            terminal = {"schema": "corewsp-control-close-v2",
                        "terminal_status": None if terminal_status is None else str(terminal_status)[:256],
                        "poisoned_before_close_record": self.poisoned,
                        "error_count": self.error_count, "bounded_errors": list(self.errors),
                        "actual_payload_prefix_bytes_before_close": self.actual_total,
                        "write_calls": self.write_calls,
                        "positive_write_return_bytes": self.write_returned_bytes,
                        "short_positive_write_returns": self.short_returns,
                        "payload_record_count": len(self.records),
                        "physical_space_failure_is_not_repaired": True}
            try:
                close_path = self._put("CLOSE_STATUS.json", encoding(terminal),
                                       internal=True, file_limit=CLOSE_MAX)
            except BaseException:
                pass
            self._capture_incomplete_prefixes()
            manifest = {"schema": "corewsp-control-evidence-v2",
                        "files": [dict(self.records[k]) for k in sorted(self.records)],
                        "actual_payload_prefix_bytes": self.actual_total,
                        "manifest_excludes_itself": True,
                        "poisoned_before_manifest": self.poisoned,
                        "error_count": self.error_count,
                        "bounded_errors": list(self.errors),
                        "maximum_actual_total_bytes_including_manifest": MAX_TOTAL,
                        "reserved_terminal_bytes": TERMINAL_RESERVE}
            try:
                manifest_path = self._put("MANIFEST.json", encoding(manifest),
                                          internal=True, file_limit=MANIFEST_MAX)
            except BaseException:
                pass
        finally:
            self._capture_incomplete_prefixes()
            self.closed, self.closing = True, False
        passed = (not self.poisoned and manifest_path is not None and close_path is not None
                  and self.journal.closed
                  and all(r["status"] == "COMPLETE" and r["readback_verified"]
                          for r in self.records.values()))
        return {"manifest": None if manifest_path is None else str(manifest_path),
                "manifest_pin": None if manifest_path is None else
                    {k: self.records["MANIFEST.json"][k] for k in ("bytes", "sha256")},
                "all_evidence_closed_and_readback": passed,
                "poisoned": self.poisoned, "error_count": self.error_count,
                "bounded_errors": list(self.errors),
                "actual_observed_total_bytes": self.actual_total,
                "files_opened_including_incomplete": len(self.records),
                "records": [dict(self.records[k]) for k in sorted(self.records)],
                "closeout_is_not_independent_process_termination_evidence": True}
