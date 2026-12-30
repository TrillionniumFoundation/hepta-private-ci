"""Bounded create-only artifact writing and exhaustive scalar checks."""
import json
import os
from fractions import Fraction


def safe_json(value):
    if isinstance(value, Fraction):
        return str(value)
    if isinstance(value, (tuple, list)):
        return [safe_json(v) for v in value]
    if isinstance(value, dict):
        return {str(k): safe_json(v) for k, v in value.items()}
    return value


class Budget:
    def __init__(self, per_file, total):
        self.per_file = per_file
        self.limit = total
        self.used = 0

    def take(self, current, amount):
        if current + amount > self.per_file or self.used + amount > self.limit:
            raise ValueError("frozen artifact byte budget exceeded")
        self.used += amount


class Jsonl:
    def __init__(self, path, budget):
        self.file = path.open("xb")
        self.budget, self.size, self.rows = budget, 0, 0

    def write(self, record):
        data = (json.dumps(safe_json(record), sort_keys=True, separators=(",", ":"))
                + "\n").encode("ascii")
        self.budget.take(self.size, len(data))
        self.file.write(data)
        self.size += len(data)
        self.rows += 1

    def close(self):
        if not self.file.closed:
            self.file.flush()
            os.fsync(self.file.fileno())
            self.file.close()


def write_json(path, record, budget):
    data = (json.dumps(safe_json(record), sort_keys=True, indent=2) + "\n").encode("ascii")
    budget.take(0, len(data))
    with path.open("xb") as handle:
        handle.write(data)
        handle.flush()
        os.fsync(handle.fileno())
    if path.read_bytes() != data:
        raise ValueError("artifact full-byte readback mismatch")


class Checks:
    def __init__(self, sink):
        self.sink = sink
        self.total = self.failed = 0

    def eq(self, ident, actual, expected):
        passed = actual == expected
        self.sink.write({"id": ident, "pass": passed,
                         "actual": actual, "expected": expected})
        self.total += 1
        self.failed += int(not passed)

    def jet(self, ident, actual, expected):
        if actual.n != expected.n:
            raise ValueError("comparison dimension mismatch")
        self.eq(ident + ":v", actual.v, expected.v)
        for i in range(actual.n):
            self.eq(ident + ":g" + str(i), actual.g[i], expected.g[i])
            for j in range(actual.n):
                self.eq(ident + ":h" + str(i) + "," + str(j),
                        actual.h[i][j], expected.h[i][j])
