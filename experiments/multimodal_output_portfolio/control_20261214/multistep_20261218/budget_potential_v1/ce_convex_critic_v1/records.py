"""Immediate append/fsync records; numerical failures remain in the ledger."""

from fractions import Fraction
import json
import os
from pathlib import Path
import mpmath as mp


def number(value):
    if isinstance(value, Fraction):
        return mp.mpf(value.numerator) / value.denominator
    if isinstance(value, float):
        n, d = value.as_integer_ratio()
        return mp.mpf(n) / d
    return mp.mpf(value)


def pair(name, actual, reference, absolute="2e-12", relative="2e-12"):
    return name, actual, reference, absolute, relative


def append(path, value):
    with Path(path).open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(value, sort_keys=True, allow_nan=False) + "\n")
        handle.flush()
        os.fsync(handle.fileno())


def write_json(path, value):
    with Path(path).open("x", encoding="utf-8") as handle:
        json.dump(value, handle, indent=2, sort_keys=True, allow_nan=False)
        handle.write("\n")
        handle.flush()
        os.fsync(handle.fileno())


class Recorder:
    def __init__(self, path):
        self.path = Path(path)
        self.path.open("x", encoding="utf-8").close()
        self.cases = self.numerical = self.boolean = self.failed = 0
        self.maximum_absolute_error = mp.mpf(0)
        self.kinds = {}

    def check(self, kind, key, comparisons=(), flags=None, details=None):
        numbers, flags = [], flags or {}
        for name, actual, reference, absolute, relative in comparisons:
            actual, reference = number(actual), number(reference)
            error = abs(actual - reference)
            tolerance = number(absolute) + number(relative) * abs(reference)
            ok = bool(
                mp.isfinite(actual) and mp.isfinite(reference) and error <= tolerance
            )
            numbers.append(
                {
                    "name": name,
                    "actual": mp.nstr(actual, 75),
                    "reference": mp.nstr(reference, 75),
                    "error": mp.nstr(error, 75),
                    "tolerance": mp.nstr(tolerance, 75),
                    "ok": ok,
                }
            )
            self.maximum_absolute_error = max(self.maximum_absolute_error, error)
        logical = {name: bool(value) for name, value in flags.items()}
        ok = all(item["ok"] for item in numbers) and all(logical.values())
        record = {
            "kind": kind,
            "key": key,
            "numerical": numbers,
            "boolean": logical,
            "ok": ok,
            "details": details or {},
        }
        append(self.path, record)
        self.cases += 1
        self.numerical += len(numbers)
        self.boolean += len(logical)
        self.failed += not ok
        self.kinds[kind] = self.kinds.get(kind, 0) + 1
        return ok
