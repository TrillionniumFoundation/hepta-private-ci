"""Seventeen complete roots; repaired current baselines, same active and aggregate byte caps."""
from hashlib import sha256
from pathlib import Path
import json
import os
import stat
import time
from byte_inputs import require, check_time, stamp, read_file
from cargo_disk import CargoDisk
from worker_inputs import RUN_ROOT, WARM_ROOT

GIB = 1024 ** 3
AGGREGATE_LIMIT = 20 * GIB
NEW_ROOT_LIMIT = 12 * GIB
MINIMUM_FREE = 12 * GIB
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
    "retained_cache_repair": Path("/home/qian-qi/.cache/ndu-worker-v9-cache-isolation-282018167c22-v1"),
}
ACTIVE_ROOTS = {"warm_v6": WARM_ROOT, "new_v15": RUN_ROOT}
COPY_LINK = "checkout_v1/codex-rs/vendor/bubblewrap/LICENSE"
COPY_PIN = {"bytes": 7, "sha256": "400d38e5cfee181230373a8b02d38f50271a5bf62c62410382efddb8e8b19e22"}
NEW_LINK = "dependency_run_v1/cargo_home/git/checkouts/nucleo-425d994cd74b3654/4253de9/matcher/LICENSE"
LICENSE_PIN = {"bytes": 16725, "sha256": "1f256ecad192880510e84ad60474eab7589218784b9a50bc7ceee34c2b91f1d5"}


class WorkerDisk:
    aggregate_limit = AGGREGATE_LIMIT
    minimum_free = MINIMUM_FREE

    def __init__(self, old_link, old_target, deadline):
        roots = [*RETAINED_ROOTS.values(), *ACTIVE_ROOTS.values()]
        require(all(a != b and not a.is_relative_to(b) and not b.is_relative_to(a)
                    for i, a in enumerate(roots) for b in roots[i + 1:]),
                "distinct_preserved_and_new_roots")
        self.base = CargoDisk(old_link, old_target, deadline)
        self.assets = self.base.report()["root"]
        self.deadline = deadline
        self.license_identities = {}
        self.retained_metadata = {}
        self.last = None
        self.peak = 0
        self.samples_attempted = self.samples_completed = self.sample_wall_ns = 0
        self.last_completed_ns = self.last_completed_source = None

    def license_link(self, path, relative, root, label, st, deadline):
        require(relative in (COPY_LINK, NEW_LINK), "no_other_owned_symlink")
        raw = os.readlink(path).encode("utf-8")
        if relative == COPY_LINK:
            require({"bytes": len(raw), "sha256": sha256(raw).hexdigest()} == COPY_PIN and
                    path.resolve(strict=True).is_relative_to(root / "checkout_v1"),
                    "exact_source_license_link")
        else:
            require(raw == b"../LICENSE", "exact_generated_nucleo_link")
            target = path.parent.parent / "LICENSE"
            if label not in self.license_identities:
                pin, _, identity = read_file(target, deadline, LICENSE_PIN["bytes"])
                require(pin == LICENSE_PIN, "fixed_generated_nucleo_license_bytes")
                self.license_identities[label] = {"link": stamp(st), "target": identity}
            expected = self.license_identities[label]
            require(stamp(st) == expected["link"] and
                    list(stamp(target.lstat())) == expected["target"],
                    "owned_nucleo_link_and_target_unchanged")
        require(stamp(st) == stamp(path.lstat()), "stable_owned_symlink")

    def scan(self, root, label, deadline, strict, prefix_bytes, active_prefix=0):
