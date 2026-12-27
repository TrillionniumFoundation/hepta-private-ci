"""Original bounded WorkerDisk walk, restricted to this new isolated qualification root."""
from hashlib import sha256
from pathlib import Path
import json
import os
import stat
import time
from byte_inputs import ROOT, require, check_time, stamp, read_file

GIB = 1024 ** 3
AGGREGATE_LIMIT = 20 * GIB
NEW_ROOT_LIMIT = 12 * GIB
MINIMUM_FREE = 12 * GIB
RETAINED_ROOTS = {}
ACTIVE_ROOTS = {"minilm": ROOT}
COPY_LINK = "checkout_v1/codex-rs/vendor/bubblewrap/LICENSE"
COPY_PIN = {"bytes": 7, "sha256": "400d38e5cfee181230373a8b02d38f50271a5bf62c62410382efddb8e8b19e22"}
NEW_LINK = "cargo_home/git/checkouts/nucleo-425d994cd74b3654/4253de9/matcher/LICENSE"
LICENSE_PIN = {"bytes": 16725, "sha256": "1f256ecad192880510e84ad60474eab7589218784b9a50bc7ceee34c2b91f1d5"}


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
               "metadata_sha256": None, "active_feature_sockets": [], "cleanup_errors": [],
               "walk_api": {"directory_open_attempts": 0, "directory_opens": 0,
                   "directory_close_attempts": 0, "directory_closes": 0,
                   "directory_fds_live": 0, "directory_fds_peak": 0,
                   "scandir_attempts": 0, "scandir_opens": 0, "scandir_closes": 0,
                   "next_attempts": 0, "names_observed": 0, "nofollow_stats": 0,
                   "fstats": 0, "directory_identity_revisits": 0,
                   "counts_are_API_observations_not_physical_IO": True}}
        self.last["roots"][label] = row
        digest = sha256()
        root_before = root.lstat()
        require(stat.S_ISDIR(root_before.st_mode), "ordinary_owned_root")
        api = row["walk_api"]
        directory_identities = set()
        flags = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW | os.O_CLOEXEC

        def add_identity(relative, st):
            encoded = json.dumps([relative, list(stamp(st))],
                                 ensure_ascii=True, separators=(",", ":")).encode()
            digest.update(encoded + b"\n")

        def same_directory(a, b):
            return (stat.S_ISDIR(a.st_mode) and stat.S_ISDIR(b.st_mode) and
                    (a.st_dev, a.st_ino) == (b.st_dev, b.st_ino))

        def named_stat(parent_fd, name):
            check_time(deadline)
            api["nofollow_stats"] += 1
            return os.stat(name, dir_fd=parent_fd, follow_symlinks=False)

        def descriptor_stat(fd):
            check_time(deadline)
            api["fstats"] += 1
            return os.fstat(fd)

        def open_directory(parent_fd, name):
            check_time(deadline)
            require(api["directory_fds_live"] < 66, "owned_directory_fd_bound")
            api["directory_open_attempts"] += 1
            fd = os.open(name, flags, dir_fd=parent_fd)
            api["directory_opens"] += 1
            api["directory_fds_live"] += 1
            api["directory_fds_peak"] = max(api["directory_fds_peak"],
                                             api["directory_fds_live"])
            return fd

        def close_directory(fd, primary):
            api["directory_close_attempts"] += 1
            try:
                os.close(fd)
                api["directory_closes"] += 1
                api["directory_fds_live"] -= 1
            except BaseException as exc:
                row["cleanup_errors"].append(
                    {"where": "directory_close", "type": type(exc).__name__,
                     "message": str(exc)})
                if primary is None:
                    raise

        def collect_names(fd):
            check_time(deadline)
            api["scandir_attempts"] += 1
            iterator = os.scandir(fd)
            api["scandir_opens"] += 1
            primary = None
            dirs, files = [], []
            try:
                while True:
                    check_time(deadline)
                    api["next_attempts"] += 1
                    require(api["next_attempts"] <= 160000, "owned_scandir_next_bound")
                    try:
                        entry = next(iterator)
                    except StopIteration:
                        break
                    api["names_observed"] += 1
                    require(api["names_observed"] <= 130000,
                            "owned_directory_and_file_name_bound")
                    name = entry.name
                    require(type(name) is str and name not in ("", ".", "..") and
                            "/" not in name and "\x00" not in name, "ordinary_entry_name")
                    # Symlink directories are files here; they receive the original
                    # exact license-link checks and are never opened as directories.
                    (dirs if entry.is_dir(follow_symlinks=False) else files).append(name)
                dirs.sort()
                files.sort()
                return dirs, files
            except BaseException as exc:
                primary = exc
                raise
            finally:
                try:
                    iterator.close()
                    api["scandir_closes"] += 1
                except BaseException as exc:
                    row["cleanup_errors"].append(
                        {"where": "scandir_close", "type": type(exc).__name__,
                         "message": str(exc)})
                    if primary is None:
                        raise

        def walk(parent_fd, name, relative_directory, depth):
            check_time(deadline)
            require(depth <= 64, "owned_depth_and_directory")
            try:
                named_before = named_stat(parent_fd, name)
                require(stat.S_ISDIR(named_before.st_mode), "owned_ordinary_directory")
                fd = open_directory(parent_fd, name)
            except FileNotFoundError:
                if strict:
                    raise
                row["vanished"] += 1
                return
            primary = None
            try:
                before = descriptor_stat(fd)
                require(same_directory(named_before, before), "opened_owned_directory")
                if strict:
                    require(stamp(named_before) == stamp(before), "opened_directory_metadata")
                row["directories"] += 1
                require(row["directories"] <= 30000, "owned_directory_count")
                identity = (before.st_dev, before.st_ino)
                if identity in directory_identities:
                    api["directory_identity_revisits"] += 1
                directory_identities.add(identity)
                # Every named directory is counted and traversed. Inode identity is
                # never used to deduplicate bytes or skip an alias.
                add_identity(relative_directory + "/", before)
                dirs, files = collect_names(fd)
                for name_here in files:
                    check_time(deadline)
                    row["entries"] += 1
                    require(row["entries"] <= 100000, "owned_entry_count")
                    try:
                        st = named_stat(fd, name_here)
                    except FileNotFoundError:
                        if strict:
                            raise
                        row["vanished"] += 1
                        continue
                    relative = (name_here if relative_directory == "." else
                                relative_directory + "/" + name_here)
                    require(len(os.fsencode(relative)) <= 4096, "owned_path_bound")
                    if stat.S_ISLNK(st.st_mode):
                        path = root / relative
                        self.license_link(path, relative, root, label, st, deadline)
                        require(stamp(named_stat(fd, name_here)) == stamp(st),
                                "anchored_owned_symlink")
                    elif stat.S_ISSOCK(st.st_mode):
                        path = root / relative
                        parts = path.relative_to(ROOT).parts
                        require(not strict and label == "minilm" and len(parts) == 4
                            and parts[:2] == ("integration_run_v1", "tmp")
                            and parts[2].startswith(".tmp") and 4 < len(parts[2]) <= 64
                            and all(c.isascii() and c.isalnum() for c in parts[2][4:])
                            and parts[3] == "feature.sock" and st.st_size == 0
                            and st.st_nlink == 1 and stat.S_IMODE(st.st_mode) == 0o600
                            and st.st_uid == os.getuid(), "only_live_original_feature_socket")
                        parent = descriptor_stat(fd)
                        require(stat.S_ISDIR(parent.st_mode)
                            and stat.S_IMODE(parent.st_mode) == 0o700
                            and parent.st_uid == os.getuid()
                            and path.parent.resolve(strict=True) == path.parent
                            and same_directory(parent, path.parent.lstat()),
                            "original_feature_socket_private_parent")
                        row["active_feature_sockets"].append(relative)
                        require(len(row["active_feature_sockets"]) <= 1,
                                "one_sequential_original_feature_service")
                    else:
                        require(stat.S_ISREG(st.st_mode) and st.st_size >= 0,
                                "owned_regular_only")
                        if strict:
                            require(stamp(st) == stamp(named_stat(fd, name_here)),
                                    "closed_file_metadata")
                    add_identity(relative, st)
                    row["bytes"] += st.st_size
                    if label in ACTIVE_ROOTS:
                        require(active_prefix + row["bytes"] <= NEW_ROOT_LIMIT,
                                "isolated_root_12GiB")
                    total = prefix_bytes + row["bytes"]
                    self.peak = max(self.peak, total)
                    require(total <= AGGREGATE_LIMIT, "isolated_aggregate_20GiB")
                for child in dirs:
                    child_relative = (child if relative_directory == "." else
                                      relative_directory + "/" + child)
                    walk(fd, child, child_relative, depth + 1)
                after_fd = descriptor_stat(fd)
                require(same_directory(before, after_fd), "held_owned_directory_identity")
                try:
                    after_name = named_stat(parent_fd, name)
                except FileNotFoundError:
                    if strict:
                        raise
                    # The already-counted prefix remains charged. This is a live
                    # sampled walk, never an atomic or exclusive tree snapshot.
                    row["vanished"] += 1
                else:
                    require(same_directory(before, after_name), "named_owned_directory_identity")
                    if strict:
                        require(stamp(before) == stamp(after_fd) == stamp(after_name),
                                "closed_directory_metadata")
            except BaseException as exc:
                primary = exc
                raise
            finally:
                close_directory(fd, primary)

        parent_fd = None
        primary = None
        try:
            parent = root.parent
            require(parent.resolve(strict=True) == parent, "canonical_owned_parent")
            parent_before = parent.lstat()
            require(stat.S_ISDIR(parent_before.st_mode), "ordinary_owned_parent")
            parent_fd = open_directory(None, str(parent))
            require(same_directory(parent_before, descriptor_stat(parent_fd)),
                    "opened_owned_parent")
            walk(parent_fd, root.name, ".", 0)
            require(root.resolve(strict=True) == root and
                    same_directory(root_before, root.lstat()), "closed_owned_root_name")
            require(parent.resolve(strict=True) == parent and
                    same_directory(parent_before, parent.lstat()) and
                    same_directory(parent_before, descriptor_stat(parent_fd)),
                    "closed_owned_parent_name")
            if strict:
                require(stamp(root_before) == stamp(root.lstat()), "closed_root_metadata")
        except BaseException as exc:
            primary = exc
            row["first_error"] = {"type": type(exc).__name__, "message": str(exc)}
            raise
        finally:
            if parent_fd is not None:
                try:
                    close_directory(parent_fd, primary)
                except BaseException as exc:
                    if row["first_error"] is None:
                        row["first_error"] = {"type": type(exc).__name__, "message": str(exc)}
                    raise
        try:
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
            require(api["directory_fds_live"] == 0 and
                    api["directory_opens"] == api["directory_closes"] and
                    api["scandir_opens"] == api["scandir_closes"], "closed_owned_scan_descriptors")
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
        require(self.free_attempted < 2400, "bounded_free_space_observations")
        self.free_attempted += 1
        current = os.statvfs(ROOT)
        free = current.f_bavail * current.f_frsize
        self.free_last = {"at_ns": now, "where": where, "bytes_available": free}
        require(free >= MINIMUM_FREE, "actual_free_space_floor")

    def sample(self, root, deadline=None, strict=False):
        deadline = self.deadline if deadline is None else deadline
        require(Path(root) == ROOT and self.samples_attempted < 200,
                "fixed_new_root_sample_bound")
        self.samples_attempted += 1
        started = time.monotonic_ns()
        self.last = {"complete": False, "roots": {}, "first_error": None,
            "sample": self.samples_attempted, "started_ns": started, "completed_ns": None}
        try:
            total = self.scan(ROOT, "minilm", deadline, strict, 0)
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
        return {"schema": "hepta.minilm.isolated-disk.v1", "root": str(ROOT),
            "samples_attempted": self.samples_attempted,
            "samples_completed": self.samples_completed, "sample_wall_ns": self.sample_wall_ns,
            "peak_sum_bytes": self.peak, "last": self.last,
            "license_identities": self.license_identities, "last_free": self.free_last,
            "free_attempted": self.free_attempted, "sampled_not_atomic": True,
            "active_limit_bytes": NEW_ROOT_LIMIT, "aggregate_limit_bytes": AGGREGATE_LIMIT,
            "not_a_whole_host_scan": True}
