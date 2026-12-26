"""Same caps over twenty-five roots, including the short owned CLI socket namespace."""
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
    "retained_cli6_v7_short_tmp": Path("/home/qian-qi/.cache/n35c6-282018167c22-v2"),
    "retained_cli6_v8_short_tmp": Path("/home/qian-qi/.cache/n35c6-282018167c22-v3"),
}
RETAINED_CLI6_SHORT_ROOT = Path("/home/qian-qi/.cache/n35c6-282018167c22-v1")
RETAINED_CLI6_SHORT_IDENTITY = (66306, 47633450, 16832, 1000, 1000)
RETAINED_CLI7_SHORT_ROOT = Path("/home/qian-qi/.cache/n35c6-282018167c22-v2")
RETAINED_CLI7_SHORT_IDENTITY = (66306, 47710550, 16832, 1000, 1000)
RETAINED_CLI8_SHORT_ROOT = Path("/home/qian-qi/.cache/n35c6-282018167c22-v3")
RETAINED_CLI8_SHORT_IDENTITY = (66306, 47710218, 16832, 1000, 1000)
SHORT_TMP_ROOT = Path("/home/qian-qi/.cache/n35c6-282018167c22-v4")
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
            self.free_statvfs_calls += 1
            usage = os.statvfs(RUN_ROOT)
            self.free_statvfs_returns += 1
            self.free_lstat_calls += 1
            after = RUN_ROOT.lstat()
            require([after.st_dev, after.st_ino, after.st_mode, after.st_uid, after.st_gid] == identity,
                    "stable_free_space_root_identity")
            require(type(usage.f_frsize) is int and 0 < usage.f_frsize <= 2 ** 30 and
                    type(usage.f_bavail) is int and 0 <= usage.f_bavail <= usage.f_blocks < 2 ** 63,
                    "finite_usable_free_fields")
            available = usage.f_bavail * usage.f_frsize
            row.update(free_bytes=available, bavail=usage.f_bavail, frsize=usage.f_frsize,
                       root_identity=identity)
            self.free_minimum_bytes = available if self.free_minimum_bytes is None else min(
                available, self.free_minimum_bytes)
            require(available >= FREE_RESERVE, "sampled_usable_free_below_2GiB")
            check_time(deadline)
            self.free_accepted += 1
            row["accepted"] = True
        except BaseException as exc:
            row["first_error"] = {"type": type(exc).__name__, "message": str(exc)}
            self.free_first_error = self.free_first_error or row["first_error"]
            raise
        finally:
            row["finished_ns"] = time.monotonic_ns()
            self.free_wall_ns += row["finished_ns"] - now
            if row["accepted"]:
                self.free_completed_ns = row["finished_ns"]
        return dict(row)

    def admit_headroom(self, deadline):
        sample = self.last_completed_source
        require(self.headroom is None and self.samples_completed > 0 and
                self.samples_completed == self.samples_attempted and self.last["complete"] is True and
                sample["sample"] == self.samples_attempted and
                sample["completed_ns"] == self.last_completed_ns and
                all(self.last["roots"][label]["strict"] is True for label in ACTIVE_ROOTS),
                "headroom_uses_this_H_latest_complete_strict_scan")
        active = sample["active_build_bytes"]
        require(type(active) is int and 0 <= active <= NEW_ROOT_LIMIT, "bounded_observed_active_bytes")
        gap = NEW_ROOT_LIMIT - active
        self.headroom = {"admitted": False, "complete_sample": dict(sample), "active_bytes_A": active,
            "active_limit_L": NEW_ROOT_LIMIT, "remaining_G": gap, "reserve_bytes": FREE_RESERVE,
            "required_free_bytes": gap + FREE_RESERVE, "free_observation": None}
        observed = self.check_free(deadline, "admission_after_complete_scan", force=True)
        self.headroom["free_observation"] = observed
        require(observed["free_bytes"] >= gap + FREE_RESERVE, "remaining_active_growth_plus_2GiB")
        self.headroom["admitted"] = True
        return dict(self.headroom)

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
        require(root.resolve(strict=True) == root, "canonical_owned_root")
        row = {"root": str(root), "strict": strict, "complete": False, "entries": 0,
               "directories": 0, "bytes": 0, "vanished": 0, "first_error": None,
               "metadata_sha256": None, "observed_owned_sockets": []}
        self.last["roots"][label] = row
        digest = sha256()
        root_before = root.lstat()
        require(stat.S_ISDIR(root_before.st_mode), "ordinary_owned_root")
        if label == "retained_cli6_v6_short_tmp":
            row["retained_original_identity"] = list(RETAINED_CLI6_SHORT_IDENTITY)
            require(root == RETAINED_CLI6_SHORT_ROOT and strict and
                    (root_before.st_dev, root_before.st_ino, root_before.st_mode,
                     root_before.st_uid, root_before.st_gid) == RETAINED_CLI6_SHORT_IDENTITY,
                    "same_original_cli6_v6_short_root_identity")
        if label == "retained_cli6_v7_short_tmp":
            row["retained_original_identity"] = list(RETAINED_CLI7_SHORT_IDENTITY)
            require(root == RETAINED_CLI7_SHORT_ROOT and strict and
                    (root_before.st_dev, root_before.st_ino, root_before.st_mode,
                     root_before.st_uid, root_before.st_gid) == RETAINED_CLI7_SHORT_IDENTITY,
                    "same_original_cli6_v7_short_root_identity")
        if label == "retained_cli6_v8_short_tmp":
            row["retained_original_identity"] = list(RETAINED_CLI8_SHORT_IDENTITY)
            require(root == RETAINED_CLI8_SHORT_ROOT and strict and
                    (root_before.st_dev, root_before.st_ino, root_before.st_mode,
                     root_before.st_uid, root_before.st_gid) == RETAINED_CLI8_SHORT_IDENTITY,
                    "same_original_cli6_v8_short_root_identity")

        def add_identity(relative, st):
            encoded = json.dumps([relative, list(stamp(st))],
                                 ensure_ascii=True, separators=(",", ":")).encode()
            digest.update(encoded + b"\n")

        def walk_error(exc):
            if not strict and isinstance(exc, FileNotFoundError):
                row["vanished"] += 1
            else:
                raise exc

        try:
            for directory, dirs, files in os.walk(root, followlinks=False, onerror=walk_error):
                check_time(deadline)
                self.check_free(deadline, "complete_scan_directory")
                row["directories"] += 1
                require(row["directories"] <= 30000, "owned_directory_count")
                directory = Path(directory)
                relative_directory = directory.relative_to(root).as_posix()
                require(len(directory.relative_to(root).parts) <= 64 and
                        directory.resolve(strict=False) == directory, "owned_depth_and_directory")
                try:
                    before = directory.lstat()
                except FileNotFoundError:
                    if strict:
                        raise
                    row["vanished"] += 1
                    continue
                require(stat.S_ISDIR(before.st_mode), "owned_ordinary_directory")
                if label in ACTIVE_ROOTS:
                    require(before.st_dev == self.free_root_identity[0], "active_same_free_filesystem")
                add_identity(relative_directory + "/", before)
                for name in list(dirs):
                    if (directory / name).is_symlink():
                        dirs.remove(name)
                        files.append(name)
                dirs.sort()
                for name in sorted(files):
                    check_time(deadline)
                    self.check_free(deadline, "complete_scan_entry")
                    row["entries"] += 1
                    require(row["entries"] <= 100000, "owned_entry_count")
                    path = directory / name
                    try:
                        st = path.lstat()
                    except FileNotFoundError:
                        if strict:
                            raise
                        row["vanished"] += 1
                        continue
                    if label in ACTIVE_ROOTS:
                        require(st.st_dev == self.free_root_identity[0], "active_entry_same_free_filesystem")
                    relative = path.relative_to(root).as_posix()
                    require(len(os.fsencode(relative)) <= 4096, "owned_path_bound")
                    if stat.S_ISLNK(st.st_mode):
                        self.license_link(path, relative, root, label, st, deadline)
                    elif stat.S_ISSOCK(st.st_mode):
                        require(not strict and label == "cli_short_tmp" and
                                root == SHORT_TMP_ROOT and SOCKET_RELATIVE.fullmatch(relative) is not None and
                                st.st_uid == os.getuid() == os.geteuid() == 1000 and st.st_nlink == 1 and
                                st.st_size == 0 and path.resolve(strict=False) == path and
                                len(row["observed_owned_sockets"]) < 3,
                                "only_three_exact_live_CLI_sockets_in_owned_short_namespace")
                        row["observed_owned_sockets"].append(
                            {"relative": relative, "metadata": list(stamp(st)), "bytes_counted": st.st_size})
                    else:
                        require(stat.S_ISREG(st.st_mode) and st.st_size >= 0 and
                                path.resolve(strict=False) == path, "owned_regular_only")
                        if strict:
                            require(stamp(st) == stamp(path.lstat()), "closed_file_metadata")
                    add_identity(relative, st)
                    row["bytes"] += st.st_size
                    if label in ACTIVE_ROOTS:
                        require(active_prefix + row["bytes"] <= NEW_ROOT_LIMIT,
                                "warm_v6_plus_new_native35_and_short_tmp_12GiB")
                    total = prefix_bytes + row["bytes"]
                    self.peak = max(self.peak, total)
                    require(total <= AGGREGATE_LIMIT, "all_twenty_five_roots_20GiB")
                if strict:
                    require(stamp(before) == stamp(directory.lstat()), "closed_directory_metadata")
            if strict:
                require(stamp(root_before) == stamp(root.lstat()), "closed_root_metadata")
            if label == "retained_cli6_v6_short_tmp":
                require(row["entries"] == row["bytes"] == 0 and row["directories"] == 1,
                        "retained_cli6_v6_short_root_still_completely_empty")
            if label == "retained_cli6_v7_short_tmp":
                require(row["entries"] == row["bytes"] == 0 and row["directories"] == 1,
                        "retained_cli6_v7_short_root_still_completely_empty")
            if label == "retained_cli6_v8_short_tmp":
                require(row["entries"] == row["bytes"] == 0 and row["directories"] == 1,
                        "retained_cli6_v8_short_root_still_completely_empty")
            row["metadata_sha256"] = digest.hexdigest()
            if label in RETAINED_ROOTS:
                identity = {"bytes": row["bytes"], "entries": row["entries"],
                            "directories": row["directories"],
                            "metadata_sha256": row["metadata_sha256"]}
                if label not in self.retained_metadata:
                    self.retained_metadata[label] = identity
                if identity != self.retained_metadata[label]:
                    original = self.retained_metadata[label]
                    row["retained_identity_delta"] = {
                        k: identity[k] - original[k] for k in ("bytes", "entries", "directories")}
                    row["retained_identity_delta"].update(before_sha256=original["metadata_sha256"],
                        after_sha256=identity["metadata_sha256"], exact_changed_paths=None)
                require(identity == self.retained_metadata[label], "retained_failed_root_unchanged")
            row["complete"] = True
            return row["bytes"]
        except BaseException as exc:
            row["first_error"] = {"type": type(exc).__name__, "message": str(exc)}
            raise

    def sample(self, root, deadline=None, strict=False):
        deadline = self.deadline if deadline is None else deadline
        require(Path(root) == Path(self.assets) and self.samples_attempted < 600,
                "same_twenty_five_root_meter_sample_cap")
        self.samples_attempted += 1
        started = time.monotonic_ns()
        self.last = {"complete": False, "roots": {}, "old_assets_bytes": None,
                     "aggregate_bytes": None, "active_build_bytes": None, "first_error": None,
                     "sample": self.samples_attempted, "started_ns": started,
                     "completed_ns": None, "finished_ns": None, "wall_ns": None,
                     "deadline": deadline}
        try:
            self.check_free(deadline, "complete_scan_begin")
            old = self.base.sample(root, deadline, strict)
            self.last["old_assets_bytes"] = old
            total = old
            for label, retained in RETAINED_ROOTS.items():
                total += self.scan(retained, label, deadline, True, total)
            active = 0
            for label, generated in ACTIVE_ROOTS.items():
                size = self.scan(generated, label, deadline, strict, total, active)
                active += size
                total += size
            check_time(deadline)
            self.check_free(deadline, "complete_scan_end")
            completed = time.monotonic_ns()
            self.last.update(aggregate_bytes=total, active_build_bytes=active,
                             complete=True, completed_ns=completed)
            self.samples_completed += 1
            self.last_completed_ns = completed
            self.last_completed_source = {"root": str(root), "complete": True,
                "sample": self.samples_attempted, "started_ns": started,
                "completed_ns": completed, "aggregate_bytes": total, "active_build_bytes": active,
                "old_assets_bytes": old, "twenty_five_roots": [str(root),
                    *(str(v) for v in RETAINED_ROOTS.values()),
                    *(str(v) for v in ACTIVE_ROOTS.values())],
                "scope": "complete twenty_five-root observation, sampled not atomic"}
            return self.last["aggregate_bytes"]
        except BaseException as exc:
            self.last["first_error"] = {"type": type(exc).__name__, "message": str(exc)}
            raise
        finally:
            self.last["finished_ns"] = time.monotonic_ns()
            self.last["wall_ns"] = self.last["finished_ns"] - started
            self.sample_wall_ns += self.last["wall_ns"]

    def __call__(self, root):
        return self.sample(root)

    def report(self):
        return {"schema": "hepta.native35.aggregate-disk-meter.v5", "sampled_not_atomic": True,
                "regular_sizes_counted_by_path": True, "old_assets_limit_bytes": 2 * GIB,
                "active_v6_plus_new_native35_and_short_tmp_limit_bytes": NEW_ROOT_LIMIT, "aggregate_limit_bytes": AGGREGATE_LIMIT,
                "headroom_admission": self.headroom,
                "free_space_sampling": {"root": str(RUN_ROOT), "root_identity": self.free_root_identity,
                    "usable_free_definition": "statvfs.f_bavail * statvfs.f_frsize",
                    "reserve_bytes": FREE_RESERVE, "interval_ns": FREE_INTERVAL_NS,
                    "attempt_cap": FREE_SAMPLE_CAP, "attempted": self.free_attempted,
                    "accepted": self.free_accepted, "statvfs_calls": self.free_statvfs_calls,
                    "statvfs_returns": self.free_statvfs_returns, "lstat_calls": self.free_lstat_calls,
                    "wall_ns": self.free_wall_ns, "maximum_completion_to_start_gap_ns": self.free_max_gap_ns,
                    "minimum_observed_free_bytes": self.free_minimum_bytes, "last": self.free_last,
                    "first_error": self.free_first_error,
                    "scheduled_sampling_not_realtime_or_exclusive_reservation": True,
                    "external_writers_and_filesystem_metadata_growth_not_bounded": True},
                "old": self.base.report(), "retained_roots": {k: str(v) for k, v in RETAINED_ROOTS.items()},
                "active_roots": {k: str(v) for k, v in ACTIVE_ROOTS.items()},
                "retained_metadata": self.retained_metadata,
                "peak_sum_bytes": self.peak, "last": self.last,
                "samples_attempted": self.samples_attempted, "samples_completed": self.samples_completed,
                "sample_wall_ns": self.sample_wall_ns, "last_completed_ns": self.last_completed_ns,
                "last_completed_source": self.last_completed_source,
                "active_license_identities": {k: self.license_identities.get(k) for k in ACTIVE_ROOTS},
                "retained_license_identities": {k: self.license_identities.get(k) for k in RETAINED_ROOTS}}
