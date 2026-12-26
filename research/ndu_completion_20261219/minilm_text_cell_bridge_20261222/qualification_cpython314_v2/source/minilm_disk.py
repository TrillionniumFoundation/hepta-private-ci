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
                add_identity(relative_directory + "/", before)
                for name in list(dirs):
                    if (directory / name).is_symlink():
                        dirs.remove(name)
                        files.append(name)
                dirs.sort()
                for name in sorted(files):
                    check_time(deadline)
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
                    relative = path.relative_to(root).as_posix()
                    require(len(os.fsencode(relative)) <= 4096, "owned_path_bound")
                    if stat.S_ISLNK(st.st_mode):
                        self.license_link(path, relative, root, label, st, deadline)
                    elif stat.S_ISSOCK(st.st_mode):
                        parts = path.relative_to(ROOT).parts
