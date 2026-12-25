"""Original v5 Cargo meter plus one bounded scan of the new owned validation root."""
from hashlib import sha256
from pathlib import Path
import os
import stat
from byte_inputs import require, check_time, stamp, read_file
from cargo_disk import CargoDisk
from worker_inputs import RUN_ROOT, TREE, CACHE

COPY_LINK = "checkout_v1/codex-rs/vendor/bubblewrap/LICENSE"
COPY_PIN = {"bytes": 7, "sha256": "400d38e5cfee181230373a8b02d38f50271a5bf62c62410382efddb8e8b19e22"}
NEW_LINK = "dependency_run_v1/cargo_home/git/checkouts/nucleo-425d994cd74b3654/4253de9/matcher/LICENSE"
LICENSE_PIN = {"bytes": 16725, "sha256": "1f256ecad192880510e84ad60474eab7589218784b9a50bc7ceee34c2b91f1d5"}


class WorkerDisk:
    def __init__(self, old_link, old_target, deadline):
        self.base = CargoDisk(old_link, old_target, deadline)
        self.assets = self.base.report()["root"]
        self.deadline = deadline
        self.new_link_identity = None
        self.last = None
        self.peak = 0

    def sample(self, root, deadline=None, strict=False):
        deadline = self.deadline if deadline is None else deadline
        old_bytes = self.base.sample(root, deadline, strict)
        require(RUN_ROOT.resolve(strict=True) == RUN_ROOT, "canonical_new_owned_root")
        self.last = {"complete": False, "entries": 0, "directories": 0,
                     "new_bytes": 0, "old_assets_bytes": old_bytes, "first_error": None}
        try:
            for directory, dirs, files in os.walk(RUN_ROOT, followlinks=False):
                check_time(deadline)
                self.last["directories"] += 1
                require(self.last["directories"] <= 30000, "new_owned_directory_count")
                require(len(Path(directory).relative_to(RUN_ROOT).parts) <= 64, "new_owned_depth")
                for name in list(dirs):
                    if (Path(directory) / name).is_symlink():
                        dirs.remove(name)
                        files.append(name)
                for name in files:
                    self.last["entries"] += 1
                    require(self.last["entries"] <= 100000, "new_owned_entry_count")
                    path = Path(directory) / name
                    try:
                        st = path.lstat()
                    except FileNotFoundError:
                        if strict:
                            raise
                        continue
                    rel = path.relative_to(RUN_ROOT).as_posix()
                    require(len(os.fsencode(rel)) <= 4096, "new_owned_path_bound")
                    if stat.S_ISLNK(st.st_mode):
                        require(rel in (COPY_LINK, NEW_LINK), "no_other_new_owned_symlink")
                        raw = os.readlink(path).encode("utf-8")
                        if rel == COPY_LINK:
                            require({"bytes": len(raw), "sha256": sha256(raw).hexdigest()} == COPY_PIN and
                                    path.resolve(strict=True).is_relative_to(TREE), "exact_source_license_link")
                        else:
                            require(raw == b"../LICENSE", "exact_generated_nucleo_link")
                            target = path.parent.parent / "LICENSE"
                            if self.new_link_identity is None:
                                pin, _, identity = read_file(target, deadline)
                                require(pin == LICENSE_PIN, "fixed_generated_nucleo_license_bytes")
                                self.new_link_identity = {"link": stamp(st), "target": identity}
                            require(stamp(st) == self.new_link_identity["link"] and
                                    list(stamp(target.lstat())) == self.new_link_identity["target"],
                                    "new_nucleo_link_and_target_unchanged")
                        require(stamp(st) == stamp(path.lstat()), "stable_new_owned_symlink")
                    else:
                        require(stat.S_ISREG(st.st_mode) and st.st_size >= 0, "new_owned_regular_only")
                        if strict:
                            require(stamp(st) == stamp(path.lstat()), "new_closed_file_metadata")
                    self.last["new_bytes"] += st.st_size
                    total = old_bytes + self.last["new_bytes"]
                    self.peak = max(self.peak, total)
                    require(total <= 2 * 1024 ** 3, "aggregate_old_assets_plus_new_root_2GiB")
            self.last["complete"] = True
            return old_bytes + self.last["new_bytes"]
        except BaseException as exc:
            self.last["first_error"] = {"type": type(exc).__name__, "message": str(exc)}
            raise

    def __call__(self, root):
        return self.sample(root)

    def report(self):
        return {"schema": "ndu.worker.aggregate-disk-meter.v1", "sampled_not_atomic": True,
                "old": self.base.report(), "new_root": str(RUN_ROOT),
                "peak_sum_bytes": self.peak, "last": self.last,
                "new_license_identity": self.new_link_identity}
