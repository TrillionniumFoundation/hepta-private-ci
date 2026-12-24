"""Validate every member of the fixed whole wheel; never execute wheel code."""
import base64
import csv
from email.parser import BytesParser
import hashlib
import io
import os
from pathlib import PurePosixPath
import re
import stat
import sys
import zipfile

from byte_io import file_pin, guard, mkdir_new, require, write_new


def member_name(value):
    require(isinstance(value, str) and value.isascii() and len(value) <= 240, "member_ascii")
    parts = PurePosixPath(value).parts
    require(parts and not value.startswith("/") and "\\" not in value, "member_relative")
    require("/".join(parts) == value and all(part not in ("", ".", "..") for part in parts),
            "member_canonical")
    require(len(parts) <= 5 and all(re.fullmatch(r"[A-Za-z0-9_.+-]+", part) for part in parts),
            "member_components")
    require(not value.endswith((".pth", ".pyc")) and "__pycache__" not in parts, "no_startup_bytecode")
    return parts


def message(data, field, value):
    parsed = BytesParser().parsebytes(data)
    require(parsed.get_all(field, []) == [value], "metadata_" + field)
    return parsed


def validate_record(raw, members, record_name):
    rows = list(csv.reader(io.StringIO(raw.decode("utf-8"), newline="")))
    require(len(rows) == len(members), "record_row_count")
    found = {}
    for row in rows:
        require(len(row) == 3, "record_columns")
        name, digest, size = row
        member_name(name)
        require(name in members and name not in found, "record_member_unique")
        if name == record_name:
            require(digest == "" and size == "", "record_self_unhashed")
        else:
            pin = members[name]
            wanted = base64.urlsafe_b64encode(bytes.fromhex(pin["sha256"])).decode().rstrip("=")
            require(digest == "sha256=" + wanted, "record_sha256")
            require(size.isascii() and size.isdecimal() and str(int(size)) == size,
                    "record_size_format")
            require(int(size) == pin["bytes"], "record_size")
        found[name] = True
    require(set(found) == set(members), "complete_record")


def extract_exact(archive, site, spec, members, deadline):
    require(len(members) == spec["archive_members"] == 44, "fixed_member_count")
    total = sum(pin["bytes"] for pin in members.values())
    require(total == spec["uncompressed_bytes"] == 68906482, "fixed_total_size")
    require(all(pin["bytes"] <= spec["member_cap"] for pin in members.values()), "member_size_cap")
    require(file_pin(archive, spec["wheel_bytes"], deadline) ==
            {"bytes": spec["wheel_bytes"], "sha256": spec["wheel_sha256"]}, "whole_wheel_first")
    mkdir_new(site)
    copied, raw_metadata, created_directories = {}, {}, {site}
    with zipfile.ZipFile(archive, "r") as wheel:
        infos = wheel.infolist()
        require(len(infos) == spec["archive_entries"] == 51 and
                len({item.filename for item in infos}) == 51, "zip_unique_entries")
        directories = [item for item in infos if item.is_dir()]
        files = [item for item in infos if not item.is_dir()]
        require(len(files) == 44 and {item.filename for item in files} == set(members),
                "zip_exact_regular_members")
        require(len(directories) == 7 and {item.filename for item in directories} ==
                set(spec["directories"]), "zip_exact_directories")
        require(sum(item.file_size for item in infos) == total, "zip_exact_total")
        for item in sorted(directories, key=lambda entry: entry.filename.count("/")):
            guard(deadline)
            name = item.filename
            parts = member_name(name[:-1])
            require(item.orig_filename == name and name == "/".join(parts) + "/", "directory_name")
            wanted = spec["directories"][name]
            observed = {"create_system": item.create_system, "external_attr": item.external_attr,
                        "flags": item.flag_bits, "compression": item.compress_type,
                        "bytes": item.file_size, "compressed_bytes": item.compress_size,
                        "crc32": item.CRC, "extra_bytes": len(item.extra), "comment_bytes": len(item.comment)}
            require(observed == wanted and (item.external_attr >> 16) == (stat.S_IFDIR | 0o755),
                    "fixed_empty_directory_attributes")
            with wheel.open(item, "r") as empty:
                require(empty.read(1) == b"", "directory_empty_local_member")
            guard(deadline)
            parent = site
            for part in parts:
                parent = parent / part
                if parent not in created_directories:
                    mkdir_new(parent)
                    created_directories.add(parent)
        for item in files:
            guard(deadline)
            name = item.filename
            parts = member_name(name)
            require(item.orig_filename == name and not item.is_dir(), "zip_plain_filename")
            pin = members[name]
            mode = item.external_attr >> 16
            require(stat.S_IFMT(mode) in (0, stat.S_IFREG), "zip_regular_no_links")
            require(item.create_system in (0, 3) and not (item.external_attr & 0x10), "zip_file_type")
            require(stat.S_IMODE(mode) == pin["archive_mode"], "zip_fixed_permission")
            require(stat.S_IMODE(mode) in (0o644, 0o755) or
                    (name == spec["dist_info"] + "/RECORD" and stat.S_IMODE(mode) == 0o664),
                    "zip_permission_scope")
            require(not (mode & (stat.S_ISUID | stat.S_ISGID | stat.S_ISVTX | 0o002)),
                    "zip_no_special_or_world_write")
            require(item.compress_type in (zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED)
                    and not item.flag_bits & 1, "zip_plain_compression")
            require(item.file_size == pin["bytes"] and len(item.extra) <= 4096, "zip_member_size")
            require(item.compress_size <= spec["wheel_bytes"] and item.header_offset >= 0,
                    "zip_member_wire_bounds")
            destination = site.joinpath(*parts)
            parent = site
            for part in parts[:-1]:
                parent = parent / part
                if parent not in created_directories:
                    mkdir_new(parent)
                    created_directories.add(parent)
            fd = os.open(destination, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
            digest, observed = hashlib.sha256(), 0
            small = bytearray() if name.startswith(spec["dist_info"] + "/") else None
            with os.fdopen(fd, "wb") as target, wheel.open(item, "r") as source:
                while True:
                    guard(deadline)
                    block = source.read(min(1024 * 1024, pin["bytes"] + 1 - observed))
                    guard(deadline)
                    if not block:
                        break
                    observed += len(block)
                    require(observed <= pin["bytes"], "member_actual_size")
                    digest.update(block)
                    target.write(block)
                    if small is not None:
                        require(observed <= 1024 * 1024, "metadata_member_cap")
                        small.extend(block)
                target.flush()
                os.fsync(target.fileno())
            require(observed == pin["bytes"] and digest.hexdigest() == pin["sha256"], "member_identity")
            require(file_pin(destination, spec["member_cap"], deadline) ==
                    {"bytes": pin["bytes"], "sha256": pin["sha256"]}, "member_readback")
            copied[name] = {"bytes": observed, "sha256": digest.hexdigest(),
                            "archive_mode": pin["archive_mode"], "materialized_mode": 0o600}
            if small is not None:
                raw_metadata[name] = bytes(small)
    owner = spec["dist_info"]
    metadata = message(raw_metadata[owner + "/METADATA"], "Name", "z3-solver")
    require(metadata.get_all("Version", []) == ["4.15.4.0"], "metadata_version")
    declared = metadata.get_all("Requires-Dist", [])
    require(declared == spec["requires_dist"] ==
            ['importlib-resources ; python_version < "3.9"'], "exact_conditional_requires_dist")
    marker_runtime = tuple(sys.version_info[:3])
    require(marker_runtime == (3, 14, 4) and list(marker_runtime) ==
            spec["marker_python_full_version"], "fixed_dependency_marker_runtime")
    marker_active = marker_runtime[:2] < (3, 9)
    require(marker_active is False, "fixed_dependency_marker_inactive")
    wheel_metadata = message(raw_metadata[owner + "/WHEEL"], "Wheel-Version", "1.0")
    require(sorted(wheel_metadata.get_all("Tag", [])) == sorted(spec["tags"]), "wheel_platform_tags")
    require(raw_metadata[owner + "/top_level.txt"] == b"z3\n", "top_level")
    validate_record(raw_metadata[owner + "/RECORD"], members, owner + "/RECORD")
    actual_names, actual_directories = set(), set()
    for path in site.rglob("*"):
        guard(deadline)
        require(not path.is_symlink(), "materialized_no_links")
        if path.is_dir():
            require(path.resolve(strict=True).is_relative_to(site), "materialized_directory")
            require(stat.S_IMODE(path.stat().st_mode) == 0o700, "directory_output_mode")
            actual_directories.add(path.relative_to(site).as_posix() + "/")
        else:
            name = path.relative_to(site).as_posix()
            require(name in members, "materialized_no_extra_file")
            require(file_pin(path, spec["member_cap"], deadline) ==
                    {"bytes": members[name]["bytes"], "sha256": members[name]["sha256"]},
                    "final_member_identity")
            require(stat.S_IMODE(path.stat().st_mode) == 0o600, "owned_output_mode")
            actual_names.add(name)
    require(actual_names == set(members), "final_member_inventory")
    require(actual_directories == set(spec["directories"]), "final_directory_inventory")
    require(file_pin(archive, spec["wheel_bytes"], deadline) ==
            {"bytes": spec["wheel_bytes"], "sha256": spec["wheel_sha256"]}, "whole_wheel_last")
    guard(deadline)
    return {"members": copied, "member_count": len(copied), "uncompressed_bytes": total,
            "archive_entries": 51, "directories": spec["directories"], "directory_count": 7,
            "requires_dist": declared, "active_requires_dist": [],
            "dependency_marker": {"expression": 'python_version < "3.9"',
                                  "python_full_version": list(marker_runtime),
                                  "python_version": list(marker_runtime[:2]),
                                  "comparison_version": [3, 9], "active": marker_active,
                                  "new_dependencies_installed": 0},
            "metadata_license": metadata.get_all("License", []),
            "metadata_license_files": metadata.get_all("License-File", []),
            "standalone_license_members": [],
            "record_complete": True, "wheel_code_executed": False,
            "data_bin_preserved_in_site_not_installed_or_executed": True}
