"""Byte-only deterministic packaging of 48 retained V3 originals; never rerun them."""
import time
START = time.monotonic_ns()
DEADLINE = time.monotonic() + 60
from hashlib import sha256
from pathlib import Path, PurePosixPath
import io
import json
import os
import stat
import sys
import tarfile

ROOT = Path("/home/qian-qi/.cache/ndu-hia-v3-complete-evidence-publication-282018167c22-v1")
OUTPUT = ROOT / "package_v1"
PART = 98304
LIMIT = 8 * 1024 ** 2


def need(ok, rule):
    if not ok:
        raise RuntimeError(rule)


def deadline():
    need(time.monotonic() < DEADLINE, "byte_pack_deadline")


def stamp(s):
    return (s.st_dev, s.st_ino, s.st_mode, s.st_nlink, s.st_size,
            s.st_mtime_ns, s.st_ctime_ns)


def read_file(path, limit=LIMIT):
    deadline()
    path = Path(path)
    need(path.resolve(strict=True) == path, "canonical_file")
    before = path.lstat()
    need(stat.S_ISREG(before.st_mode) and before.st_nlink == 1 and before.st_size <= limit,
         "bounded_single_regular_file")
    with path.open("rb") as stream:
        need(stamp(os.fstat(stream.fileno())) == stamp(before), "opened_file_identity")
        data = stream.read(limit + 1)
        need(stamp(os.fstat(stream.fileno())) == stamp(before), "read_file_identity")
    need(len(data) == before.st_size and stamp(path.lstat()) == stamp(before), "stable_file")
    deadline()
    return data, {"bytes": len(data), "sha256": sha256(data).hexdigest()}


def write_new(path, raw):
    deadline()
    with Path(path).open("xb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    deadline()


def write_json(path, value):
    write_new(path, (json.dumps(value, sort_keys=True, separators=(",", ":")) + "\n").encode())


def main():
    need(len(sys.argv) == 2, "one_actual_pack_binding_SHA256")
    binding_raw, binding_pin = read_file(ROOT / "PACK_BINDINGS.json", 65536)
    need(binding_pin["sha256"] == sys.argv[1], "root_bound_pack_inputs")
    binding = json.loads(binding_raw)
    need(binding["root"] == str(ROOT), "fixed_package_root")
    for path, expected in binding["files"].items():
        need(read_file(path)[1] == expected, "source_or_python_identity:" + path)
    raw, pin = read_file(ROOT / "INPUT_BINDINGS.json", 65536)
    need(pin == binding["files"][str(ROOT / "INPUT_BINDINGS.json")], "original_binding_identity")
    inputs = json.loads(raw)
    source = Path(inputs["root"])
    expected = inputs["files"]
    need(len(expected) == inputs["files_count"] == 48 and inputs["bytes"] == 3035794,
         "fixed_48_originals")
    OUTPUT.mkdir(mode=0o700)
    result = {"schema": "ndu.hia.v3-evidence-byte-pack.v1", "passed": False,
              "first_error": None, "scientific_execution": False, "original_files_changed": False}
    try:
        for sub in ("materialization_v1/commands", "qualification_run_v2/commands"):
            actual = set()
            for path in (source / sub).iterdir():
                need(path.is_file() and not path.is_symlink(), "command_member_regular")
                actual.add(path.relative_to(source).as_posix())
            need(actual == {name for name in expected if name.startswith(sub + "/")},
                 "complete_original_command_inventory")
        before = {}
        originals = {}
        for name in sorted(expected):
            p = PurePosixPath(name)
            need(not p.is_absolute() and str(p) == name and ".." not in p.parts, "relative_member")
            data, identity = read_file(source / name, 2 * 1024 ** 2)
            need(identity == expected[name], "original_bytes:" + name)
            before[name] = identity
            originals[name] = data
        need(sum(row["bytes"] for row in before.values()) == inputs["bytes"], "complete_original_bytes")
        archive = OUTPUT / "complete_originals.tar.xz"
        with archive.open("xb") as stream:
            with tarfile.open(fileobj=stream, mode="w:xz", format=tarfile.USTAR_FORMAT, preset=6) as tar:
                for name, data in originals.items():
                    deadline()
                    member = tarfile.TarInfo(name)
                    member.size, member.mode, member.mtime = len(data), 0o600, 0
                    member.uid = member.gid = 0
                    member.uname = member.gname = ""
                    tar.addfile(member, io.BytesIO(data))
            stream.flush()
            os.fsync(stream.fileno())
        archive_raw, archive_pin = read_file(archive)
        members = {}
        with tarfile.open(archive, "r:xz") as tar:
            for member in tar:
                deadline()
                need(member.isfile() and member.name in expected and member.name not in members,
                     "exact_tar_regular_inventory")
                need(member.size == expected[member.name]["bytes"], "tar_member_length")
                stream = tar.extractfile(member)
                need(stream is not None, "tar_member_stream")
                with stream:
                    data = stream.read(member.size + 1)
                identity = {"bytes": len(data), "sha256": sha256(data).hexdigest()}
                need(identity == expected[member.name], "tar_full_member_SHA256")
                members[member.name] = identity
        need(members == expected, "all_48_original_tar_members")
        (OUTPUT / "parts").mkdir(mode=0o700)
        parts = []
        joined = sha256()
        total = 0
        for index, offset in enumerate(range(0, len(archive_raw), PART)):
            name = "parts/complete_originals.%04d.bin" % index
            write_new(OUTPUT / name, archive_raw[offset:offset + PART])
            data, identity = read_file(OUTPUT / name, PART)
            joined.update(data)
            total += len(data)
            parts.append({"path": name, **identity})
        need({"bytes": total, "sha256": joined.hexdigest()} == archive_pin, "exact_archive_reassembly")
        for name in expected:
            need(read_file(source / name, 2 * 1024 ** 2)[1] == before[name], "original_after:" + name)
        for path, identity in binding["files"].items():
            need(read_file(path)[1] == identity, "source_after:" + path)
        need(read_file(ROOT / "PACK_BINDINGS.json", 65536)[1] == binding_pin, "pack_binding_after")
        write_new(OUTPUT / "MATERIALIZATION_RESULT.json", originals["materialization_v1/RESULT.json"])
        write_new(OUTPUT / "QUALIFICATION_RESULT.json", originals["qualification_run_v2/RESULT.json"])
        write_json(OUTPUT / "ARCHIVE_MANIFEST.json", {"schema": "ndu.hia.originals-tar.v1",
            "archive": {"path": archive.name, **archive_pin}, "members": members,
            "raw_command_streams_preserved": True, "no_extraction_or_array_decode": True})
        write_json(OUTPUT / "PARTS.json", {"archive": archive_pin, "chunk_bytes": PART,
            "parts": parts, "order": "ascending listed index; concatenate raw bytes",
            "whole_archive_retained_on_ROG_not_in_Git_group": True})
        result.update(passed=True, original_files=48, original_bytes=inputs["bytes"],
            archive=archive_pin, parts=len(parts), all_input_identities_unchanged=True,
            elapsed_ns_before_result=time.monotonic_ns() - START,
            scope="byte packaging only; original H/child scientific interpretation is unchanged")
    except BaseException as exc:
        result["first_error"] = {"type": type(exc).__name__, "message": str(exc)}
    write_json(OUTPUT / "BYTE_RESULT.json", result)
    if result["passed"]:
        public = {}
        for path in sorted(OUTPUT.rglob("*")):
            if path.is_file() and path.name != "complete_originals.tar.xz":
                public[path.relative_to(OUTPUT).as_posix()] = read_file(path)[1]
        write_json(OUTPUT / "PUBLIC_MANIFEST.json", {"files": public,
            "excludes_this_manifest": True, "full_archive_on_ROG": "complete_originals.tar.xz",
            "original_H_projection": "root publishes original authoritative H receipts separately"})
    directory = os.open(OUTPUT, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        os.fsync(directory)
    finally:
        os.close(directory)
    print(json.dumps({"passed": result["passed"], "original_files": result.get("original_files"),
                      "output": str(OUTPUT)}), flush=True)
    deadline()
    return 0 if result["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
