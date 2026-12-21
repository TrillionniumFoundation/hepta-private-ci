"""One create-only stdlib archive; verify every source byte and streamed tar member."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import stat
import tarfile
import time
import traceback

MANIFEST_SHA = "63991ac41fe09603f23cd1f4c6f4c356b2fa7f1f6a295cc18a5ca0883e3d03f0"
MEMBERS, SOURCE_BYTES = 878, 431958234


def check(ok, message):
    if not ok:
        raise ValueError(message)


def digest(stream):
    value, size = hashlib.sha256(), 0
    for chunk in iter(lambda: stream.read(1 << 20), b""):
        value.update(chunk)
        size += len(chunk)
    return dict(bytes=size, sha256=value.hexdigest())


def fingerprint(path):
    value = path.lstat()
    check(stat.S_ISREG(value.st_mode) and value.st_nlink == 1, "Single-link ordinary source file")
    return [value.st_dev, value.st_ino, value.st_size, value.st_mtime_ns, value.st_ctime_ns]


def inventory(root):
    result = {}
    for path in sorted(root.rglob("*")):
        check(not path.is_symlink(), "No linked member")
        if path.is_file():
            result[path.relative_to(root).as_posix()] = fingerprint(path)
        else:
            check(path.is_dir(), "No special source entry")
    return result


class HashReader:
    def __init__(self, stream):
        self.stream, self.hash, self.size = stream, hashlib.sha256(), 0

    def read(self, count=-1):
        chunk = self.stream.read(count)
        self.hash.update(chunk)
        self.size += len(chunk)
        return chunk

    def identity(self):
        return dict(bytes=self.size, sha256=self.hash.hexdigest())


def archive(args, record):
    root, output, receipt = (Path(value).absolute() for value in (args.root, args.output, args.receipt))
    check(all(not p.is_symlink() for target in (root, output, receipt) for p in (target, *target.parents)),
          "No linked root or destination components")
    check(root.is_dir() and not output.is_relative_to(root) and not receipt.is_relative_to(root),
          "Archive and receipt must be outside the original tree")
    output.parent.mkdir(parents=True, exist_ok=True)
    check(receipt.parent.is_dir(), "Preexisting owned receipt directory")
    partial = output.with_name(output.name + ".partial")
    check(not output.exists() and not partial.exists() and not receipt.exists(), "All output names create-only")
    check(shutil.disk_usage(output.parent).free >= SOURCE_BYTES + (64 << 20), "Archive disk reserve")
    data = (root / "MANIFEST.json").read_bytes()
    check(hashlib.sha256(data).hexdigest() == MANIFEST_SHA == args.manifest_sha256, "Fixed original manifest")
    manifest = json.loads(data)
    check(manifest["output_complete"] is True, "Original complete output")
    expected = dict(manifest["files"])
    check("MANIFEST.json" not in expected, "Original manifest excludes itself")
    expected["MANIFEST.json"] = dict(bytes=len(data), sha256=MANIFEST_SHA)
    check(len(expected) == MEMBERS and sum(x["bytes"] for x in expected.values()) == SOURCE_BYTES,
          "Exact 878-member 431958234-byte contract")
    for name in expected:
        path = Path(name)
        check(not path.is_absolute() and ".." not in path.parts, "Relative member name")
    before = inventory(root)
    check(set(before) == set(expected), "Complete original file inventory")
    record.update(original_manifest_sha256=MANIFEST_SHA, source_members=MEMBERS, source_bytes=SOURCE_BYTES,
                  raw_primary=str(root), partial_archive=str(partial), source_stat_before=before)
    with partial.open("xb") as destination:
        with tarfile.open(fileobj=destination, mode="w|xz", format=tarfile.PAX_FORMAT, preset=1) as bundle:
            for name, wanted in sorted(expected.items()):
                path = root / name
                check(fingerprint(path) == before[name], "Source stat before archive read")
                descriptor = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
                with os.fdopen(descriptor, "rb") as original:
                    observed = os.fstat(original.fileno())
                    check([observed.st_dev, observed.st_ino, observed.st_size, observed.st_mtime_ns,
                           observed.st_ctime_ns] == before[name], "Opened exact source")
                    reader = HashReader(original)
                    member = tarfile.TarInfo("formal_v1/" + name)
                    member.size, member.mode, member.mtime = wanted["bytes"], 0o600, 0
                    member.uid = member.gid = 0
                    member.uname = member.gname = ""
                    bundle.addfile(member, reader)
                    check(not original.read(1) and reader.identity() == wanted, "All original bytes while archiving")
                check(fingerprint(path) == before[name], "Source unchanged after archive read")
        destination.flush()
        os.fsync(destination.fileno())
    seen, verified_bytes = set(), 0
    with tarfile.open(partial, mode="r|xz") as bundle:
        for member in bundle:
            check(member.isfile() and member.name.startswith("formal_v1/"), "Only regular archived payloads")
            name = member.name[len("formal_v1/"):]
            check(name in expected and name not in seen, "No extra or duplicate archived member")
            stream = bundle.extractfile(member)
            check(stream is not None, "Readable regular archived member")
            with stream:
                actual = digest(stream)
            check(actual == expected[name] and member.size == actual["bytes"], "Complete decompressed member identity")
            seen.add(name)
            verified_bytes += actual["bytes"]
    check(seen == set(expected) and verified_bytes == SOURCE_BYTES, "Complete archive readback")
    check(inventory(root) == before, "Original member set and stat identities remain unchanged")
    with partial.open("rb") as stream:
        archive_identity = digest(stream)
    os.link(partial, output)
    partial.unlink()
    directory = os.open(output.parent, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(directory)
    finally:
        os.close(directory)
    record.update(archive=str(output), archive_identity=archive_identity, verified_members=len(seen),
                  verified_source_bytes=verified_bytes, source_unchanged=True, scientific_rerun=False,
                  metadata_normalization="Tar uid/gid/mtime=0; mode=0600; original file contents unchanged.",
                  passed=True, exit_code=0)


def main():
    parser = argparse.ArgumentParser()
    for name in ("root", "manifest-sha256", "output", "receipt"):
        parser.add_argument("--" + name, required=True)
    args = parser.parse_args()
    started = time.perf_counter()
    record = dict(schema="hepta.raw96.wholepath.archive-receipt.v1", passed=False, exit_code=1,
                  scientific_rerun=False, automatic_retry=False, raw_deleted=False)
    try:
        archive(args, record)
    except BaseException:
        record["error"] = traceback.format_exc()
    record["elapsed_seconds"] = time.perf_counter() - started
    try:
        with Path(args.receipt).open("x", encoding="utf-8") as stream:
            json.dump(record, stream, sort_keys=True, indent=2, allow_nan=False)
            stream.write("\n")
            stream.flush()
            os.fsync(stream.fileno())
    except BaseException:
        record.update(passed=False, exit_code=1, receipt_error=traceback.format_exc())
    print(json.dumps({key: value for key, value in record.items() if key != "source_stat_before"},
                     sort_keys=True, allow_nan=False), flush=True)
    return record["exit_code"]


if __name__ == "__main__":
    raise SystemExit(main())
