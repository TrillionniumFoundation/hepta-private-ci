"""Physical retention fences around the unchanged complete neural callback."""

import os
from pathlib import Path
import time

from gate_io import require, write


def snapshot(directory):
    memory = {line.split(":", 1)[0]: line.split(":", 1)[1].strip()
              for line in Path("/proc/meminfo").read_text().splitlines()}
    disk = os.statvfs(directory)
    return {"available_memory_bytes": int(memory["MemAvailable"].split()[0]) * 1024,
            "free_bytes": disk.f_bavail * disk.f_frsize, "free_inodes": disk.f_favail}


def admit_start(directory, policy):
    observed = snapshot(directory)
    for key, value in observed.items():
        require(value >= policy["minimum_start_" + key], "Frozen physical admission reserve not available: " + key)
    return observed


class ResourceFence:
    """A cutoff aborts the gate. It never creates a statistical observation."""

    def __init__(self, callback, policy, started_wall, started_cpu):
        self.callback, self.policy = callback, policy
        self.started_wall, self.started_cpu = started_wall, started_cpu
        self.completed_native_bytes, self.rows = 0, []

    def elapsed(self):
        return {"wall_seconds": time.perf_counter() - self.started_wall,
                "cpu_seconds": time.process_time() - self.started_cpu}

    def require_deadlines(self):
        observed = self.elapsed()
        require(observed["wall_seconds"] < self.policy["maximum_wall_seconds"]
                and observed["cpu_seconds"] < self.policy["maximum_cpu_seconds"],
                "Frozen physical deadline reached; no accepted or budget-exhausted result")
        return observed

    def __call__(self, case, directory):
        elapsed, before = self.require_deadlines(), snapshot(directory)
        for key in ("free_bytes", "free_inodes"):
            require(before[key] >= self.policy["minimum_block_" + key],
                    "Issued block lacks its frozen physical retention reserve: " + key)
        require(self.completed_native_bytes < self.policy["maximum_completed_native_bytes"],
                "Native evidence budget reached; do not replace the issued block")
        write(directory / "RESOURCE-BEFORE.json", {
            "observed": before, "elapsed": elapsed, "previous_native_bytes": self.completed_native_bytes,
            "cutoff_is_failure_not_acceptance_exhaustion_or_resampling": True})
        block = self.callback(case, directory)
        byte_count = sum(path.stat().st_size for path in directory.rglob("*") if path.is_file())
        self.completed_native_bytes += byte_count
        row = {"block_index": case["block_index"], "block_bytes_before_resource_after_and_observation": byte_count,
               "cumulative_completed_native_bytes": self.completed_native_bytes,
               "elapsed": self.elapsed(), "observed": snapshot(directory)}
        write(directory / "RESOURCE-AFTER.json", row)
        self.rows.append(row)
        self.require_deadlines()
        require(self.completed_native_bytes <= self.policy["maximum_completed_native_bytes"],
                "Complete callback exceeded native evidence cutoff; no capital commit")
        return block
