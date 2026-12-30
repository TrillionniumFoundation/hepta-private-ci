"""The frozen diagnostic's tighter provider-aware execution accounting."""
import hashlib
import json
import os
from pathlib import Path
import resource
import time

MIB = 1 << 20
MAX_RSS = 1024 * MIB
MAX_WORK = 128 * MIB
MAX_FINAL = 32 * MIB
MAX_NUMERIC = 128 * MIB
# Conservative reservation for non-cache numeric storage, including all four
# baseline retained rows, states, windows, statistics, solve and block temporaries.
# This accounts explicit algorithm storage; actual process RSS is checked too.
NON_CACHE_RESERVATION = 80 * MIB
PROVIDER_WORK_DEADLINE = 570.0


class BudgetFailure(RuntimeError):
    pass


def write_json(path, value, *, exclusive=False):
    raw = (json.dumps(value, indent=2, sort_keys=True, allow_nan=False) + "\n").encode()
    if len(raw) > 4 * MIB:
        raise BudgetFailure("JSON artifact exceeds provider per-file bound")
    path = Path(path)
    if exclusive:
        with path.open("xb") as handle:
            handle.write(raw)
            handle.flush()
            os.fsync(handle.fileno())
    else:
        temporary = path.with_suffix(path.suffix + ".next")
        with temporary.open("wb") as handle:
            handle.write(raw)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temporary, path)
    return dict(file=path.name, bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())


def file_bytes(root):
    total, count = 0, 0
    for path in Path(root).rglob("*"):
        if path.is_symlink():
            raise BudgetFailure("work directory contains a symlink")
        if path.is_file():
            total += path.stat().st_size
            count += 1
            if count > 4096:
                raise BudgetFailure("work file count bound")
    return total


class WorkBudget:
    def __init__(self, work, output, started):
        self.work, self.output, self.started = Path(work), Path(output), started
        self.phase = "startup"
        self.seed_receipts = []
        self.retained_cache_bytes = 0
        self.peak_accounted_numeric_bytes = 0
        self.peak_work_file_bytes = 0
        self.maximum_rss_bytes = 0
        self.forward_attempts = {}

    def check(self, phase):
        self.phase = phase
        if phase.endswith("/train-hidden") or phase.endswith("/validation-hidden"):
            self.forward_attempts[phase] = self.forward_attempts.get(phase, 0) + 1
        self.maximum_rss_bytes = max(self.maximum_rss_bytes,
                                     int(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss) * 1024)
        self.peak_accounted_numeric_bytes = max(self.peak_accounted_numeric_bytes,
                                               self.retained_cache_bytes + NON_CACHE_RESERVATION)
        self.peak_work_file_bytes = max(self.peak_work_file_bytes, file_bytes(self.work))
        self.progress()
        if time.monotonic() - self.started >= min(840.0, PROVIDER_WORK_DEADLINE):
            raise BudgetFailure("tighter provider work deadline at " + phase)
        if self.maximum_rss_bytes > MAX_RSS:
            raise BudgetFailure("process RSS limit")
        if self.peak_accounted_numeric_bytes > MAX_NUMERIC:
            raise BudgetFailure("accounted numeric storage limit")
        if self.peak_work_file_bytes > MAX_WORK:
            raise BudgetFailure("working file byte limit")
        if sum(self.forward_attempts.values()) > 612:
            raise BudgetFailure("original encoder forward attempt limit")

    def summary(self):
        return dict(elapsed_seconds=time.monotonic() - self.started, phase=self.phase,
                    maximum_rss_bytes=self.maximum_rss_bytes,
                    peak_accounted_live_numeric_array_bytes=self.peak_accounted_numeric_bytes,
                    non_cache_numeric_reservation_bytes=NON_CACHE_RESERVATION,
                    retained_hidden_cache_bytes=self.retained_cache_bytes,
                    peak_working_file_bytes=self.peak_work_file_bytes,
                    forward_attempts=dict(self.forward_attempts),
                    original_soft_seconds=840, original_hard_seconds=900,
                    additional_provider_work_deadline_seconds=PROVIDER_WORK_DEADLINE,
                    original_seed_count=4, new_test_evaluation=False)

    def progress(self):
        write_json(self.output / "quadratic_PROGRESS.json",
                   dict(schema="hepta.quadratic-progress.v1", resources=self.summary(),
                        preflight=self.seed_receipts))
