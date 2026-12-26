"""Original Owner: one independent joint portfolio integration build and three exact tests."""
from pathlib import Path
from hashlib import sha256
import json
import os
import re
import stat
import time
import byte_inputs as bio
import worker_checks as checks

NAMES = (
    "joint_integer_dp_matches_all_action_orders",
    "joint_policy_runs_real_points_and_pays_both_heads",
    "joint_global_budget_closed_output_and_partial_failure",
)
OBSERVED = {"compile": "not_run", "listing": "not_run", "artifact": None,
    "portfolio_assertions_complete": False, "actual_primitive_counter_dump": None,
    "records": [], "Root_JS_oracle_comparison": None,
    "actual_list_names": [], "cases": [{"name": n, "status": "not_run",
    "passed": False, "first_error": None} for n in NAMES]}


class Meter:
    aggregate_limit = 2 * 1024 ** 3
    last_completed_ns = None
    last_completed_source = None

    def __init__(self, output):
        self.assets = Path(output)
        self.samples = []

    def sample(self, root, deadline, strict=False):
        bio.require(Path(root) == self.assets and self.assets.resolve(strict=True) ==
                    self.assets, "single_new_golden_disk_root")
        bio.require(len(self.samples) < 96, "finite_complete_disk_samples")
        row = {"root": str(self.assets), "started_ns": time.monotonic_ns(),
            "completed_ns": None, "complete": False, "bytes": 0, "files": 0,
            "directories": 0, "transient_absent": 0, "first_error": None}
        self.samples.append(row)
        def onerror(exc):
            if isinstance(exc, FileNotFoundError) and not strict and exc.filename and \
                    Path(exc.filename).is_relative_to(self.assets / "target"):
                row["transient_absent"] += 1
                return
            raise exc
        try:
            for directory, dirs, files in os.walk(self.assets, followlinks=False, onerror=onerror):
                bio.check_time(deadline)
                row["directories"] += 1
                bio.require(row["directories"] <= 20000, "owned_directory_sample_bound")
                for name in dirs:
                    p = Path(directory) / name
                    try:
                        st = p.lstat()
                    except FileNotFoundError:
                        bio.require(not strict and p.is_relative_to(self.assets / "target"),
                                    "only_active_target_transient_directory")
                        row["transient_absent"] += 1
                        continue
                    bio.require(stat.S_ISDIR(st.st_mode), "no_owned_directory_symlink")
                for name in files:
                    bio.check_time(deadline)
                    p = Path(directory) / name
                    try:
                        st = p.lstat()
                    except FileNotFoundError:
                        bio.require(not strict and p.is_relative_to(self.assets / "target"),
                                    "only_active_target_transient_file")
                        row["transient_absent"] += 1
                        continue
                    bio.require(stat.S_ISREG(st.st_mode) and st.st_nlink >= 1,
                                "owned_regular_file")
                    row["bytes"] += st.st_size
                    row["files"] += 1
                    bio.require(row["files"] <= 60000 and
                        row["bytes"] <= self.aggregate_limit, "golden_owned_disk_cap")
            row["complete"] = True
            row["completed_ns"] = time.monotonic_ns()
