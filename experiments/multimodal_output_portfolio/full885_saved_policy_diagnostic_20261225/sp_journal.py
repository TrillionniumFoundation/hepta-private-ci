"""Complete typed scalar returns, bounded sequential journal, and no refunds."""
import dataclasses
import hashlib
import json
import math
import os
from pathlib import Path
import struct
import time
from sp_contract import CHUNK_BYTES, FAILURE_RESERVE, MAX_EVENT_BYTES, RETURN_RESERVE
from sp_io import encode, sha, write

def typed(value, active=None):
    if active is None:
        active = set()
    if value is None or type(value) in (bool, int, str):
        return value
    if type(value) is float:
        return {"f64le": struct.pack("<d", value).hex(), "hex": value.hex()}
    if id(value) in active:
        raise ValueError("Scalar-result journal does not admit cycles")
    active.add(id(value))
    try:
        if type(value) is tuple:
            return {"tuple": [typed(x, active) for x in value]}
        if type(value) is list:
            return [typed(x, active) for x in value]
        if type(value) is dict and all(type(k) is str for k in value):
            return {k: typed(x, active) for k, x in value.items()}
        if dataclasses.is_dataclass(value) and type(value).__module__ == "weighted_bernoulli":
            return {"class": type(value).__name__,
                    "fields": {f.name: typed(getattr(value, f.name), active)
                               for f in dataclasses.fields(value)}}
        raise TypeError("Unsupported scalar return layout")
    finally:
        active.remove(id(value))

class Journal:
    def __init__(self, root, identity, max_bytes, deadline):
        self.root = Path(root)
        self.root.mkdir(parents=True, exist_ok=False)
        self.identity, self.max_bytes, self.deadline = identity, max_bytes, deadline
        self.bytes, self.sequence, self.previous = 0, 0, "0" * 64
        self.chunk_index, self.stream, self.chunk_size = -1, None, 0
        self.calls = {name: {"attempted": 0, "returned": 0, "retained": 0}
                      for name in ("coefficient_map", "implicit_bernoulli", "pure_callback")}
        self.operator_wall = self.operator_cpu = 0.0
        self.event("admitted", identity)

    def check(self, reserve=0):
        if time.monotonic() >= self.deadline:
            raise TimeoutError("Cooperative work deadline reached")
        if self.bytes + reserve + FAILURE_RESERVE > self.max_bytes:
            raise ValueError("Complete original journal capacity exhausted")

    def _append(self, tag, data, reserve_check=True, max_record=MAX_EVENT_BYTES):
        record = {"sequence": self.sequence + 1, "previous_sha256": self.previous,
                  "tag": tag, "data": typed(data)}
        raw = (json.dumps(record, sort_keys=True, separators=(",", ":"),
                          ensure_ascii=False, allow_nan=False) + "\n").encode()
        if len(raw) > max_record:
            raise ValueError("One complete journal record exceeds its fixed layout bound")
        if reserve_check and self.bytes + len(raw) + FAILURE_RESERVE > self.max_bytes:
            raise ValueError("Journal original byte cap reached")
        if self.stream is None or self.chunk_size + len(raw) > CHUNK_BYTES:
            if self.stream is not None:
                self.stream.close()
            self.chunk_index += 1
            self.stream = (self.root / f"events_{self.chunk_index:04d}.jsonl").open("xb", buffering=0)
            self.chunk_size = 0
        view = memoryview(raw)
        while view:
            count = self.stream.write(view)
            if not count:
                raise OSError("Non-progressing journal write")
            self.bytes += count
            self.chunk_size += count
            view = view[count:]
        os.fsync(self.stream.fileno())
        self.sequence += 1
        self.previous = sha(raw)
        return {"sequence": self.sequence, "sha256": self.previous, "bytes": len(raw)}

    def event(self, tag, data):
        return self._append(tag, data)

    def call(self, name, arguments, function):
        if name not in self.calls:
            raise ValueError("Unknown declared numerical operator")
        self.check(RETURN_RESERVE + (1 << 14))
        call_id = sum(x["attempted"] for x in self.calls.values())
        self._append("before_call", {"id": call_id, "name": name, "arguments": arguments}, max_record=1 << 14)
        self.calls[name]["attempted"] += 1
        returned = False
        started, cpu = time.monotonic(), time.process_time()
        try:
            result = function()
            returned = True
            self.calls[name]["returned"] += 1
            wall_used, cpu_used = time.monotonic() - started, time.process_time() - cpu
            self.operator_wall += wall_used
            self.operator_cpu += cpu_used
            # The complete original return precedes any scientific acceptance.
            self._append("returned_call", {"id": call_id, "name": name, "return": result,
                "arguments": arguments, "operator_wall_seconds": wall_used,
                "operator_cpu_seconds": cpu_used, "counts": self.calls}, max_record=RETURN_RESERVE)
            self.calls[name]["retained"] += 1
            return result
        except BaseException as error:
            try:
                self._append("call_failure", {"id": call_id, "name": name,
                    "computation_returned": returned, "error": repr(error), "counts": self.calls},
                    reserve_check=False)
            except BaseException as retention_error:
                try:
                    os.write(2, ("Failure-prefix write also failed: " + repr(retention_error) + "\n").encode())
                except BaseException:
                    pass
            raise

    def close(self, status):
        errors = []
        try:
            self._append("journal_close", {"status": status, "counts": self.calls},
                         reserve_check=False)
        except BaseException as error:
            errors.append(repr(error))
        if self.stream is not None:
            try:
                self.stream.close()
            except BaseException as error:
                errors.append(repr(error))
        summary = {"status": status, "errors": errors, "events": self.sequence,
            "last_sha256": self.previous, "journal_bytes": self.bytes,
            "calls": self.calls, "operator_wall_seconds": self.operator_wall,
            "operator_cpu_seconds": self.operator_cpu}
        try:
            write(self.root.parent / "JOURNAL_CLOSE.json", encode(summary))
        except BaseException as error:
            errors.append(repr(error))
        return errors

def read_journal(root):
    previous, sequence, records = "0" * 64, 0, []
    paths = sorted(Path(root).glob("events_*.jsonl"))
    if [p.name for p in paths] != [f"events_{i:04d}.jsonl" for i in range(len(paths))]:
        raise ValueError("Incomplete sequential journal prefix")
    for path in paths:
        with path.open("rb") as stream:
            while raw := stream.readline(MAX_EVENT_BYTES + 1):
                if len(raw) > MAX_EVENT_BYTES or not raw.endswith(b"\n"):
                    raise ValueError("Incomplete or oversized journal record")
                item = json.loads(raw)
                sequence += 1
                if item["sequence"] != sequence or item["previous_sha256"] != previous:
                    raise ValueError("Journal chain differs")
                previous = sha(raw)
                records.append(item)
    return records, previous
