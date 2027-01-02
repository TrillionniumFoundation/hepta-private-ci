"""Evidence helpers independent of the mixture transport implementation."""
import hashlib
import json
import os
from pathlib import Path

import numpy as np

TABLES = ("models", "cells", "lineage", "sessions", "events")


def identity(raw):
    return dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest(),
                git_blob=hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest())


def write_json(path, value):
    with path.open("x", encoding="utf-8") as stream:
        json.dump(value, stream, ensure_ascii=False, indent=2, allow_nan=False)
        stream.write("\n")


def snapshot(base, lock, freeze):
    result = {}
    for directory, expected in (("runtime", lock["sources"]), ("inputs", lock["models"])):
        root = base / directory
        found = set()
        for path in root.rglob("*"):
            if path.is_symlink():
                raise ValueError("input symlink: " + str(path))
            if path.is_file():
                found.add(path.relative_to(root).as_posix())
        if found != set(expected):
            raise ValueError("input closure differs: " + directory)
        for name, pin in expected.items():
            actual = identity((root / name).read_bytes())
            if actual != pin:
                raise ValueError("input identity differs: " + name)
            result[directory + "/" + name] = actual
    for name, pin in freeze["files"].items():
        path = base / name
        if path.is_symlink() or not path.is_file() or identity(path.read_bytes()) != pin:
            raise ValueError("frozen control differs: " + name)
        result[name] = pin
    return result


def array_record(value):
    raw = value.tobytes()
    return dict(shape=list(value.shape), dtype=value.dtype.str, bytes_hex=raw.hex(),
                values=value.tolist(), sha256=hashlib.sha256(raw).hexdigest())


def state_record(state):
    return dict(core_id=state.core_id, cursor=state.cursor,
                physical_time=state.physical_time, physical_time_hex=float(state.physical_time).hex(),
                receipt=state.receipt, receipt_cursor=state.receipt_cursor,
                **{name: array_record(getattr(state, name))
                   for name in ("boundary", "ready", "memory")})


def state_key(state, *, latent_only=False):
    return (None if latent_only else state.core_id, state.cursor,
            float(state.physical_time).hex(), state.receipt, state.receipt_cursor,
            tuple((getattr(state, name).shape, getattr(state, name).dtype.str,
                   getattr(state, name).tobytes()) for name in ("boundary", "ready", "memory")))


def tables(owner):
    return {name: owner.db.execute("SELECT * FROM " + name + " ORDER BY 1,2").fetchall()
            for name in TABLES}


def table_record(rows):
    result = {}
    for name, records in rows.items():
        encoded = [[identity(x) if isinstance(x, bytes) else x for x in row] for row in records]
        result[name] = dict(rows=len(records), sha256=hashlib.sha256(
            json.dumps(encoded, sort_keys=True, allow_nan=False).encode()).hexdigest())
    return result


class Records:
    def __init__(self, output):
        self.output, self.checks = output, []
        self.started = self.completed = 0
        self.trace = (output / "TRACE.jsonl").open("x", encoding="utf-8")

    def emit(self, kind, **fields):
        self.trace.write(json.dumps(dict(kind=kind, **fields), allow_nan=False) + "\n")
        self.trace.flush()
        os.fsync(self.trace.fileno())

    def check(self, name, passed, **fields):
        entry = dict(name=name, passed=bool(passed), **fields)
        self.checks.append(entry)
        self.emit("check", **entry)
        if not passed:
            raise AssertionError(name)

    def reject(self, name, call, error=ValueError, owner=None):
        before = None if owner is None else tables(owner)
        try:
            call()
        except error as caught:
            self.emit("rejected", name=name, error_type=type(caught).__name__, error=str(caught))
        else:
            self.check(name + ":rejection", False)
        if owner is not None:
            after = tables(owner)
            self.check(name + ":tables_unchanged", before == after,
                       before=table_record(before), after=table_record(after))

    def save_state(self, name, state, encode):
        raw = encode(state)
        with (self.output / (name + ".state.npz")).open("xb") as stream:
            stream.write(raw)
        self.emit("state", name=name, state=state_record(state), artifact=identity(raw))

    def wrap_step(self, original):
        def observed(model, inputs, state=None, *, elapsed=1., native=None):
            self.started += 1
            ordinal = self.started
            initial = model.initial() if state is None else state
            self.emit("step_start", ordinal=ordinal, model=model.identity,
                      inputs=array_record(np.asarray(inputs)), elapsed=elapsed,
                      state=state_record(initial))
            try:
                result = original(model, inputs, state, elapsed=elapsed, native=native)
            except BaseException as error:
                self.emit("step_error", ordinal=ordinal, error_type=type(error).__name__, error=str(error))
                raise
            self.completed += 1
            output, after, features = result
            self.emit("step_end", ordinal=ordinal, state=state_record(after),
                      output=array_record(output), features=array_record(features))
            return result
        return observed
