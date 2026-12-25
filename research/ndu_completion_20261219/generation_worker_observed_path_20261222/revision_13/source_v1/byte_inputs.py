"""Original file gates; ROOT retains v2 inputs, SOURCE names the build-only successor."""
from hashlib import sha1, sha256
from pathlib import Path, PurePosixPath
import json
import os
import re
import stat
import time

ROOT = Path("/home/qian-qi/.cache/ndu-generation-owner-rust-build-282018167c22-v2")
SOURCE = Path("/home/qian-qi/.cache/ndu-generation-worker-observed-path-validation-282018167c22-v13/source_v1")
PYTHON = Path("/usr/bin/python3.14")
GIT = Path("/usr/bin/git")
TREE_LIMIT = 128 * 1024 ** 2
FILE_LIMIT = 512 * 1024 ** 2
COUNT_LIMIT = 12000
METADATA_LIMIT = 32 * 1024 ** 2
READ_CAP = 8 * 1024 ** 3
READ_CALL_CAP = 200000
WRITE_CAP = 1024 ** 3
IO = {"read_bytes": 0, "read_calls": 0, "write_bytes": 0, "write_calls": 0}
CLEANUP = []


def require(ok, rule):
    if not ok:
        raise RuntimeError(rule)


def check_time(deadline):
    require(time.monotonic() < deadline, "absolute_deadline")


def stamp(st):
    return (st.st_dev, st.st_ino, st.st_mode, st.st_uid, st.st_gid,
            st.st_nlink, st.st_size, st.st_mtime_ns, st.st_ctime_ns)


def close_one(stream, primary):
    try:
        stream.close()
    except BaseException as exc:
        CLEANUP.append({"type": type(exc).__name__, "message": str(exc)})
        if primary is None:
            raise


def read_block(stream, amount, deadline):
    check_time(deadline)
    require(0 <= amount <= READ_CAP - IO["read_bytes"] and
            IO["read_calls"] < READ_CALL_CAP, "reserved_read_budget")
    IO["read_calls"] += 1
    data = stream.read(amount)
    IO["read_bytes"] += len(data)
    require(len(data) <= amount and IO["read_bytes"] <= READ_CAP, "actual_read_budget")
    return data


def read_file(path, deadline, limit=FILE_LIMIT, keep=False, dest=None, single=True):
    path = Path(path)
    check_time(deadline)
    require(path.resolve(strict=True) == path, "canonical_file")
    before = path.lstat()
    require(stat.S_ISREG(before.st_mode) and (before.st_nlink == 1 or not single),
            "ordinary_file_link_contract")
    require(0 <= before.st_size <= limit, "file_size_bound")
    stream = os.fdopen(os.open(path, os.O_RDONLY | os.O_NOFOLLOW), "rb")
    primary = None
    digest, chunks, total = sha256(), [], 0
    try:
        require(stamp(os.fstat(stream.fileno())) == stamp(before), "opened_identity")
        while total < before.st_size:
            data = read_block(stream, min(1048576, before.st_size - total), deadline)
            require(data, "premature_file_eof")
            total += len(data)
            digest.update(data)
            if keep:
                chunks.append(data)
            if dest is not None:
                require(len(data) <= WRITE_CAP - IO["write_bytes"], "reserved_write_budget")
                count = dest.write(data)
                IO["write_bytes"] += count
                IO["write_calls"] += 1
                require(count == len(data), "complete_file_copy_write")
        require(read_block(stream, 1, deadline) == b"", "complete_file_eof")
        require(stamp(os.fstat(stream.fileno())) == stamp(before), "read_identity")
    except BaseException as exc:
        primary = exc
        raise
    finally:
        close_one(stream, primary)
    require(stamp(path.lstat()) == stamp(before), "after_identity")
    return {"bytes": total, "sha256": digest.hexdigest()}, b"".join(chunks), list(stamp(before))


def file_identity(path, deadline, limit=FILE_LIMIT):
    return read_file(path, deadline, limit)[0]


def raw_file(path, deadline, limit=METADATA_LIMIT):
    return read_file(path, deadline, limit, keep=True)[1]


def pinned_json(path, pin, deadline):
    actual, raw, _ = read_file(path, deadline, METADATA_LIMIT, keep=True)
    require(actual == pin, "pinned_json:" + str(path))
    return json.loads(raw)


def write_new(path, data):
    path = Path(path)
    require(len(data) <= WRITE_CAP - IO["write_bytes"], "reserved_write_budget")
    stream = path.open("xb")
    primary = None
    try:
        count = stream.write(data)
        IO["write_bytes"] += count
        IO["write_calls"] += 1
        require(count == len(data), "complete_write")
        stream.flush()
        os.fsync(stream.fileno())
    except BaseException as exc:
        primary = exc
        raise
    finally:
        close_one(stream, primary)
    fd = os.open(path.parent, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    os.fsync(fd)
    os.close(fd)


def write_json(path, value):
    raw = (json.dumps(value, sort_keys=True, separators=(",", ":")) + "\n").encode()
    require(len(raw) <= METADATA_LIMIT, "metadata_output_size_bound")
    write_new(path, raw)


def canonical_hash(value):
    return sha256(json.dumps(value, ensure_ascii=True, separators=(",", ":")).encode()).hexdigest()


def source_identities(binding, deadline):
    freeze_pin = file_identity(SOURCE / "SOURCE_FREEZE.json", deadline)
    require(freeze_pin == binding["_freeze_pin"], "source_freeze_unchanged")
    result = {str(SOURCE / "SOURCE_FREEZE.json"): freeze_pin}
    for name, expected in binding["files"].items():
        safe_relative(name)
        actual = file_identity(SOURCE / name, deadline)
        require(actual == expected, "source_identity:" + name)
        result[str(SOURCE / name)] = actual
    for path, expected in binding["external_files"].items():
        actual = file_identity(path, deadline)
        require(actual == expected, "external_source_identity:" + path)
        result[path] = actual
    return result


def safe_relative(name):
    require(isinstance(name, str) and name and "\x00" not in name, "relative_name")
    p = PurePosixPath(name)
    require(not p.is_absolute() and str(p) == name and all(x not in ("", ".", "..", ".git")
            for x in p.parts), "safe_relative_components")
    return p


def tree_identities(root, expected, deadline):
    root = Path(root)
    require(root.resolve(strict=True) == root and root.is_dir(), "canonical_tree_root")
    actual = {}
    total = 0
    def walk_error(exc):
        raise exc

    for directory, dirs, files in os.walk(root, followlinks=False, onerror=walk_error):
        check_time(deadline)
        for name in list(dirs):
            path = Path(directory) / name
            if path.is_symlink():
                dirs.remove(name)
                files.append(name)
        for name in sorted(files):
            path = Path(directory) / name
            rel = path.relative_to(root).as_posix()
            require(rel in expected, "unexpected_tree_member:" + rel)
            row = expected[rel]
            if row["mode"] == "120000":
                before = path.lstat()
                require(stat.S_ISLNK(before.st_mode), "expected_symlink")
                data = os.readlink(path).encode("utf-8", "strict")
                resolved = path.resolve(strict=True)
                require(resolved == root or root in resolved.parents,
                        "tree_symlink_resolved_containment:" + rel)
                check_time(deadline)
                require(stamp(path.lstat()) == stamp(before), "stable_symlink")
                observed = {"mode": "120000", "bytes": len(data), "sha256": sha256(data).hexdigest()}
            else:
                observed = file_identity(path, deadline)
                executable = bool(path.stat().st_mode & 0o111)
                observed["mode"] = "100755" if executable else "100644"
            require(observed == {k: row[k] for k in ("mode", "bytes", "sha256")}, "tree_bytes:" + rel)
            actual[rel] = observed
            total += observed["bytes"]
            require(len(actual) <= COUNT_LIMIT and total <= TREE_LIMIT, "whole_tree_bound")
    require(set(actual) == set(expected), "whole_tree_complete")
    check_time(deadline)
    return actual


def exact_patch(original, patch, target):
    lines = patch.decode("utf-8").splitlines(keepends=True)
    require(len(lines) >= 3 and lines[0].strip() == "--- a/" + target
            and lines[1].strip() == "+++ b/" + target, "patch_target")
    old = original.decode("utf-8").splitlines(keepends=True)
    out, cursor, index, hunks = [], 0, 2, 0
    while index < len(lines):
        match = re.fullmatch(r"@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@[^\n]*\n", lines[index])
        require(match is not None, "literal_hunk_header")
        old_start, old_count = int(match[1]), int(match[2] or 1)
        new_start, new_count = int(match[3]), int(match[4] or 1)
        position = old_start - (1 if old_count else 0)
        require(cursor <= position <= len(old), "literal_hunk_position")
        out.extend(old[cursor:position])
        cursor = position
        require(len(out) == new_start - (1 if new_count else 0), "literal_new_position")
        index += 1
        used_old = used_new = 0
        while index < len(lines) and not lines[index].startswith("@@ "):
            line = lines[index]
            require(line[0] in " +-", "patch_line_kind")
            if line[0] in " -":
                require(cursor < len(old) and old[cursor] == line[1:], "literal_hunk_old_bytes")
                cursor += 1
                used_old += 1
            if line[0] in " +":
                out.append(line[1:])
                used_new += 1
            index += 1
        require((used_old, used_new) == (old_count, new_count), "literal_hunk_lengths")
        hunks += 1
    require(hunks > 0, "nonempty_patch")
    return ("".join(out + old[cursor:])).encode("utf-8")


def blob_id(data):
    return sha1(b"blob " + str(len(data)).encode() + b"\0" + data).hexdigest()
