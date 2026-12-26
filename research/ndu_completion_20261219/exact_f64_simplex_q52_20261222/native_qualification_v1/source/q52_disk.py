"""Original bounded WorkerDisk walk, narrowed to the new standalone Q52 root."""
from hashlib import sha256
from pathlib import Path
import json
import os
import stat
import time
from byte_inputs import ROOT, require, check_time, stamp, read_file

GIB = 1024 ** 3
AGGREGATE_LIMIT = 256 * 1024 ** 2
NEW_ROOT_LIMIT = 256 * 1024 ** 2
MINIMUM_FREE = 512 * 1024 ** 2
RETAINED_ROOTS = {}
ACTIVE_ROOTS = {"q52": ROOT}


class WorkerDisk:
    aggregate_limit = AGGREGATE_LIMIT
    minimum_free = MINIMUM_FREE

    def __init__(self, deadline):
        self.assets, self.deadline = str(ROOT), deadline
        self.license_identities, self.retained_metadata = {}, {}
        self.last = None
        self.peak = 0
        self.samples_attempted = self.samples_completed = self.sample_wall_ns = 0
        self.last_completed_ns = self.last_completed_source = None
        self.free_attempted = 0
        self.free_last = None

    def scan(self, root, label, deadline, strict, prefix_bytes, active_prefix=0):
        require(root.resolve(strict=True) == root, "canonical_owned_root")
        row = {"root": str(root), "strict": strict, "complete": False, "entries": 0,
               "directories": 0, "bytes": 0, "vanished": 0, "first_error": None,
               "metadata_sha256": None, "active_feature_sockets": []}
        self.last["roots"][label] = row
        digest = sha256()
        root_before = root.lstat()
        require(stat.S_ISDIR(root_before.st_mode), "ordinary_owned_root")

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
                row["directories"] += 1
                require(row["directories"] <= 256, "owned_directory_count")
                directory = Path(directory)
                relative_directory = directory.relative_to(root).as_posix()
                require(len(directory.relative_to(root).parts) <= 16 and
                        directory.resolve(strict=False) == directory, "owned_depth_and_directory")
                try:
                    before = directory.lstat()
                except FileNotFoundError:
                    if strict:
                        raise
                    row["vanished"] += 1
                    continue
                require(stat.S_ISDIR(before.st_mode), "owned_ordinary_directory")
                add_identity(relative_directory + "/", before)
                for name in list(dirs):
                    if (directory / name).is_symlink():
                        dirs.remove(name)
                        files.append(name)
                dirs.sort()
                for name in sorted(files):
                    check_time(deadline)
                    row["entries"] += 1
                    require(row["entries"] <= 1024, "owned_entry_count")
                    path = directory / name
                    try:
                        st = path.lstat()
                    except FileNotFoundError:
                        if strict:
                            raise
                        row["vanished"] += 1
                        continue
                    relative = path.relative_to(root).as_posix()
                    require(len(os.fsencode(relative)) <= 4096, "owned_path_bound")
                    require(stat.S_ISREG(st.st_mode) and st.st_nlink == 1
                            and st.st_size >= 0 and path.resolve(strict=False) == path,
                            "Q52_owned_regular_single_link")
                    if strict:
                        require(stamp(st) == stamp(path.lstat()), "closed_file_metadata")
                    add_identity(relative, st)
                    row["bytes"] += st.st_size
                    if label in ACTIVE_ROOTS:
                        require(active_prefix + row["bytes"] <= NEW_ROOT_LIMIT,
                                "isolated_root_256MiB")
                    total = prefix_bytes + row["bytes"]
                    self.peak = max(self.peak, total)
                    require(total <= AGGREGATE_LIMIT, "isolated_aggregate_256MiB")
                if strict:
                    require(stamp(before) == stamp(directory.lstat()), "closed_directory_metadata")
            if strict:
                require(stamp(root_before) == stamp(root.lstat()), "closed_root_metadata")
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


    def check_free(self, deadline, where, force=False):
        check_time(deadline)
        now = time.monotonic_ns()
        if not force and self.free_last and now-self.free_last["at_ns"] < 1000000000:
            return
        require(self.free_attempted < 360, "bounded_free_space_observations")
        self.free_attempted += 1
        current = os.statvfs(ROOT)
        free = current.f_bavail * current.f_frsize
        self.free_last = {"at_ns": now, "where": where, "bytes_available": free}
        require(free >= MINIMUM_FREE, "actual_free_space_floor")

    def sample(self, root, deadline=None, strict=False):
        deadline = self.deadline if deadline is None else deadline
        require(Path(root) == ROOT and self.samples_attempted < 50,
                "fixed_new_root_sample_bound")
        self.samples_attempted += 1
        started = time.monotonic_ns()
        self.last = {"complete": False, "roots": {}, "first_error": None,
            "sample": self.samples_attempted, "started_ns": started, "completed_ns": None}
        try:
            total = self.scan(ROOT, "q52", deadline, strict, 0)
            check_time(deadline)
            completed = time.monotonic_ns()
            self.last.update(complete=True, aggregate_bytes=total, completed_ns=completed)
            self.last_completed_ns = completed
            self.last_completed_source = {"root": str(ROOT), "complete": True,
                "completed_ns": completed, "sample": self.samples_attempted,
                "aggregate_bytes": total, "scope": "new root only; sampled, not atomic"}
            self.samples_completed += 1
            return total
        except BaseException as exc:
            self.last["first_error"] = {"type": type(exc).__name__, "message": str(exc)}
            raise
        finally:
            self.sample_wall_ns += time.monotonic_ns()-started

    def report(self):
        return {"schema": "hepta.q52-native.isolated-disk.v1", "root": str(ROOT),
            "samples_attempted": self.samples_attempted,
            "samples_completed": self.samples_completed, "sample_wall_ns": self.sample_wall_ns,
            "peak_sum_bytes": self.peak, "last": self.last,
            "license_identities": self.license_identities, "last_free": self.free_last,
            "free_attempted": self.free_attempted, "sampled_not_atomic": True,
            "active_limit_bytes": NEW_ROOT_LIMIT, "aggregate_limit_bytes": AGGREGATE_LIMIT,
            "not_a_whole_host_scan": True}
