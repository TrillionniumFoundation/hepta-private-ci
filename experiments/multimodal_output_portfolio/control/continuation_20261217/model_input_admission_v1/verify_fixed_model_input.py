"""Linux-only observer of an already admitted read-only fixed model input.

No download, model write, limit mutation, provider admission, or code launch.
Asset verification alone never authorizes a provider mapping or model run.
"""
import argparse
import hashlib
import json
import os
from pathlib import PurePosixPath
import platform
import stat
import time

MODEL = "google/embeddinggemma-2"
REVISION = "f9972ac22e696a105c482202646979e33e4b5a1e"
API_BYTES = 6684
API_SHA256 = "b3b4a48986789f62fd96c7318e324c26409473c512776d7c19dc0624a2c5378b"
TOTAL_BYTES = 1525810627
MAX_PASS_SECONDS = 120
CHUNK_BYTES = 1048576


class InputVerificationError(ValueError):
    pass


def need(value, message):
    if not value:
        raise InputVerificationError(message)


def stamp(info):
    return {name: getattr(info, name) for name in
            ("st_dev", "st_ino", "st_size", "st_mtime_ns", "st_ctime_ns")}


def deadline_check(deadline):
    need(time.monotonic() < deadline, "MODEL_INPUT_READ_DEADLINE")


def open_directory(path):
    path = str(path)
    parts = PurePosixPath(path)
    need(parts.is_absolute() and str(parts) == path and ".." not in parts.parts,
         "MODEL_INPUT_PATH_NOT_CANONICAL_ABSOLUTE")
    fd = os.open("/", os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW | os.O_CLOEXEC)
    try:
        for part in parts.parts[1:]:
            child = os.open(part, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW
                            | os.O_CLOEXEC, dir_fd=fd)
            os.close(fd)
            fd = child
        return fd
    except BaseException:
        os.close(fd)
        raise


def open_file(root_fd, name):
    parts = PurePosixPath(name)
    need(bool(parts.parts) and name == str(parts) and not parts.is_absolute()
         and all(p not in (".", "..") for p in parts.parts), "MODEL_INPUT_MEMBER_PATH")
    directory = os.dup(root_fd)
    try:
        for part in parts.parts[:-1]:
            child = os.open(part, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW
                            | os.O_CLOEXEC, dir_fd=directory)
            os.close(directory)
            directory = child
        return os.open(parts.name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK
                       | os.O_CLOEXEC, dir_fd=directory)
    finally:
        os.close(directory)


def read_frozen_metadata(path):
    path = PurePosixPath(str(path))
    root_fd = open_directory(str(path.parent))
    try:
        fd = open_file(root_fd, path.name)
    finally:
        os.close(root_fd)
    with os.fdopen(fd, "rb") as stream:
        before = os.fstat(stream.fileno())
        need(stat.S_ISREG(before.st_mode) and before.st_size == API_BYTES, "MODEL_API_SIZE_OR_TYPE")
        raw = stream.read(API_BYTES + 1)
        need(stamp(before) == stamp(os.fstat(stream.fileno())), "MODEL_API_CHANGED")
    need(len(raw) == API_BYTES and hashlib.sha256(raw).hexdigest() == API_SHA256,
         "MODEL_API_ORIGINAL_IDENTITY")
    value = json.loads(raw)
    need(value["id"] == MODEL and value["sha"] == REVISION
         and value["gated"] is False and value["private"] is False
         and value["cardData"]["license"] == "apache-2.0", "FIXED_PUBLIC_MODEL_METADATA")
    files = []
    for item in value["siblings"]:
        row = {"path": item["rfilename"], "bytes": item["size"]}
        if "lfs" in item:
            need(item["size"] == item["lfs"]["size"], "MODEL_LFS_SIZE")
            row.update(sha256=item["lfs"]["sha256"], lfs_pointer_git_blob=item["blobId"])
        else:
            row["git_blob"] = item["blobId"]
        files.append(row)
    need(len(files) == len({r["path"] for r in files}) == 15
         and sum(r["bytes"] for r in files) == TOTAL_BYTES, "FIXED_FULL_ASSET_SET")
    return {"schema": "hepta.fixed-public-model.asset-declaration.v1", "model": MODEL,
            "revision": REVISION, "license": "apache-2.0", "metadata_sha256": API_SHA256,
            "total_bytes": TOTAL_BYTES, "files": files,
            "declaration_is_actual_weight_read": False}


def read_only(fd):
    need(os.fstatvfs(fd).f_flag & os.ST_RDONLY, "MODEL_INPUT_NOT_READ_ONLY_FILESYSTEM")


def inventory(root_fd, deadline, prefix="", result=None):
    if result is None:
        result = {"files": [], "directories": []}
    deadline_check(deadline)
    read_only(root_fd)
    names = []
    with os.scandir(root_fd) as entries:
        for entry in entries:
            deadline_check(deadline)
            need(len(names) < 32, "MODEL_INPUT_DIRECTORY_ENTRY_LIMIT")
            names.append(entry.name)
    for name in sorted(names):
        deadline_check(deadline)
        need(len(result["files"]) + len(result["directories"]) < 32, "MODEL_INPUT_ENTRY_LIMIT")
        relative = prefix + name
        info = os.stat(name, dir_fd=root_fd, follow_symlinks=False)
        if stat.S_ISREG(info.st_mode):
            result["files"].append(relative)
        else:
            need(stat.S_ISDIR(info.st_mode) and relative.count("/") < 3,
                 "MODEL_INPUT_UNEXPECTED_TYPE_OR_DEPTH")
            result["directories"].append(relative)
            fd = os.open(name, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW
                         | os.O_CLOEXEC, dir_fd=root_fd)
            try:
                inventory(fd, deadline, relative + "/", result)
            finally:
                os.close(fd)
    return result


def verify_asset(root_fd, expected, deadline):
    fd = open_file(root_fd, expected["path"])
    with os.fdopen(fd, "rb") as stream:
        before = os.fstat(stream.fileno())
        need(stat.S_ISREG(before.st_mode) and before.st_size == expected["bytes"],
             "MODEL_ASSET_SIZE_OR_TYPE:" + expected["path"])
        read_only(stream.fileno())
        sha = hashlib.sha256()
        git = hashlib.sha1(b"blob " + str(before.st_size).encode() + b"\0")
        count = 0
        while True:
            deadline_check(deadline)
            chunk = stream.read(min(CHUNK_BYTES, expected["bytes"] - count + 1))
            if not chunk:
                break
            count += len(chunk)
            need(count <= expected["bytes"], "MODEL_ASSET_GREW")
            sha.update(chunk)
            if "git_blob" in expected:
                git.update(chunk)
        need(stamp(before) == stamp(os.fstat(stream.fileno())), "MODEL_ASSET_CHANGED")
        read_only(stream.fileno())
    need(count == expected["bytes"], "MODEL_ASSET_SHORT_READ")
    actual = {"bytes": count, "sha256": sha.hexdigest(), "stat": stamp(before)}
    if "git_blob" in expected:
        actual["git_blob"] = git.hexdigest()
        need(actual["git_blob"] == expected["git_blob"], "MODEL_ASSET_GIT_IDENTITY")
    else:
        need(actual["sha256"] == expected["sha256"], "MODEL_ASSET_LFS_CONTENT_IDENTITY")
    return actual


def verify(model_root, metadata_path, max_seconds=MAX_PASS_SECONDS):
    need(platform.system() == "Linux", "LINUX_READ_ONLY_MOUNT_OBSERVER_REQUIRED")
    need(type(max_seconds) is int and 1 <= max_seconds <= MAX_PASS_SECONDS, "MODEL_INPUT_PASS_BUDGET")
    start = time.monotonic()
    deadline = start + max_seconds
    declared = read_frozen_metadata(metadata_path)
    root_fd = open_directory(model_root)
    try:
        before = stamp(os.fstat(root_fd))
        seen = inventory(root_fd, deadline)
        expected_files = {r["path"] for r in declared["files"]}
        expected_dirs = {str(p) for r in declared["files"] for p in
                         PurePosixPath(r["path"]).parents if str(p) != "."}
        need(set(seen["files"]) == expected_files and set(seen["directories"]) == expected_dirs,
             "MODEL_INPUT_NOT_EXACT_FIFTEEN_FILE_TREE")
        rows = {r["path"]: verify_asset(root_fd, r, deadline) for r in declared["files"]}
        need(inventory(root_fd, deadline) == seen and stamp(os.fstat(root_fd)) == before,
             "MODEL_INPUT_TREE_CHANGED")
        deadline_check(deadline)
    finally:
        os.close(root_fd)
    return {"schema": "hepta.fixed-public-model.asset-observation.v1", "model": MODEL,
            "revision": REVISION, "metadata_sha256": API_SHA256, "root": str(model_root),
            "root_stat": before, "files": rows, "bytes_read": sum(r["bytes"] for r in rows.values()),
            "read_elapsed_seconds": time.monotonic() - start, "deadline_seconds": max_seconds,
            "asset_bytes_verified": True, "observed_read_only_filesystem": True,
            "provider_authorization_verified": False, "lifetime_immutability_proven": False,
            "model_input_admitted": False, "model_loaded": False, "encoder_accepted": False}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model-api", required=True)
    parser.add_argument("--model-root")
    parser.add_argument("--max-seconds", type=int, default=MAX_PASS_SECONDS)
    parser.add_argument("--declaration-only", action="store_true")
    args = parser.parse_args()
    try:
        need(args.declaration_only != bool(args.model_root), "CHOOSE_DECLARATION_OR_VERIFICATION")
        result = read_frozen_metadata(args.model_api) if args.declaration_only else verify(
            args.model_root, args.model_api, args.max_seconds)
        print(json.dumps({"ok": True, "result": result}, sort_keys=True, allow_nan=False))
        return 0
    except (InputVerificationError, OSError, ValueError, KeyError) as exc:
        print(json.dumps({"ok": False, "error": str(exc), "model_input_admitted": False,
                          "encoder_accepted": False}, sort_keys=True, allow_nan=False))
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
