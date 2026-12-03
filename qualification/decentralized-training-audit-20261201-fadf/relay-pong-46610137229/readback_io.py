"""Bounded, read-only archive and Git-byte operations for fixed CI evidence."""

import hashlib
import io
import json
from pathlib import PurePosixPath
import subprocess
import zipfile

REPO = "TrillionniumFoundation/hepta-private-ci"
MAX_FILE = 32 * 1024 * 1024
MAX_EXPANDED = 128 * 1024 * 1024


def require(value, message):
    if not value:
        raise ValueError(message)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def blob(raw):
    return hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()


def unique_pairs(pairs):
    result = {}
    for key, value in pairs:
        require(key not in result, "duplicate JSON key")
        result[key] = value
    return result


def decoded(raw):
    def invalid(value):
        raise ValueError("non-finite JSON value: " + value)
    return json.loads(raw, object_pairs_hook=unique_pairs, parse_constant=invalid)


def save(path, value):
    with path.open("x", encoding="utf-8", newline="\n") as stream:
        json.dump(value, stream, indent=2, sort_keys=True, allow_nan=False)
        stream.write("\n")


def canonical(name):
    require(isinstance(name, str) and name and "\n" not in name and "\r" not in name,
            "invalid path name")
    path = PurePosixPath(name)
    require(not path.is_absolute() and ".." not in path.parts and "\\" not in name
            and path.as_posix() == name, "noncanonical path")
    return name


def unpack(raw, config):
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        infos = archive.infolist()
        require(len(infos) <= 4096 and len({item.filename for item in infos}) == len(infos),
                "archive count or duplicate path")
        require(sum(item.file_size for item in infos) <= MAX_EXPANDED, "expanded archive bound")
        files = {}
        for item in infos:
            canonical(item.filename.rstrip("/") if item.is_dir() else item.filename)
            require(item.file_size <= MAX_FILE and not item.flag_bits & 1, "member read bound")
            require((item.external_attr >> 16) & 0o170000 != 0o120000, "archive symlink")
            if not item.is_dir():
                files[item.filename] = archive.read(item)
    prefix = config["prefix"]
    manifest = decoded(files[prefix + "MANIFEST.json"])
    mapped, path_map = {}, {}
    for original, pin in manifest.items():
        name = original.replace("\\", "/") if config["kind"] == "session_windows" else original
        canonical(name)
        require(name not in mapped and name != "MANIFEST.json", "manifest path collision")
        require(type(pin["bytes"]) is int and 0 <= pin["bytes"] <= MAX_FILE
                and isinstance(pin["sha256"], str) and len(pin["sha256"]) == 64, "manifest pin")
        mapped[name], path_map[original] = pin, name
    expected = {prefix + name for name in mapped} | {prefix + "MANIFEST.json"}
    outer = config.get("outer_controls")
    if outer:
        expected.add(outer)
        require(files[outer] == files[prefix + "TEMP_CONTROLS.log"], "outer controls differ")
    require(set(files) == expected, "complete archive/manifest coverage")
    for name, pin in mapped.items():
        data = files[prefix + name]
        require(len(data) == pin["bytes"] and sha(data) == pin["sha256"],
                "manifest byte mismatch: " + name)
    return {name: files[prefix + name] for name in mapped}, manifest, path_map


def git(root, *args):
    return subprocess.check_output(["git", "--no-replace-objects", "-C", str(root), *args])


def tree(root, commit, paths=()):
    raw = git(root, "ls-tree", "-rz", "--full-tree", commit, "--", *paths)
    result = {}
    for entry in filter(None, raw.split(b"\0")):
        meta, raw_name = entry.split(b"\t", 1)
        mode, kind, oid = meta.decode("ascii").split()
        name = canonical(raw_name.decode("utf-8"))
        require(kind == "blob" and name not in result, "non-blob source tree or duplicate")
        result[name] = dict(mode=mode, git_blob=oid)
    return result


def source_bytes(root, entries):
    process = subprocess.Popen(["git", "--no-replace-objects", "-C", str(root), "cat-file", "--batch"],
                               stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    total = 0
    try:
        for name, item in sorted(entries.items()):
            process.stdin.write((item["git_blob"] + "\n").encode("ascii"))
            process.stdin.flush()
            header = process.stdout.readline().decode("ascii").strip().split()
            require(len(header) == 3 and header[:2] == [item["git_blob"], "blob"], "Git object identity")
            size = int(header[2])
            total += size
            require(0 <= size <= MAX_FILE and total <= 1024 * 1024 * 1024, "Git source read bound")
            raw = process.stdout.read(size)
            require(len(raw) == size and process.stdout.read(1) == b"\n" and blob(raw) == item["git_blob"],
                    "actual Git blob bytes")
            yield name, raw, item["mode"]
        process.stdin.close()
        require(process.wait(timeout=30) == 0, "Git object reader failed")
    finally:
        if process.poll() is None:
            process.kill()
            process.wait()
        process.stdout.close()
        process.stderr.close()
