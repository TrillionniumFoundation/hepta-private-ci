"""Same caps over twenty-three roots, including the short owned CLI socket namespace."""
from hashlib import sha256
from pathlib import Path
import json
import os
import re
import stat
import time
from byte_inputs import require, check_time, stamp, read_file
from cargo_disk import CargoDisk
RUN_ROOT = Path("/home/qian-qi/.cache/ndu-native35-qualification-282018167c22-v1")
WARM_ROOT = Path("/home/qian-qi/.cache/ndu-generation-worker-observed-path-validation-282018167c22-v6")

GIB = 1024 ** 3
AGGREGATE_LIMIT = 20 * GIB
NEW_ROOT_LIMIT = 12 * GIB
FREE_RESERVE = 2 * GIB
FREE_INTERVAL_NS = 1_000_000_000
FREE_SAMPLE_CAP = 4096
RETAINED_ROOTS = {
    "retained_failed_v1": Path("/home/qian-qi/.cache/ndu-generation-worker-observed-path-validation-282018167c22-v1"),
    "retained_failed_v2": Path("/home/qian-qi/.cache/ndu-generation-worker-observed-path-validation-282018167c22-v2"),
    "retained_failed_v3": Path("/home/qian-qi/.cache/ndu-generation-worker-observed-path-validation-282018167c22-v3"),
    "retained_failed_v4": Path("/home/qian-qi/.cache/ndu-generation-worker-observed-path-validation-282018167c22-v4"),
    "retained_failed_v5": Path("/home/qian-qi/.cache/ndu-generation-worker-observed-path-validation-282018167c22-v5"),
    "retained_failed_v7": Path("/home/qian-qi/.cache/ndu-generation-worker-observed-path-validation-282018167c22-v7"),
    "retained_failed_v8": Path("/home/qian-qi/.cache/ndu-generation-worker-observed-path-validation-282018167c22-v8"),
    "retained_failed_v9": Path("/home/qian-qi/.cache/ndu-generation-worker-observed-path-validation-282018167c22-v9"),
    "retained_failed_v10": Path("/home/qian-qi/.cache/ndu-generation-worker-observed-path-validation-282018167c22-v10"),
    "retained_failed_v11": Path("/home/qian-qi/.cache/ndu-generation-worker-observed-path-validation-282018167c22-v11"),
    "retained_failed_v12": Path("/home/qian-qi/.cache/ndu-generation-worker-observed-path-validation-282018167c22-v12"),
    "retained_cancelled_v13": Path("/home/qian-qi/.cache/ndu-generation-worker-observed-path-validation-282018167c22-v13"),
    "retained_oom_v14": Path("/home/qian-qi/.cache/ndu-generation-worker-observed-path-validation-282018167c22-v14"),
    "retained_oom_v15": Path("/home/qian-qi/.cache/ndu-generation-worker-observed-path-validation-282018167c22-v15"),
    "retained_v16": Path("/home/qian-qi/.cache/ndu-generation-worker-observed-path-validation-282018167c22-v16"),
    "retained_C01": Path("/home/qian-qi/.cache/ndu-worker-v16-borrow-hostdeps-282018167c22-v1"),
    "retained_remaining33": Path("/home/qian-qi/.cache/ndu-worker-v16-remaining33-282018167c22-v1"),
    "retained_cache_repair": Path("/home/qian-qi/.cache/ndu-worker-v9-cache-isolation-282018167c22-v1"),
    "retained_cli6_v6_short_tmp": Path("/home/qian-qi/.cache/n35c6-282018167c22-v1"),
}
RETAINED_CLI6_SHORT_ROOT = Path("/home/qian-qi/.cache/n35c6-282018167c22-v1")
RETAINED_CLI6_SHORT_IDENTITY = (66306, 47633450, 16832, 1000, 1000)
SHORT_TMP_ROOT = Path("/home/qian-qi/.cache/n35c6-282018167c22-v2")
ACTIVE_ROOTS = {"warm_v6": WARM_ROOT, "new_native35": RUN_ROOT, "cli_short_tmp": SHORT_TMP_ROOT}
SOCKET_RELATIVE = re.compile(
    r"\.tmp[A-Za-z0-9]{6}/(?:agent/fleet/run/aaghu64s7r56mdd2v36p3hkrmcm\.(?:ctl|app)"
    r"|cognitive-authority\.sock)\Z")
COPY_LINK = "checkout_v1/codex-rs/vendor/bubblewrap/LICENSE"
COPY_PIN = {"bytes": 7, "sha256": "400d38e5cfee181230373a8b02d38f50271a5bf62c62410382efddb8e8b19e22"}
NEW_LINK = "dependency_run_v1/cargo_home/git/checkouts/nucleo-425d994cd74b3654/4253de9/matcher/LICENSE"
LICENSE_PIN = {"bytes": 16725, "sha256": "1f256ecad192880510e84ad60474eab7589218784b9a50bc7ceee34c2b91f1d5"}


class FreeObservedCargoDisk(CargoDisk):
    """Reuse the original old-assets walker and its close/error handling."""
    def __init__(self, old_link, old_target, deadline, free_check):
        self.free_check = free_check
        super().__init__(old_link, old_target, deadline)

    def open_dir(self, name, parent=None):
        self.free_check(self.active_deadline, "old_assets_open")
        return super().open_dir(name, parent)

    def lstat(self, name, fd):
        self.free_check(self.active_deadline, "old_assets_lstat")
        return super().lstat(name, fd)


class WorkerDisk:
    aggregate_limit = AGGREGATE_LIMIT

    def __init__(self, old_link, old_target, deadline):
        roots = [*RETAINED_ROOTS.values(), *ACTIVE_ROOTS.values()]
        require(all(a != b and not a.is_relative_to(b) and not b.is_relative_to(a)
                    for i, a in enumerate(roots) for b in roots[i + 1:]),
                "distinct_preserved_and_new_roots")
        self.base = FreeObservedCargoDisk(old_link, old_target, deadline, self.check_free)
        self.assets = self.base.report()["root"]
        self.deadline = deadline
        self.license_identities = {}
        self.retained_metadata = {}
        self.last = None
        self.peak = 0
        self.samples_attempted = self.samples_completed = self.sample_wall_ns = 0
        self.last_completed_ns = self.last_completed_source = None
        self.free_attempted = self.free_accepted = self.free_statvfs_calls = 0
        self.free_statvfs_returns = self.free_lstat_calls = 0
        self.free_last = self.free_root_identity = self.free_first_error = None
        self.free_completed_ns = self.free_minimum_bytes = self.free_max_gap_ns = None
        self.free_wall_ns = 0
        self.headroom = None

    def check_free(self, deadline, source, force=False):
        check_time(deadline)
        require(self.free_first_error is None, "free_space_prior_failure")
        now = time.monotonic_ns()
        if not force and self.free_completed_ns is not None and now - self.free_completed_ns < FREE_INTERVAL_NS:
            return None
        row = {"source": source, "forced": force, "started_ns": now, "finished_ns": None,
               "free_bytes": None, "bavail": None, "frsize": None, "accepted": False, "first_error": None}
        self.free_last = row
        try:
            require(self.free_attempted < FREE_SAMPLE_CAP, "bounded_free_space_samples")
            self.free_attempted += 1
            row["sample"] = self.free_attempted
            if self.free_completed_ns is not None:
                gap = now - self.free_completed_ns
                self.free_max_gap_ns = gap if self.free_max_gap_ns is None else max(gap, self.free_max_gap_ns)
            self.free_lstat_calls += 1
            before = RUN_ROOT.lstat()
            identity = [before.st_dev, before.st_ino, before.st_mode, before.st_uid, before.st_gid]
            require(stat.S_ISDIR(before.st_mode), "free_space_ordinary_root")
            if self.free_root_identity is None:
                self.free_root_identity = identity
            require(identity == self.free_root_identity, "same_free_space_root_identity")
