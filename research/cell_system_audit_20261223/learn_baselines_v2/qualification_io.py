"""Artifact custody and transparent call accounting; imports only the standard library."""
from fractions import Fraction
import hashlib
import json
import math
import os
from pathlib import Path
import resource
import time
from types import SimpleNamespace

MAX_JSON_BYTES = 8 << 20


def require(value, message):
    if not value:
        raise RuntimeError(message)


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def json_value(value, numpy=None, depth=0):
    require(depth <= 16, "bounded qualification serialization")
    if type(value) is Fraction:
        return {"fraction": [value.numerator, value.denominator]}
    if value is None or type(value) in (bool, int, str):
        return value
    if type(value) is float:
        return value if math.isfinite(value) else {"nonfinite": repr(value)}
    if numpy is not None:
        if isinstance(value, numpy.ndarray):
            require(value.size <= 32768, "bounded retained numerical array")
            return json_value(value.tolist(), numpy, depth + 1)
        if isinstance(value, numpy.generic):
            return json_value(value.item(), numpy, depth + 1)
    if type(value) in (list, tuple):
        require(len(value) <= 32768, "bounded retained sequence")
        return [json_value(item, numpy, depth + 1) for item in value]
    if isinstance(value, dict):
        require(len(value) <= 128 and all(type(key) is str for key in value), "bounded retained mapping")
        return {key: json_value(item, numpy, depth + 1) for key, item in value.items()}
    raise TypeError("unsupported retained value type: " + type(value).__name__)


def write_json(path, value, numpy=None):
    path = Path(path)
    data = (json.dumps(json_value(value, numpy), sort_keys=True, indent=2, allow_nan=False) + "\n").encode()
    require(len(data) <= MAX_JSON_BYTES, "bounded JSON artifact")
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("xb") as handle:
        handle.write(data)
        handle.flush()
        os.fsync(handle.fileno())
    descriptor = os.open(path.parent, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(descriptor)
    finally:
        os.close(descriptor)
    return {"path": str(path), "bytes": len(data), "sha256": sha256(data)}


def resources():
    usage = resource.getrusage(resource.RUSAGE_SELF)
    return {"wall_monotonic_ns": time.perf_counter_ns(), "process_cpu_ns": time.process_time_ns(),
            "process_cumulative_peak_rss_bytes": usage.ru_maxrss * 1024,
            "observed_threads": sum(1 for _ in Path("/proc/self/task").iterdir()),
            "rss_scope": "Linux cumulative process high-water mark, not a per-case increment or simultaneous fleet peak"}


def source_guard(source, manifest):
    source = Path(source)
    rows = manifest["files"]
    require(len(rows) == len({row["path"] for row in rows}), "unique source manifest")
    files = {p.name for p in source.iterdir() if not p.name.startswith(".hepta-lock-")}
    require(files == {row["path"] for row in rows}, "complete frozen source directory")
    for row in rows:
        path = source / row["path"]
        require(path.parent == source and path.is_file() and not path.is_symlink(), "flat ordinary source")
        data = path.read_bytes()
        require(len(data) == row["bytes"] and sha256(data) == row["sha256"], "source drift: " + row["path"])


class RejectNumericalAccess:
    def __getattr__(self, name):
        raise AssertionError("invalid input reached numerical dependency: " + name)


class CallAudit:
    """Forward to the admitted package functions, recording durable intents and returns."""
    def __init__(self, actual_dependencies, path):
        self.actual = actual_dependencies
        self.path = Path(path)
        self.handle = self.path.open("xb")
        self.handle.flush()
        os.fsync(self.handle.fileno())
        directory = os.open(self.path.parent, os.O_RDONLY | os.O_DIRECTORY)
        try:
            os.fsync(directory)
        finally:
            os.close(directory)
        self.sequence = 0
        self.case = None
        self.input_sha256 = None
        self.counts = {"grad_factory_intents": 0, "grad_factory_returns": 0,
                       "grad_invocation_intents": 0, "grad_returns": 0,
                       "bvls_invocation_intents": 0, "bvls_returns": 0}
        self.dependencies = SimpleNamespace(
            numpy=self.actual.numpy, autograd_numpy=self.actual.autograd_numpy,
            autograd=SimpleNamespace(grad=self.grad), lsq_linear=self.solve)

    def select(self, name, input_sha256):
        require(type(name) is str and "/" in name and len(input_sha256) == 64, "call context")
        self.case, self.input_sha256 = name, input_sha256

    def emit(self, event, extra=None):
        require(self.case is not None, "case selected before any package call")
        self.sequence += 1
        record = {"sequence": self.sequence, "case": self.case, "input_sha256": self.input_sha256,
                  "event": event, "wall_monotonic_ns": time.perf_counter_ns(),
                  "process_cpu_ns": time.process_time_ns(), "counts": dict(self.counts)}
        if extra is not None:
            record["material"] = json_value(extra, self.actual.numpy)
        data = (json.dumps(record, sort_keys=True, allow_nan=False) + "\n").encode()
        require(len(data) <= MAX_JSON_BYTES, "bounded call event")
        self.handle.write(data)
        self.handle.flush()
        os.fsync(self.handle.fileno())

    def grad(self, objective, *args, **kwargs):
        self.counts["grad_factory_intents"] += 1
        self.emit("autograd_grad_factory_intent", {
            "actual_package": self.actual.autograd.__file__,
            "actual_entry_module": self.actual.autograd.grad.__module__,
            "actual_entry_name": self.actual.autograd.grad.__name__})
        try:
            actual_gradient = self.actual.autograd.grad(objective, *args, **kwargs)
        except BaseException as error:
            self.emit("autograd_grad_factory_exception", {"type": type(error).__name__, "message": str(error)})
            raise
        self.counts["grad_factory_returns"] += 1
        self.emit("autograd_grad_factory_return")

        def invoke(*values, **options):
            self.counts["grad_invocation_intents"] += 1
            self.emit("autograd_gradient_intent", {"arguments": values, "keyword_arguments": options})
            try:
                result = actual_gradient(*values, **options)
            except BaseException as error:
                self.emit("autograd_gradient_exception", {"type": type(error).__name__, "message": str(error)})
                raise
            self.counts["grad_returns"] += 1
            self.emit("autograd_gradient_return", {"raw_gradient": result})
            return result
        return invoke

    def solve(self, design, response, **options):
        self.counts["bvls_invocation_intents"] += 1
        self.emit("scipy_bvls_intent", {"actual_entry_module": self.actual.lsq_linear.__module__,
                  "actual_entry_name": self.actual.lsq_linear.__name__, "design": design,
                  "response": response, "options": options})
        try:
            result = self.actual.lsq_linear(design, response, **options)
        except BaseException as error:
            self.emit("scipy_bvls_exception", {"type": type(error).__name__, "message": str(error)})
            raise
        self.counts["bvls_returns"] += 1
        self.emit("scipy_bvls_return", {"raw_result": dict(result)})
        return result

    def close(self):
        self.handle.flush()
        os.fsync(self.handle.fileno())
        self.handle.close()


def inventory(root):
    root = Path(root)
    records = []
    for path in sorted(root.rglob("*")):
        if path.is_dir():
            continue
        require(path.is_file() and not path.is_symlink(), "ordinary result member")
        data = path.read_bytes()
        require(len(data) <= MAX_JSON_BYTES, "bounded result member")
        records.append({"path": str(path.relative_to(root)), "bytes": len(data), "sha256": sha256(data)})
    require(sum(row["bytes"] for row in records) <= 64 << 20, "total qualification artifact bound")
    return records
