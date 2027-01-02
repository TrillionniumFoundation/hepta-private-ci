"""Custody and runtime checks for the fixed ACT native experiment.

No ACT reference, assembler, emitter, or native function is called here.
"""
import base64
import ctypes
import encodings.cp437
import hashlib
import io
import json
import locale
import math
import os
from pathlib import Path
import platform
import resource
import signal
import stat
import struct
import sys
import sysconfig
import time
import traceback
import zipfile
import zlib

MiB = 1 << 20
COUNTS = {"calls": 8633, "success": 8591, "core_refusal": 39,
          "abi_extent": 2, "abi_alias": 1, "uncertain": 0}
PACKAGE_REVISION = "dc7c2d68440cc030426054e19665b6f20a85290a"
PACKAGE_FILES = 250
PACKAGE_BYTES = 3820564
EXCLUDED_STDLIB_DIRS = frozenset({"site-packages", "test", "tests", "ensurepip"})
JSON_FILE_CAP = 4 * MiB
LINE_CAP = 2048
SHARD_ROWS = 512
TOTAL_CAPTURE_CAP = 2 * LINE_CAP * COUNTS["calls"]
RAW_CAP = 64 * MiB
ZIP_CAP = 66 * MiB
FILE_CAP = 8 * MiB


def need(value, message):
    if not value:
        raise ValueError(message)


def strict_json(raw):
    def pairs(items):
        out = {}
        for key, value in items:
            need(key not in out, "duplicate JSON key")
            out[key] = value
        return out
    def bad(value):
        raise ValueError("nonfinite JSON constant: " + value)
    return json.loads(raw, object_pairs_hook=pairs, parse_constant=bad)


def encode(value):
    return (json.dumps(value, sort_keys=True, separators=(",", ":"),
                       ensure_ascii=True, allow_nan=False) + "\n").encode("ascii")


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def pin(raw):
    return {"bytes": len(raw), "sha256": sha(raw)}


def stat_identity(st):
    return (st.st_dev, st.st_ino, st.st_size, st.st_mtime_ns, st.st_ctime_ns)


def read_regular(path, cap=FILE_CAP):
    path = Path(path)
    before = path.lstat()
    need(stat.S_ISREG(before.st_mode) and 0 <= before.st_size <= cap,
         "bounded ordinary file required: " + str(path))
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC)
    with os.fdopen(fd, "rb") as stream:
        need(stat_identity(os.fstat(stream.fileno())) == stat_identity(before),
             "file changed before read")
        raw = stream.read(cap + 1)
        need(len(raw) == before.st_size and len(raw) <= cap, "file size changed")
        need(stat_identity(os.fstat(stream.fileno())) == stat_identity(before),
             "file changed during read")
    need(stat_identity(path.lstat()) == stat_identity(before), "path changed")
    return raw


def file_pin(path, cap=FILE_CAP):
    return pin(read_regular(path, cap))



def stream_file_pin(path, cap):
    """Hash one complete regular file within a caller-owned remaining byte budget."""
    path = Path(path)
    need(type(cap) is int and 0 <= cap <= 192 * MiB, "bounded inventory remaining bytes")
    before = path.lstat()
    need(stat.S_ISREG(before.st_mode) and 0 <= before.st_size <= cap,
         "inventory ordinary file size=" + str(before.st_size) +
         " remaining_cap=" + str(cap) + ": " + str(path))
    digest = hashlib.sha256()
    total = 0
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC)
    with os.fdopen(fd, "rb") as stream:
        need(stat_identity(os.fstat(stream.fileno())) == stat_identity(before),
             "inventory file changed before stream")
        while total < before.st_size:
            chunk = stream.read(min(MiB, before.st_size - total))
            need(bool(chunk), "inventory stream ended early")
            total += len(chunk)
            digest.update(chunk)
        need(stream.read(1) == b"" and total == before.st_size,
             "inventory stream exact complete length")
        need(stat_identity(os.fstat(stream.fileno())) == stat_identity(before),
             "inventory file changed during stream")
    need(stat_identity(path.lstat()) == stat_identity(before), "inventory path changed")
    return {"bytes": total, "sha256": digest.hexdigest()}

def write_new(path, raw, cap=FILE_CAP):
    path = Path(path)
    need(type(raw) is bytes and len(raw) <= cap, "output file byte bound")
    with path.open("xb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    return pin(raw)


def save(path, value, cap=JSON_FILE_CAP):
    return write_new(path, encode(value), cap)


def fsync_directory(path):
    fd = os.open(path, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def relative_name(name):
    need(type(name) is str and name and "\\" not in name and "\0" not in name,
         "relative name encoding")
    p = Path(name)
    need(not p.is_absolute() and p.as_posix() == name and
         all(x not in ("", ".", "..") for x in p.parts), "relative name")
    return p


def namespace(root):
    root = Path(root)
    need(stat.S_ISDIR(root.lstat().st_mode), "ordinary root directory")
    files, directories = set(), set()
    for current, ds, fs in os.walk(root, followlinks=False):
        for name in ds:
            path = Path(current) / name
            need(stat.S_ISDIR(path.lstat().st_mode), "linked or nonordinary directory")
            directories.add(path.relative_to(root).as_posix())
        for name in fs:
            path = Path(current) / name
            need(stat.S_ISREG(path.lstat().st_mode), "linked or nonordinary file")
            files.add(path.relative_to(root).as_posix())
    return files, directories


def check_namespace(root, expected):
    files, directories = namespace(root)
    need(files == set(expected), "complete file namespace")
    required = set()
    for name in expected:
        p = relative_name(name)
        required.update(x.as_posix() for x in p.parents if x != Path("."))
    need(directories == required, "complete directory namespace")


def guard_inputs(root, protocol, protocol_pin):
    expected = dict(protocol["files"])
    expected["FROZEN_ENVIRONMENT_R0.private.json"] = protocol["environment"]
    expected["PROTOCOL_R0.private.json"] = protocol_pin
    check_namespace(root, expected)
    actual = {}
    for name, wanted in sorted(expected.items()):
        actual[name] = file_pin(Path(root) / relative_name(name))
        need(actual[name] == wanted, "input identity: " + name)
    return actual


def compiler_inventory(raw):
    data = strict_json(raw)
    need(data["revision"] == PACKAGE_REVISION, "official compiler revision")
    rows = data["files"]
    need(type(rows) is list and len(rows) == PACKAGE_FILES, "official package count")
    names = [r["path"] for r in rows]
    need(len(set(names)) == len(names), "unique official source names")
    need(sum(r["bytes"] for r in rows) == PACKAGE_BYTES, "official package bytes")
    for row in rows:
        relative_name(row["path"])
        need(type(row["bytes"]) is int and row["bytes"] >= 0 and
             type(row["sha256"]) is str and len(row["sha256"]) == 64 and
             type(row["git_blob"]) is str and len(row["git_blob"]) == 40,
             "official source inventory row")
    return rows


def guard_compiler(root, inventory_raw):
    root = Path(root)
    rows = compiler_inventory(inventory_raw)
    expected = {r["path"]: {"bytes": r["bytes"], "sha256": r["sha256"]} for r in rows}
    expected["SOURCE_COMPLETE_READBACK.json"] = pin(inventory_raw)
    check_namespace(root, expected)
    actual = {}
    for name, wanted in sorted(expected.items()):
        raw = read_regular(root / name)
        need(pin(raw) == wanted, "official compiler source: " + name)
        if name != "SOURCE_COMPLETE_READBACK.json":
            oid = hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()
            need(oid == next(r["git_blob"] for r in rows if r["path"] == name),
                 "official source Git content identity")
        actual[name] = wanted
    return actual


def copy_compiler(source, destination, inventory_raw):
    guard_compiler(source, inventory_raw)
    destination = Path(destination)
    destination.mkdir(mode=0o700)
    rows = compiler_inventory(inventory_raw)
    for row in rows:
        name = relative_name(row["path"])
        out = destination / name
        out.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        write_new(out, read_regular(Path(source) / name))
        out.chmod(0o444)
    write_new(destination / "SOURCE_COMPLETE_READBACK.json", inventory_raw)
    return guard_compiler(destination, inventory_raw)


def preload_official(compiler):
    # Imports only. No assembly, verification, emission, compilation, VM or native.
    need(not any(k.startswith("HEPTA_HIA_") and k.endswith("_MANIFEST")
                 for k in os.environ), "ambient HIA selection is forbidden")
    sys.path.insert(0, str(Path(compiler).resolve()))
    from hepta import hia_agent_assembly, hia_program, hia_program_native
    from hepta import hia_native_helpers, hia_agent_runner, hia_program_selfhost
    from hepta import native_mapping_identity, hia_core_lowering_selection
    from hepta import hia_byte_wrapper_selection, hia_machine_plan
    need(not hia_native_helpers._manifest_environment() and
         not hia_native_helpers.native_helpers_scope_active(), "hosted route is unselected")
    return hia_agent_assembly, hia_program, hia_program_native, hia_agent_runner


def stdlib_inventory():
    root = Path(sysconfig.get_path("stdlib")).resolve()
    files = {}
    total = 0
    for current, ds, fs in os.walk(root, followlinks=False):
        ds[:] = sorted(d for d in ds if d not in EXCLUDED_STDLIB_DIRS)
        for name in ds:
            need(stat.S_ISDIR((Path(current) / name).lstat().st_mode),
                 "stdlib directory links are not admitted")
        for name in sorted(fs):
            path = Path(current) / name
            need(stat.S_ISREG(path.lstat().st_mode), "stdlib nonordinary file")
            resolved = str(path.resolve())
            need(resolved not in files and len(files) < 4096, "stdlib unique bounded inventory")
            identity = stream_file_pin(path, 192 * MiB - total)
            files[resolved] = identity
            total += identity["bytes"]
    need(len(files) <= 4096 and total == sum(r["bytes"] for r in files.values()) and
         total <= 192 * MiB, "stdlib inventory envelope")
    return {"root": str(root), "excluded_directories": sorted(EXCLUDED_STDLIB_DIRS),
            "files": files}


def mappings():
    with open("/proc/self/maps", "rb") as stream:
        raw = stream.read(MiB + 1)
    need(len(raw) <= MiB, "maps byte bound")
    files = {}
    memory = []
    for line in raw.decode("ascii").splitlines():
        parts = line.split(maxsplit=5)
        if len(parts) < 6:
            continue
        name = parts[5]
        if name.startswith("/"):
            if name.endswith(" (deleted)"):
                memory.append({"range": parts[0], "permissions": parts[1],
                               "device": parts[3], "inode": parts[4], "name": name})
            else:
                p = str(Path(name).resolve())
                files[p] = file_pin(p, 64 * MiB)
    return {"raw_text": raw.decode("ascii"), "files": files, "deleted_mappings": memory}


def environment_snapshot():
    loaded = {}
    for name, module in sorted(tuple(sys.modules.items())):
        path = getattr(module, "__file__", None)
        if path:
            p = Path(path).resolve()
            need(p.is_file(), "loaded module source absent")
            loaded[name] = {"path": str(p), **file_pin(p, 32 * MiB)}
    mapped = mappings()
    return {"python": {"path": str(Path(sys.executable).resolve()),
                       **file_pin(Path(sys.executable).resolve(), 64 * MiB)},
            "version": sys.version, "implementation": sys.implementation.name,
            "system": platform.system(), "machine": platform.machine(),
            "byteorder": sys.byteorder, "pointer_bits": ctypes.sizeof(ctypes.c_void_p) * 8,
            "long_bits": ctypes.sizeof(ctypes.c_long) * 8,
            "flags": {"isolated": sys.flags.isolated, "no_site": sys.flags.no_site,
                      "dont_write_bytecode": sys.dont_write_bytecode},
            "affinity": sorted(os.sched_getaffinity(0)), "loaded_modules": loaded,
            "mappings": mapped}


def audit_frozen_stdlib(catalog):
    """Recheck every frozen stdlib byte under the same complete-catalog budget."""
    files = catalog["files"]
    need(type(files) is dict and len(files) <= 4096, "frozen stdlib file count")
    total = 0
    for path, wanted in files.items():
        need(type(path) is str and Path(path).is_absolute() and
             type(wanted) is dict and set(wanted) == {"bytes", "sha256"} and
             type(wanted["bytes"]) is int and 0 <= wanted["bytes"] <= 192 * MiB and
             type(wanted["sha256"]) is str and len(wanted["sha256"]) == 64 and
             all(c in "0123456789abcdef" for c in wanted["sha256"]),
             "frozen stdlib row identity")
        total += wanted["bytes"]
        need(total <= 192 * MiB, "frozen stdlib total byte envelope")
    for path, wanted in files.items():
        need(stream_file_pin(path, wanted["bytes"]) == wanted, "frozen stdlib file changed")


def audit_environment(frozen, compiler_root, controller_root, protocol):
    helpers = sys.modules.get("hepta.hia_native_helpers")
    need(helpers is not None and not helpers.native_helpers_scope_active() and
         not helpers._manifest_environment(), "unselected official helper state")
    actual = environment_snapshot()
    for field in ("python", "version", "implementation", "system", "machine",
                  "byteorder", "pointer_bits", "long_bits", "flags", "affinity"):
        need(actual[field] == frozen["observation"][field], "runtime identity: " + field)
    allowed = dict(frozen["stdlib"]["files"])
    for row in compiler_inventory(read_regular(Path(controller_root) /
                                               "inputs/COMPILER_SOURCE_INVENTORY.json")):
        allowed[str((Path(compiler_root) / row["path"]).resolve())] = {
            "bytes": row["bytes"], "sha256": row["sha256"]}
    for name, wanted in protocol["files"].items():
        allowed[str((Path(controller_root) / name).resolve())] = wanted
    for name, row in actual["loaded_modules"].items():
        need(row["path"] in allowed and
             {"bytes": row["bytes"], "sha256": row["sha256"]} == allowed[row["path"]],
             "unfrozen loaded module: " + name)
    need(not actual["mappings"]["deleted_mappings"],
         "unexpected deleted mapping outside the sealed-loader interval")
    need(actual["mappings"]["files"] == frozen["observation"]["mappings"]["files"],
         "mapped binary inventory")
    audit_frozen_stdlib(frozen["stdlib"])
    need(not any(k.startswith("HEPTA_HIA_") and k.endswith("_MANIFEST")
                 for k in os.environ), "late ambient HIA selector")
    return actual


def expected_records(raw):
    need(pin(raw) == {"bytes": 951996, "sha256":
         "06cbb97cfd985a7cfab9cac7dcb951d8abcf5c10cda5eebc97d1cdd3f9822215"},
         "original mathematical archive")
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        names = archive.namelist()
        need(len(names) == len(set(names)) == 4 and set(names) == {
            "MANIFEST.json", "MERGED_EXPECTED_CASES_R2.jsonl",
            "MERGED_INDEPENDENT_CERTIFICATES_R2.jsonl", "MERGE_REVIEW_RESULT_R2.json"},
            "original mathematical archive namespace")
        need(sum(i.file_size for i in archive.infolist()) <= 12 * MiB and
             all(not i.is_dir() and i.file_size <= 8 * MiB for i in archive.infolist()),
             "original archive declared size")
        need(archive.testzip() is None, "original archive CRC")
        manifest = strict_json(archive.read("MANIFEST.json"))
        need(len(manifest["files"]) == 3, "original manifest count")
        for row in manifest["files"]:
            need(pin(archive.read(row["path"])) == {"bytes": row["bytes"],
                 "sha256": row["sha256"]}, "original archive member hash")
        cases = archive.read("MERGED_EXPECTED_CASES_R2.jsonl")
    lines = cases.splitlines(keepends=True)
    need(len(lines) == COUNTS["calls"] and all(x.endswith(b"\n") for x in lines),
         "complete expected line sequence")
    rows = [strict_json(line) for line in lines]
    need([r["ordinal"] for r in rows] == list(range(COUNTS["calls"])),
         "complete unique expected ordinals")
    return list(zip(lines, rows))


def archive_closed(root, destination):
    root, destination = Path(root), Path(destination)
    files, dirs = namespace(root)
    need(len(files) + 1 <= 512 and
         all(len(name.encode("utf-8")) <= 192 for name in files), "ZIP header envelope")
    records = []
    total = 0
    for name in sorted(files):
        raw = read_regular(root / name)
        total += len(raw)
        need(total <= RAW_CAP, "raw output total cap")
        with (root / name).open("rb") as stream:
            os.fsync(stream.fileno())
        records.append({"path": name, **pin(raw)})
    for name in sorted(dirs, key=lambda x: len(Path(x).parts), reverse=True):
        fsync_directory(root / name)
    fsync_directory(root)
    manifest = encode({"schema": "fee-act.native.raw-manifest.r0", "files": records})
    need(len(manifest) <= MiB, "archive manifest cap")
    # STORE gives a deterministic no-compression-size upper bound.
    with destination.open("xb") as stream:
        with zipfile.ZipFile(stream, "w", compression=zipfile.ZIP_STORED) as archive:
            for row in records:
                archive.writestr(row["path"], read_regular(root / row["path"]))
            archive.writestr("ARCHIVE_MANIFEST.json", manifest)
        stream.flush()
        os.fsync(stream.fileno())
    whole = read_regular(destination, ZIP_CAP)
    with zipfile.ZipFile(io.BytesIO(whole)) as archive:
        need(archive.testzip() is None and
             archive.namelist() == [r["path"] for r in records] + ["ARCHIVE_MANIFEST.json"],
             "complete saved archive CRC/namespace")
        need(archive.read("ARCHIVE_MANIFEST.json") == manifest, "archive manifest bytes")
        for row in records:
            need(pin(archive.read(row["path"])) == {"bytes": row["bytes"],
                 "sha256": row["sha256"]}, "complete archive member readback")
    fsync_directory(destination.parent)
    return {"archive": pin(whole), "members": len(records) + 1,
            "payload_files": len(records), "payload_bytes": total,
            "compression": "ZIP_STORED", "all_crc_and_hashes": True}
