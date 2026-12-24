"""Exact membership and complete bytes of the existing public archive projection."""
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import stat
from git_runtime import encoded, pin_read, read_regular, require, write_new

HEX40 = re.compile("[0-9a-f]{40}")
HEX64 = re.compile("[0-9a-f]{64}")


def safe_name(name):
    require(type(name) is str and re.fullmatch("[A-Za-z0-9_./-]+", name),
            "ascii_relative_name")
    require(not name.startswith("/") and str(PurePosixPath(name)) == name
            and all(part not in ("", ".", "..") for part in name.split("/")),
            "canonical_relative_name")
    return name


def blob_id(data):
    return hashlib.sha1(b"blob " + str(len(data)).encode("ascii") + b"\0" + data,
                        usedforsecurity=False).hexdigest()


class Inventory:
    def __init__(self, rt):
        self.rt, self.config = rt, rt.config
        self.root = Path(self.config["public_root"])
        require(self.root.resolve(strict=True) == self.root and self.root.is_dir(),
                "public_source_root")
        self.identities = {}
        loaded = {}
        for name, pin in self.config["inputs"].items():
            data, identity = pin_read(pin["path"], pin, rt.io)
            loaded[name] = json.loads(data)
            self.identities[pin["path"]] = identity
        self.plan = loaded["publication_plan"]
        self.parts = loaded["parts_manifest"]
        self.nonparts = loaded["nonpart_identities"]
        raw = loaded["public_manifest"]
        require(type(raw) is dict and len(raw) == 3488, "public_manifest_inventory")
        self.pins = {}
        for name, pin in raw.items():
            safe_name(name)
            require(type(pin) is dict and type(pin["bytes"]) is int and
                    0 <= pin["bytes"] <= (2 << 20) and HEX64.fullmatch(pin["sha256"]),
                    "public_file_pin")
            self.pins[name] = {"bytes": pin["bytes"], "sha256": pin["sha256"]}
        own = self.config["inputs"]["public_manifest"]
        require("MANIFEST.json" not in self.pins, "manifest_no_self_cycle")
        self.pins["MANIFEST.json"] = {"bytes": own["bytes"], "sha256": own["sha256"]}
        require(self.plan["public_root"] == str(self.root), "closed_plan_root")
        require(self.plan["public_files"] == len(self.pins) == 3489 and
                self.plan["public_bytes"] == sum(v["bytes"] for v in self.pins.values())
                == 676920856, "closed_public_totals")
        require(self.parts["archive_bytes"] == self.plan["archive_bytes"] == 669748600
                and self.parts["archive_sha256"] == self.config["archive_sha256"]
                == self.plan["archive_sha256"] and self.parts["part_bytes"] == 196608,
                "whole_archive_pin")
        require(len(self.parts["parts"]) == 3407, "complete_parts")
        part_names = []
        for index, row in enumerate(self.parts["parts"]):
            name = "parts/part_%05d.bin" % index
            require(row["index"] == index and row["path"] == name, "part_sequence")
            require(row["bytes"] == (196608 if index < 3406 else 101752), "part_length")
            require(HEX40.fullmatch(row["git_blob"]), "part_blob_pin")
            require(self.pins[name] == {"bytes": row["bytes"], "sha256": row["sha256"]},
                    "part_manifest_matches_public")
            self.pins[name]["git_blob"] = row["git_blob"]
            part_names.append(name)
        require(set(self.nonparts) == set(self.pins) - set(part_names)
                and len(self.nonparts) == 82, "nonpart_complete_membership")
        for name, row in self.nonparts.items():
            require(row["bytes"] == self.pins[name]["bytes"]
                    and HEX40.fullmatch(row["git_blob"]), "nonpart_blob_pin")
            self.pins[name]["git_blob"] = row["git_blob"]
        self.groups = []
        for group in self.plan["groups"]:
            if group["kind"] == "core_and_metadata":
                names = group["files"]
            else:
                require(group["kind"] == "archive_parts", "known_group_kind")
                names = ["parts/part_%05d.bin" % i for i in
                         range(group["first_index"], group["last_index"] + 1)]
                require(len(names) == group["file_count"], "part_group_count")
            require(type(names) is list and names and
                    sum(self.pins[n]["bytes"] for n in names) == group["bytes"],
                    "closed_group_bytes")
            self.groups.append(names)
        flattened = [name for group in self.groups for name in group]
        require(len(self.groups) == 16 and len(flattened) == len(set(flattened)) == 3489
                and set(flattened) == set(self.pins), "all_files_once_in_groups")
        self.order = sorted(self.nonparts) + part_names
        self.scan()

    def scan(self):
        found, directory_count = [], 0
        for base, directories, names in os.walk(self.root, followlinks=False):
            directory_count += 1
            require(directory_count <= 200, "source_directory_bound")
            for name in directories + names:
                path = Path(base, name)
                st = path.lstat()
                require(not stat.S_ISLNK(st.st_mode), "source_symlink")
                if not stat.S_ISDIR(st.st_mode):
                    require(stat.S_ISREG(st.st_mode), "source_regular_files_only")
                    found.append(safe_name(path.relative_to(self.root).as_posix()))
            require(len(found) <= 3489, "source_file_count_bound")
        require(set(found) == set(self.pins) and len(found) == 3489, "source_exact_inventory")

    def read(self, name):
        pin = self.pins[name]
        path = self.root / name
        data, identity = read_regular(path, pin["bytes"])
        self.rt.io["source_content_read"] += len(data)
        require(len(data) == pin["bytes"] and hashlib.sha256(data).hexdigest() == pin["sha256"]
                and blob_id(data) == pin["git_blob"], "full_source_pin:" + name)
        old = self.identities.get(str(path))
        require(old is None or old == identity, "source_identity_unchanged:" + name)
        self.identities[str(path)] = identity
        return data

    def admit_all(self, label):
        self.scan()
        archive, archive_bytes, rows = hashlib.sha256(), 0, []
        for index, name in enumerate(self.order):
            if index % 64 == 0:
                self.rt.check()
            data = self.read(name)
            if name.startswith("parts/"):
                archive.update(data)
                archive_bytes += len(data)
            rows.append({"path": name, **self.pins[name],
                         "identity": self.identities[str(self.root / name)]})
        require(archive_bytes == 669748600 and
                archive.hexdigest() == self.config["archive_sha256"], "source_part_reassembly")
        self.scan()
        for pin in self.config["inputs"].values():
            _, identity = pin_read(pin["path"], pin, self.rt.io)
            require(identity == self.identities[pin["path"]], "control_input_unchanged")
        write_new(self.rt.root / (label + ".jsonl"), b"".join(encoded(row) for row in rows))
        return {"files": len(rows), "bytes": sum(p["bytes"] for p in self.pins.values()),
                "archive_bytes": archive_bytes, "archive_sha256": archive.hexdigest(),
                "all_complete_SHA256_and_Git_blob": True, "exact_inventory": True}


def remote_head(rt):
    raw = rt.git("ls-remote", "--refs", "origin", rt.config["ref"], timeout=180)
    fields = raw.decode("ascii").splitlines()
    require(len(fields) == 1, "one_normal_remote_ref")
    values = fields[0].split("\t")
    require(len(values) == 2 and values[1] == rt.config["ref"]
            and HEX40.fullmatch(values[0]), "normal_remote_ref_format")
    return values[0]


def init_repo(rt):
    version = rt.run(["/usr/bin/git", "--version"], timeout=30).decode("ascii").strip()
    match = re.match(r"git version (\d+)\.(\d+)\.(\d+)", version)
    require(match and tuple(map(int, match.groups())) >= (2, 45, 0), "git_version_contract")
    rt.run(["/usr/bin/git"] + rt.git_options +
           ["init", "--bare", "--object-format=sha1",
            "--template=" + str(rt.root / "empty-template"), str(rt.repo)], timeout=60)
    rt.git("config", "--local", "remote.origin.url", rt.config["remote"])
    rt.git("config", "--local", "remote.origin.pushurl", rt.config["remote"])
    rt.git("config", "--local", "remote.origin.promisor", "true")
    rt.git("config", "--local", "remote.origin.partialclonefilter", "blob:none")
    require(rt.git("remote").decode("ascii").splitlines() == ["origin"], "only_fixed_remote")
    for option in ([], ["--push"]):
        actual = rt.git("remote", "get-url", *option, "origin").decode("ascii").strip()
        require(actual == rt.config["remote"], "fixed_effective_remote")
    require(rt.git("rev-parse", "--show-object-format").strip() == b"sha1", "git_blob_format")
    for name in ("alternates", "http-alternates"):
        require(not (rt.repo / "objects" / "info" / name).exists(), "no_object_alternates")
    return version


def raw_added(rt, before, after, expected):
    raw = rt.git("diff-tree", "-r", "--no-commit-id", "--raw", "-z",
                 "--no-renames", "--no-ext-diff", "--no-abbrev", before, after)
    require(raw.endswith(b"\0"), "nonempty_raw_diff")
    fields = raw[:-1].split(b"\0")
    require(len(fields) == 2 * len(expected), "exact_raw_diff_count")
    actual = {}
    for index in range(0, len(fields), 2):
        meta = fields[index].decode("ascii").split()
        path = fields[index + 1].decode("ascii")
        require(len(meta) == 5 and meta[0] == ":000000" and meta[1] == "100644"
                and meta[2] == "0" * 40 and meta[4] == "A", "only_regular_additions")
        require(path not in actual, "unique_diff_path")
        actual[path] = meta[3]
    require(actual == expected, "only_exact_new_prefix_content")
    return len(actual)


def actual_numstat(rt, before, after, expected_names):
    raw = rt.git("diff-tree", "-r", "--no-commit-id", "--numstat", "-z",
                 "--no-renames", "--no-ext-diff", "--no-textconv", before, after)
    require(raw.endswith(b"\0"), "nonempty_actual_numstat")
    rows, changed = {}, 0
    for line in raw[:-1].split(b"\0"):
        fields = line.decode("ascii").split("\t")
        require(len(fields) == 3 and fields[2] not in rows, "numstat_row")
        added, deleted, name = fields
        if added == deleted == "-":
            row = {"binary": True, "added": 0, "deleted": 0}
        else:
            require(added.isdecimal() and deleted.isdecimal() and int(deleted) == 0,
                    "numstat_only_additions")
            row = {"binary": False, "added": int(added), "deleted": int(deleted)}
            changed += int(added) + int(deleted)
        rows[name] = row
    require(set(rows) == set(expected_names), "numstat_exact_group")
    require(changed < 500, "actual_git_numstat_under_500")
    return {"actual_changed_lines": changed, "files": rows}
