"""Bounded records for the declared finite qualification; no training helper."""
from collections.abc import Mapping
from dataclasses import fields, is_dataclass
import json
import math
import os
from pathlib import Path
import time
import numpy as np


CASES = (([.2, -.1, .05, .3, -.2], .25),
         ([-.3, .15, .25, -.1, .05], -.35), ([0., 0., 0., 0., 0.], 0.))
STEPS = (1e-5, 3e-6)
ABS_FD, REL_FD = 3e-6, 3e-4
ABS_FACE, REL_FACE = 2e-10, 2e-8


def save_json(path, value):
    raw = (json.dumps(value, ensure_ascii=False, sort_keys=True, allow_nan=False) + "\n").encode()
    with Path(path).open("xb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())


class Records:
    def __init__(self, output, deadline):
        self.output, self.deadline = Path(output), deadline
        self.stream = (self.output / "CHECKS.jsonl").open("x")
        self.count, self.io_failures, self.failed = 0, [], []
        self.stats = dict(forward_attempts=0, forward_completed=0, reverse_attempts=0,
                          reverse_completed=0, body_steps=0, coordinate_comparisons=0,
                          state_direction_comparisons=0, structural_cases=0, legacy_faces=0)

    def clock(self):
        if time.monotonic() >= self.deadline:
            raise TimeoutError("qualification internal deadline exhausted")

    def emit(self, record):
        record = dict(record, ordinal=self.count)
        try:
            self.stream.write(json.dumps(record, sort_keys=True, allow_nan=False) + "\n")
            self.stream.flush()
            os.fsync(self.stream.fileno())
        except BaseException as exc:
            self.io_failures.append(type(exc).__name__)
            raise
        self.count += 1

    def require(self, name, ok, **details):
        passed = bool(ok)
        self.emit(dict(name=name, passed=passed, **details))
        if not passed:
            self.failed.append(name)
            raise AssertionError(name)

    def near(self, name, actual, expected, *, atol=ABS_FACE, rtol=REL_FACE, **details):
        left, right = np.asarray(actual, dtype=float), np.asarray(expected, dtype=float)
        shape_ok = left.shape == right.shape
        finite = bool(np.isfinite(left).all() and np.isfinite(right).all())
        error = np.abs(left-right) if shape_ok and finite else None
        limit = atol+rtol*np.maximum(np.abs(left), np.abs(right)) if error is not None else None
        self.require(name, error is not None and bool(np.all(error <= limit)),
                     actual_shape=list(left.shape), expected_shape=list(right.shape),
                     finite=finite, maximum_absolute_error=None if error is None else float(error.max(initial=0)),
                     atol=atol, rtol=rtol, **details)

    def forward(self, model, parameters, x, u0=None):
        self.clock()
        self.stats["forward_attempts"] += 1
        trace = (model.forward(parameters, x) if u0 is None
                 else model.forward(parameters, x, u0=u0))
        self.stats["forward_completed"] += 1
        self.stats["body_steps"] += int(trace.work["distinct_body_steps"])
        self.clock()
        return trace

    def reverse(self, model, trace, *, legacy=False):
        self.clock()
        self.stats["reverse_attempts"] += 1
        result = model.reverse(trace, 0.0) if legacy else model.reverse(trace)
        self.stats["reverse_completed"] += 1
        self.clock()
        return result

    def close(self):
        try:
            self.stream.flush()
            os.fsync(self.stream.fileno())
            self.stream.close()
        except BaseException as exc:
            self.io_failures.append(type(exc).__name__)
            raise


def save_tree(output, stem, value):
    """Preserve numeric trace/gradient arrays without object arrays or pickle."""
    arrays = {}

    def walk(item):
        if isinstance(item, np.ndarray):
            if item.dtype.kind not in "biuf" or not np.isfinite(item).all():
                raise ValueError("only finite numeric trace arrays are permitted")
            key = "array_"+str(len(arrays))
            arrays[key] = np.array(item, copy=True)
            return dict(kind="ndarray", key=key, dtype=item.dtype.str, shape=list(item.shape))
        if isinstance(item, np.generic):
            return walk(item.item())
        if is_dataclass(item):
            return dict(kind="dataclass", type=type(item).__name__,
                        fields={f.name: walk(getattr(item, f.name)) for f in fields(item)
                                if f.name != "owner"})
        if isinstance(item, Mapping):
            return dict(kind="mapping", items={str(k): walk(v) for k, v in item.items()})
        if isinstance(item, (tuple, list)):
            return dict(kind=type(item).__name__, items=[walk(v) for v in item])
        if item is None or isinstance(item, (str, bool, int)):
            return item
        if isinstance(item, float) and math.isfinite(item):
            return item
        raise TypeError("unsupported trace value: "+type(item).__name__)

    tree = walk(value)
    with (Path(output) / (stem+".npz")).open("xb") as stream:
        np.savez_compressed(stream, **arrays)
        stream.flush()
        os.fsync(stream.fileno())
    save_json(Path(output) / (stem+".json"), tree)
