"""Original command Owner, one real Agentd lib artifact, inventory and eight exact cases."""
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
    "neuron_runtime::task::tests::neuron_owner_config_default_disabled_and_explicit_identity_is_exact",
    "neuron_runtime::task::tests::neuron_owner_config_rejects_duplicate_and_out_of_range_queue",
    "neuron_runtime::task::tests::neuron_owner_installed_tick_crosses_final_use_control_runtime_and_witness",
    "neuron_runtime::task::tests::neuron_owner_readiness_shape_and_fleet_drain_reject_before_model",
    "neuron_runtime::task::tests::neuron_owner_invalid_final_use_reaches_original_rejection_without_a_tick",
    "neuron_runtime::task::tests::neuron_owner_pending_witness_reconciles_exact_input_without_second_dispatch",
    "neuron_runtime::task::tests::neuron_owner_post_execution_drain_keeps_the_completed_fact_and_blocks_next",
    "neuron_runtime::task::tests::neuron_owner_full_queue_has_no_hidden_retry_and_shutdown_joins",
)
OBSERVED = {"compile": "not_run", "listing": "not_run", "artifact": None,
    "actual_list_names": [], "cases": [{"name": n, "status": "not_run",
    "passed": False, "first_error": None} for n in NAMES]}
GIB = 1024 ** 3
FREE_RESERVE, FREE_INTERVAL_NS, FREE_SAMPLE_CAP = 2 * GIB, 1000000000, 4096


class Meter:
    aggregate_limit = 12 * GIB
    last_completed_ns = None
    last_completed_source = None

    def __init__(self, output):
        self.assets = Path(output)
        self.samples, self.licenses = [], {}
        self.free_attempted = self.free_accepted = self.free_statvfs_calls = 0
        self.free_statvfs_returns = self.free_lstat_calls = 0
        self.free_last = self.free_root_identity = self.free_first_error = None
        self.free_completed_ns = self.free_minimum_bytes = self.free_max_gap_ns = None
        self.free_wall_ns = 0
        self.headroom = None

    def check_free(self, deadline, source, force=False):
        bio.check_time(deadline)
        bio.require(self.free_first_error is None, "free_space_prior_failure")
        now = time.monotonic_ns()
        if not force and self.free_completed_ns is not None and now - self.free_completed_ns < FREE_INTERVAL_NS:
            return None
        row = {"source": source, "forced": force, "started_ns": now, "finished_ns": None,
               "free_bytes": None, "bavail": None, "frsize": None, "accepted": False, "first_error": None}
        self.free_last = row
        try:
            bio.require(self.free_attempted < FREE_SAMPLE_CAP, "bounded_free_space_samples")
            self.free_attempted += 1
            row["sample"] = self.free_attempted
            if self.free_completed_ns is not None:
                gap = now - self.free_completed_ns
                self.free_max_gap_ns = gap if self.free_max_gap_ns is None else max(gap, self.free_max_gap_ns)
            self.free_lstat_calls += 1
            before = self.assets.lstat()
            identity = [before.st_dev, before.st_ino, before.st_mode, before.st_uid, before.st_gid]
            bio.require(stat.S_ISDIR(before.st_mode), "free_space_ordinary_root")
            if self.free_root_identity is None:
                self.free_root_identity = identity
            bio.require(identity == self.free_root_identity, "same_free_space_root_identity")
            self.free_statvfs_calls += 1
            usage = os.statvfs(self.assets)
            self.free_statvfs_returns += 1
            self.free_lstat_calls += 1
            after = self.assets.lstat()
            bio.require([after.st_dev, after.st_ino, after.st_mode, after.st_uid, after.st_gid] == identity,
                    "stable_free_space_root_identity")
            bio.require(type(usage.f_frsize) is int and 0 < usage.f_frsize <= 2 ** 30 and
                    type(usage.f_bavail) is int and 0 <= usage.f_bavail <= usage.f_blocks < 2 ** 63,
                    "finite_usable_free_fields")
            available = usage.f_bavail * usage.f_frsize
            row.update(free_bytes=available, bavail=usage.f_bavail, frsize=usage.f_frsize,
                       root_identity=identity)
            self.free_minimum_bytes = available if self.free_minimum_bytes is None else min(
