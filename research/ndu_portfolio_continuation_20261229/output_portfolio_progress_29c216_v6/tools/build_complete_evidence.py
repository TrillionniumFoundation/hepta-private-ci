"""Create a complete content-addressed archive without modifying any source."""
import argparse
import hashlib
import io
import json
import os
from pathlib import Path
import resource
import stat
import zipfile

MAX_FILE = 64 << 20
MAX_TOTAL = 512 << 20
MAX_FILES = 4096


def need(ok, message):
    if ok is not True:
        raise ValueError(message)


def pin(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def token(s):
    return [s.st_dev, s.st_ino, s.st_size, s.st_mtime_ns, s.st_ctime_ns,
            s.st_mode, s.st_uid, s.st_gid, s.st_nlink]


def whole(path):
    need(path.is_absolute() and path == path.resolve(), "canonical source path")
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    try:
        before = os.fstat(fd)
        need(stat.S_ISREG(before.st_mode) and before.st_nlink == 1
             and 0 <= before.st_size <= MAX_FILE, "bounded regular single-link source")
        chunks, remaining = [], MAX_FILE + 1
        while remaining:
            block = os.read(fd, min(65536, remaining))
            if not block:
                break
            chunks.append(block)
            remaining -= len(block)
        raw = b"".join(chunks)
        need(len(raw) == before.st_size and token(before) == token(os.fstat(fd))
             == token(path.lstat()), "complete stable source read")
        return raw, token(before)
    finally:
        os.close(fd)


def write_new(path, raw):
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    try:
        view = memoryview(raw)
        while view:
            count = os.write(fd, view)
            need(count > 0, "write progress")
            view = view[count:]
        os.fsync(fd)
    finally:
        os.close(fd)
    need(whole(path)[0] == raw, "whole created-file readback")


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--spec", required=True)
    p.add_argument("--out", required=True)
    args = p.parse_args()
    resource.setrlimit(resource.RLIMIT_CPU, (90, 120))
    resource.setrlimit(resource.RLIMIT_AS, (768 << 20, 768 << 20))
    resource.setrlimit(resource.RLIMIT_FSIZE, (256 << 20, 256 << 20))
    spec_path, out = Path(args.spec), Path(args.out)
    spec_raw, spec_token = whole(spec_path)
    spec = json.loads(spec_raw)
    need(spec["schema"] == "hepta-complete-evidence-spec-v1" and type(spec["entries"]) is list,
         "archive specification")
    need(out.is_absolute() and out == out.resolve() and not out.exists(), "new output directory")
    logical, directories, objects, total = {}, [], {}, 0
    for entry in spec["entries"]:
        label, source = entry["label"], Path(entry["source"])
        need(type(label) is str and label and "/" not in label and "\\" not in label
             and label not in (".", ".."), "one-component logical prefix")
        need(source.is_absolute() and source == source.resolve() and source.exists()
             and not source.is_symlink() and out != source and source not in out.parents
             and out not in source.parents, "disjoint source and output")
        if source.is_file():
            paths = [source]
        else:
            paths = sorted(source.rglob("*"))
            directories.append(label)
        for path in paths:
            need(not path.is_symlink(), "no source symlinks")
            relative = path.name if source.is_file() else path.relative_to(source).as_posix()
            name = label + "/" + relative
            if path.is_dir():
                directories.append(name)
                continue
            need(name not in logical and len(logical) < MAX_FILES, "finite unique logical files")
            raw, state = whole(path)
            identity = pin(raw)
            total += len(raw)
            need(total <= MAX_TOTAL, "logical byte cap")
            object_name = "objects/" + identity["sha256"]
            if object_name in objects:
                need(objects[object_name] == raw, "deduplicated whole bytes equal")
            else:
                objects[object_name] = raw
            logical[name] = {"source": str(path), "pin": identity, "captured_token": state,
                             "object": object_name}
    manifest = {"schema": "hepta-complete-content-addressed-originals-v1",
                "specification": pin(spec_raw), "directories": sorted(set(directories)),
                "logical_files": logical, "logical_file_count": len(logical),
                "logical_bytes": total, "object_count": len(objects),
                "object_bytes": sum(map(len, objects.values())),
                "reconstruction": "Each logical file is the complete unmodified bytes of its named object.",
                "mathematical_calls": 0, "source_mutations": 0}
    manifest_raw = (json.dumps(manifest, sort_keys=True, indent=2) + "\n").encode()
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as z:
        for name, raw in [("MANIFEST.json", manifest_raw)] + sorted(objects.items()):
            info = zipfile.ZipInfo(name, (1980, 1, 1, 0, 0, 0))
            info.create_system = 3
            info.external_attr = (stat.S_IFREG | 0o600) << 16
            info.compress_type = zipfile.ZIP_DEFLATED
            z.writestr(info, raw, compress_type=zipfile.ZIP_DEFLATED, compresslevel=6)
    archive_raw = buffer.getvalue()
    need(len(archive_raw) <= MAX_FILE, "archive readback file cap")
    with zipfile.ZipFile(io.BytesIO(archive_raw)) as z:
        need(z.testzip() is None and set(z.namelist()) == set(objects) | {"MANIFEST.json"},
             "complete archive CRC and namespace")
        need(z.read("MANIFEST.json") == manifest_raw, "exact manifest in archive")
        for name, raw in objects.items():
            need(z.read(name) == raw, "complete object CRC SHA EOF")
    for row in logical.values():
        raw, state = whole(Path(row["source"]))
        need(pin(raw) == row["pin"] and state == row["captured_token"], "all source bytes stable after archive")
    need(whole(spec_path) == (spec_raw, spec_token), "unchanged specification")
    out.mkdir(mode=0o700)
    write_new(out / "MANIFEST.json", manifest_raw)
    write_new(out / "COMPLETE_ORIGINALS.zip", archive_raw)
    result = {"schema": "hepta-complete-evidence-build-v1", "passed": True,
              "archive": pin(archive_raw), "manifest": pin(manifest_raw),
              "logical_files": len(logical), "logical_bytes": total,
              "unique_objects": len(objects), "unique_bytes": sum(map(len, objects.values())),
              "complete_CRC_SHA_EOF": True, "all_sources_stable": True,
              "source_mutations": 0, "mathematical_calls": 0}
    result_raw = (json.dumps(result, sort_keys=True, indent=2) + "\n").encode()
    write_new(out / "BUILD_RESULT.json", result_raw)
    fd = os.open(out, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)
    print(json.dumps(result, sort_keys=True))


if __name__ == "__main__":
    main()
