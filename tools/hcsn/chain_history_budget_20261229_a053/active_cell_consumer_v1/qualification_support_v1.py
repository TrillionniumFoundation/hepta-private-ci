"""Evidence I/O for the bounded active-Cell software qualification only."""
from pathlib import Path
import hashlib
import json
import os
import sys

ROOT = Path(__file__).resolve().parent
RETAINED = ROOT / "retained-inputs/native-event-v1"
FIXTURE = RETAINED / "actual/fixture"
CURRENT_PIN = (156744, "04574b932add5c475461c54cb873df410a9cf73c3c6962adcb1e61ad13601d05")
BASE_PIN = (200704, "d1ca15ad6ef064d417f559e7e95805b53656f27be613389d0cd7c6c8aa638f37")
ORIGINAL_PIN = (156746, "a6033e935f82dbb06b7c54c66f9ec9e7103404314e0f5670a09ebcc216f5614e")


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def pin(raw):
    return dict(bytes=len(raw), sha256=digest(raw))


def pinned(path, expected):
    raw = Path(path).read_bytes()
    if (len(raw), digest(raw)) != expected:
        raise ValueError("retained input identity mismatch: " + str(path))
    return raw


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"),
                      allow_nan=False).encode()


def write(path, raw):
    with Path(path).open("xb") as handle:
        handle.write(raw)
        handle.flush()
        os.fsync(handle.fileno())


def save(path, value):
    write(path, (json.dumps(value, indent=2, allow_nan=False) + "\n").encode())


def libraries():
    sys.path.insert(0, str(ROOT / "runtime-source"))
    import numpy as np
    from tools.hcsn.leased_stem_20261230 import model, owner
    from tools.hcsn.theta_memory_20261229 import memory
    from tools.hcsn.chain_history_budget_20261229_a053.native_owner_event_v1 import native_event
    from tools.hcsn.chain_history_budget_20261229_a053.active_cell_consumer_v1 import active_cell
    return np, model, owner, memory, native_event, active_cell


def normalized(value):
    return dict(blob=pin(value)) if isinstance(value, bytes) else value


def snapshot(owner):
    if owner.db.in_transaction:
        raise ValueError("snapshot requires no active transaction")
    tables = ("models", "cells", "lineage", "sessions", "events",
              "native_events_v1", "active_cell_leases_v1")
    with owner.transaction():
        schemas = owner.db.execute(
            "SELECT type,name,tbl_name,sql FROM sqlite_master ORDER BY type,name").fetchall()
        rows = {}
        for name in tables:
            data = owner.db.execute("SELECT * FROM " + name).fetchall()
            converted = [[normalized(value) for value in row] for row in data]
            rows[name] = sorted(converted, key=canonical)
    return dict(schemas=schemas, tables=rows)


def array_record(value):
    raw = value.tobytes(order="C")
    return dict(dtype=value.dtype.str, shape=list(value.shape),
                raw_hex=raw.hex(), **pin(raw))


def state_record(state, owner_module):
    raw = owner_module.encode_state(state)
    return dict(state_npz_hex=raw.hex(), **pin(raw))


class Evidence:
    def __init__(self, out):
        self.out = out
        self.cases = []
        self.checks = []

    def need(self, name, condition):
        self.checks.append(dict(name=name, passed=bool(condition)))
        if not condition:
            raise AssertionError(name)

    def case(self, name, value):
        if name in self.cases:
            raise ValueError("duplicate software case")
        self.cases.append(name)
        save(self.out / ("CASE_" + name + ".json"), value)

    def reject(self, name, owner, function, exception, message, trace):
        before, counts = snapshot(owner), trace.counts()
        try:
            function()
        except exception as error:
            self.need(name + ":exact-message", str(error) == message)
            actual = dict(type=type(error).__name__, message=str(error))
        else:
            raise AssertionError("expected refusal: " + name)
        after = snapshot(owner)
        self.need(name + ":unchanged-database", after == before)
        self.need(name + ":no-Stem-or-solver", trace.counts() == counts)
        self.case(name, dict(before=before, after=after, error=actual,
                             trace_before=counts, trace_after=trace.counts()))


class Trace:
    def __init__(self, out, model, memory, owner):
        self.out, self.owner = out, owner
        self.codes = {model.Stem.step.__code__: "stem",
                      memory.preserved_readout_proposal.__code__: "solver"}
        self.events = {"stem": [], "solver": []}
        self.entries = {"stem": 0, "solver": 0}
        self.returned = {"stem": 0, "solver": 0}
        self.frames = {}
        self.handles = {kind: (out / (kind.upper() + "_TRACE.jsonl")).open("xb")
                        for kind in self.events}

    def counts(self):
        return dict(Stem_step_entries=self.entries["stem"],
                    Stem_step_completed=self.returned["stem"],
                    solver_entries=self.entries["solver"],
                    solver_completed=self.returned["solver"])

    def emit(self, kind, record):
        self.events[kind].append(record)
        handle = self.handles[kind]
        handle.write(canonical(record) + b"\n")
        handle.flush()
        os.fsync(handle.fileno())

    def callback(self, frame, event, argument):
        kind = self.codes.get(frame.f_code)
        if kind is None or event not in ("call", "return"):
            return
        values = frame.f_locals
        if event == "call":
            index = self.entries[kind]
            self.entries[kind] += 1
            self.frames[id(frame)] = (kind, index)
            if kind == "stem":
                model, state = values["self"], values["state"]
                if state is None:
                    raise AssertionError("qualified Stem calls require explicit State")
                record = dict(event="call", index=index, model=model.identity,
                              core=model.core_id, runtime=model.runtime,
                              input=array_record(values["inputs"]),
                              elapsed=float(values["elapsed"]),
                              before=state_record(state, self.owner),
                              native_backend_supplied=values["native"] is not None)
            else:
                record = dict(event="call", index=index,
                              theta=array_record(values["theta"]),
                              design=array_record(values["edit_design"]),
                              targets=array_record(values["targets"]),
                              retained=array_record(values["retained_design"]),
                              options={key: values[key] for key in
                                       ("ridge", "rank_rtol", "feasibility_tolerance",
                                        "retention_tolerance", "max_update_norm")})
            self.emit(kind, record)
        else:
            saved_kind, index = self.frames.pop(id(frame))
            if saved_kind != kind:
                raise AssertionError("profile frame identity mismatch")
            expected_length = 3 if kind == "stem" else 2
            if type(argument) is not tuple or len(argument) != expected_length:
                self.emit(kind, dict(event="return", index=index, normal=False))
                return
            self.returned[kind] += 1
            if kind == "stem":
                output, state, features = argument
                record = dict(event="return", index=index, normal=True,
                              output=array_record(output), features=array_record(features),
                              after=state_record(state, self.owner))
            else:
                candidate, metrics = argument
                record = dict(event="return", index=index, normal=True,
                              candidate=array_record(candidate), metrics=metrics)
            self.emit(kind, record)

    def start(self):
        if sys.getprofile() is not None:
            raise AssertionError("unexpected existing profile function")
        self._callback = self.callback
        sys.setprofile(self._callback)

    def stop(self):
        sys.setprofile(None)
        for handle in self.handles.values():
            handle.flush()
            os.fsync(handle.fileno())
            handle.close()
        for kind, events in self.events.items():
            save(self.out / (kind.upper() + "_TRACE.json"), events)
        save(self.out / "TRACE_COUNTS.json", self.counts())
        if self.frames:
            raise AssertionError("unclosed profiled frame")
