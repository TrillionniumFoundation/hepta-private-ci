"""Sampled stop plus final exact acceptance gates for the original 19 writers."""
import os
from pathlib import Path
import stat
import time

def scan(folder):
    stream, first, rows = None, None, []
    try:
        stream = os.scandir(folder)
        for entry in stream:
            rows.append(entry)
            if len(rows) > 64:
                raise ValueError("SCIENCE_DIRECTORY_ENTRY_COUNT")
    except BaseException as error:
        first = error, error.__traceback__
    finally:
        if stream is not None:
            try:
                stream.close()
            except BaseException as error:
                if first is None:
                    first = error, error.__traceback__
    if first:
        raise first[0].with_traceback(first[1])
    return rows

class OutputMonitor:
    def __init__(self, science, actual, limits):
        self.science, self.actual = Path(science), Path(actual)
        self.caps = limits["per_path_max_bytes"]
        self.total_cap = limits["total_ordinary_bytes_cap"]
        self.allowed = set(limits["allowed"])
        if len(self.allowed) != 19 or set(self.caps) != self.allowed or self.total_cap != 128 << 20:
            raise ValueError("ORIGINAL_SCIENCE_OUTPUT_CONTRACT")
        self.directories = {""}
        for name in self.allowed:
            self.directories.update(str(p) for p in Path(name).parents if str(p) != ".")
        self.last = None
        self.maximum_interval = 0.0
        self.polls = 0
        self.peak_bytes = 0
        self.last_files = []
        self.first_error = None

    def _observe(self):
        rows, dirs, todo = [], 0, [self.science]
        while todo:
            folder = todo.pop()
            dirs += 1
            if dirs > 64:
                raise ValueError("SCIENCE_DIRECTORY_COUNT")
            for entry in scan(folder):
                p = Path(entry.path)
                rel = p.relative_to(self.science).as_posix()
                info = entry.stat(follow_symlinks=False)
                if stat.S_ISDIR(info.st_mode):
                    if rel not in self.directories or len(p.parts) > len(self.science.parts) + 4:
                        raise ValueError("SCIENCE_DIRECTORY_ALLOWLIST")
                    todo.append(p)
                elif stat.S_ISREG(info.st_mode):
                    rows.append(dict(path=rel, bytes=info.st_size))
                    if rel not in self.allowed or info.st_size > self.caps[rel]:
                        raise ValueError("SCIENCE_FILE_ALLOWLIST_OR_CAP")
                    if len(rows) > 19:
                        raise ValueError("SCIENCE_FILE_COUNT")
                else:
                    raise ValueError("SCIENCE_SPECIAL_FILE")
        total = sum(row["bytes"] for row in rows)
        self.peak_bytes = max(self.peak_bytes, total)
        self.last_files = sorted(rows, key=lambda row: row["path"])
        if total > self.total_cap:
            raise ValueError("SCIENCE_TOTAL_128_MIB")
        for name in ("unittest.stdout.log", "unittest.stderr.log"):
            try:
                info = os.stat(self.actual / name, follow_symlinks=False)
            except FileNotFoundError:
                continue
            if not stat.S_ISREG(info.st_mode) or info.st_size > 512 << 10:
                raise ValueError("ORDINARY_STREAM_512_KIB")

    def __call__(self, force=False):
        now = time.monotonic()
        if not force and self.last is not None and now - self.last < .05:
            return
        if self.last is not None:
            self.maximum_interval = max(self.maximum_interval, now - self.last)
        self.last = now
        self.polls += 1
        try:
            self._observe()
        except BaseException as error:
            if self.first_error is None:
                try:
                    self.first_error = dict(type=type(error).__name__, message=str(error)[:1024])
                except BaseException:
                    pass
            raise

    def record(self):
        return dict(schema="hepta.gamma-output-monitor.v1", polls=self.polls,
                    maximum_observed_interval_seconds=self.maximum_interval,
                    peak_sampled_science_bytes=self.peak_bytes,
                    last_files=self.last_files, first_error=self.first_error,
                    sampled_stop_not_filesystem_quota=True,
                    final_quiescent_acceptance_required=True,
                    instantaneous_aggregate_file_quota_claimed=False)
