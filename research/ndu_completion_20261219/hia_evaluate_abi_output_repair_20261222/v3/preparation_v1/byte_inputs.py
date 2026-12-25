"""Byte identities and exact patching for one isolated fixed-parent qualification."""
from hashlib import sha1, sha256
from pathlib import Path, PurePosixPath
import json
import os
import re
import stat
import time

ROOT = Path("/home/qian-qi/.cache/ndu-hia-evaluate-abi-output-repair-282018167c22-v3")
COMMIT = "17a779bd834e64f50acdef296e2813e9d23daea1"
URL = "https://github.com/TrillionniumFoundation/Hepta.git"
PYTHON = Path("/usr/bin/python3.14")
GIT = Path("/usr/bin/git")
TOOL_PINS = {
    str(PYTHON): [7477160, "52e0a13e60a981d8c4b6478be2ba5176f69da07948a056bf49cf6f077e30cb41"],
    str(GIT): [4551864, "d568b97d259381d6dc350a67339e62f1043b8136a08783e1a956e0b80907aac7"],
}
TREE_LIMIT = 1024 ** 3
FILE_LIMIT = 64 * 1024 ** 2
COUNT_LIMIT = 100000
METADATA_LIMIT = 32 * 1024 ** 2


def require(ok, rule):
    if not ok:
        raise RuntimeError(rule)


def check_time(deadline):
    require(time.monotonic() < deadline, "absolute_deadline")


def stamp(st):
    return (st.st_dev, st.st_ino, st.st_mode, st.st_nlink, st.st_size,
            st.st_mtime_ns, st.st_ctime_ns)


def file_identity(path, deadline, limit=FILE_LIMIT):
    check_time(deadline)
    path = Path(path)
    require(path.resolve(strict=True) == path, "canonical_file")
    before = path.lstat()
    require(stat.S_ISREG(before.st_mode) and before.st_nlink == 1, "single_regular_file")
    require(before.st_size <= limit, "file_size_bound")
    digest = sha256()
    size = 0
    with path.open("rb") as stream:
        require(stamp(os.fstat(stream.fileno())) == stamp(before), "opened_identity")
        while block := stream.read(1024 * 1024):
            check_time(deadline)
            size += len(block)
            require(size <= limit, "stream_size_bound")
            digest.update(block)
        require(stamp(os.fstat(stream.fileno())) == stamp(before), "read_identity")
    require(stamp(path.lstat()) == stamp(before) and size == before.st_size, "after_identity")
    check_time(deadline)
    return {"bytes": size, "sha256": digest.hexdigest()}


def write_new(path, data):
    path = Path(path)
    with path.open("xb") as stream:
        stream.write(data)
        stream.flush()
        os.fsync(stream.fileno())
    directory = os.open(path.parent, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        os.fsync(directory)
    finally:
        os.close(directory)


def write_json(path, value):
    raw = (json.dumps(value, sort_keys=True, separators=(",", ":")) + "\n").encode()
    require(len(raw) <= METADATA_LIMIT, "metadata_output_size_bound")
    write_new(path, raw)


def safe_relative(name):
    require(isinstance(name, str) and name and "\x00" not in name, "relative_name")
    p = PurePosixPath(name)
    require(not p.is_absolute() and str(p) == name and all(x not in ("", ".", "..", ".git")
            for x in p.parts), "safe_relative_components")
    return p


def source_identities(bindings, deadline):
    require(bindings["parent_commit"] == COMMIT and bindings["root"] == str(ROOT), "source_binding_root")
    result = {}
    for group in ("preparation_v1", "source_v1", "tests_v1"):
        observed = set()
        for directory, dirs, files in os.walk(ROOT / group, followlinks=False):
            check_time(deadline)
            require(not any((Path(directory) / name).is_symlink() for name in dirs), "source_directory_symlink")
            observed.update((Path(directory) / name).relative_to(ROOT).as_posix()
                            for name in files if name.endswith(".py"))
        expected_python = {name for name in bindings["files"] if name.startswith(group + "/")
                           and name.endswith(".py")}
        require(observed == expected_python, "complete_python_input_set:" + group)
    for name, expected in bindings["files"].items():
        safe_relative(name)
        actual = file_identity(ROOT / name, deadline)
        require(actual == expected, "source_identity:" + name)
        result[name] = actual
    for name, expected in TOOL_PINS.items():
        actual = file_identity(Path(name), deadline)
        require(actual == {"bytes": expected[0], "sha256": expected[1]}, "tool_identity:" + name)
        result[name] = actual
    return result


def tree_identities(root, expected, deadline):
    root = Path(root)
    require(root.resolve(strict=True) == root and root.is_dir(), "canonical_tree_root")
    actual = {}
    total = 0
    for directory, dirs, files in os.walk(root, followlinks=False):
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
