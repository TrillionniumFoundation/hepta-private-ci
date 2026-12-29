"""Bounded research reservations and private create-only evidence."""
import math
import os
from pathlib import Path
import struct
import time

from public_cohort.io_bound import canonical, sha, read_pinned, strict_json
from .config import INTERNAL_SECONDS, LIMITS


class Budget:
    def __init__(self):
        self.started = time.monotonic()
        self.counts = dict.fromkeys(LIMITS, 0)
        self.first_error = None
        self.cleanup_errors = []

    def checkpoint(self):
        if self.first_error is not None:
            raise RuntimeError("absorbed_failure")
        if time.monotonic() - self.started > INTERNAL_SECONDS:
            raise TimeoutError("absolute_internal_deadline")

    def add(self, key, amount):
        self.checkpoint()
        self.reserve(key, amount)

    def reserve(self, key, amount):
        if key not in LIMITS or type(amount) is not int or amount < 0:
            raise ValueError("invalid_reservation")
        proposed = self.counts[key] + amount
        if proposed > LIMITS[key]:
            raise RuntimeError("budget_rejection:" + key)
        self.counts[key] = proposed

    def fail(self, phase, error):
        observed = {"phase": phase, "type": type(error).__name__,
                    "message": str(error)[:2048]}
        if self.first_error is None:
            self.first_error = observed
        return observed

    def snapshot(self):
        return {"reserved_work": dict(self.counts), "first_error": self.first_error,
                "cleanup_errors": list(self.cleanup_errors),
                "elapsed_seconds": time.monotonic() - self.started,
                "native_episode_account": False}


def safe(value):
    if isinstance(value, float) and not math.isfinite(value):
        return {"nonfinite_float": value.hex()}
    if isinstance(value, dict):
        return {str(k): safe(v) for k, v in value.items()}
    if isinstance(value, (tuple, list)):
        return [safe(v) for v in value]
    return value


class Writer:
    def __init__(self, root, budget):
        self.root, self.budget, self.files = Path(root), budget, []
        self.root.mkdir(mode=0o700, parents=False, exist_ok=False)

    def write(self, name, raw, failure=False):
        if type(name) is not str or "/" in name or "\\" in name or name in ("", ".", ".."):
            raise ValueError("flat_output_name")
        charge = self.budget.reserve if failure else self.budget.add
        charge("failure_output_bytes" if failure else "normal_output_bytes", len(raw))
        charge("output_files", 1)
        row = {"name": name, "bytes": len(raw), "sha256": sha(raw),
               "complete": False, "written_bytes": 0, "first_error": None}
        self.files.append(row)
        fd, primary = None, None
        try:
            fd = os.open(self.root / name,
                         os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
            while row["written_bytes"] < len(raw):
                if not failure:
                    self.budget.checkpoint()
                start = row["written_bytes"]
                n = os.write(fd, raw[start:start + 65536])
                if n <= 0:
                    raise OSError("short_output")
                row["written_bytes"] += n
            st = os.fstat(fd)
            if st.st_size != len(raw) or st.st_nlink != 1:
                raise OSError("output_metadata")
        except BaseException as error:
            primary = error
            row["first_error"] = {"type": type(error).__name__, "message": str(error)[:1024]}
            raise
        finally:
            if fd is not None:
                try:
                    os.close(fd)
                except BaseException as error:
                    cleanup = {"phase": "output_close", "name": name,
                               "type": type(error).__name__, "message": str(error)[:1024]}
                    row["cleanup_error"] = cleanup
                    self.budget.cleanup_errors.append(cleanup)
                    if primary is None:
                        row["first_error"] = cleanup
                        raise
        row["complete"] = True
        return dict(row)

    def json(self, name, value, failure=False, cap=512000):
        raw = canonical(safe(value)) + b"\n"
        if len(raw) > cap:
            raise ValueError("json_output_cap:" + name)
        return self.write(name, raw, failure)

    def vector(self, name, values):
        self.budget.add("serialize_float_words", len(values))
        return self.write(name, struct.pack("<" + "d" * len(values), *values))
