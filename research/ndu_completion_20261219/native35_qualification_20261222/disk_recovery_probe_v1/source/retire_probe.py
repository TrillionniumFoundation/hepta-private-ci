"""Fixed read-only archive/source comparison; only new report files are written."""
from pathlib import Path, PurePosixPath
from hashlib import sha256
import base64
import gzip
import io
import json
import os
import stat
import sys
import tarfile
import time

ROOT = Path("/home/qian-qi/.cache/ndu-native35-retire-registry-probe-282018167c22-v1")
SOURCE = ROOT / "source_v1/retire_probe.py"
OUTPUT = ROOT / "probe_run_v1"
BASES = tuple(Path("/home/qian-qi/.cache/ndu-generation-worker-observed-path-validation-282018167c22-v" + str(n)) / "dependency_run_v1/cargo_home/registry" for n in (1, 5))
REGISTRY = "index.crates.io-1949cf8c6b5b557f"
CHUNK = 64 * 1024
READ_LIMIT = 8 * 1024 ** 3
ENTRY_LIMIT = 150000
OUTPUT_LIMIT = 32 * 1024 ** 2
REPORT_RESERVE = 1024 ** 2
ARCHIVE_LIMIT = 64 * 1024 ** 2
INFLATED_LIMIT = 128 * 1024 ** 2
FILE_LIMIT = 64 * 1024 ** 2
GENERATED_LIMIT = 4 * 1024 ** 2
GENERATED = {".cargo-ok", ".cargo-checksum.json"}
START = time.monotonic()
WORK_DEADLINE, FINAL_DEADLINE = START + 230, START + 238
COST = {"physical_read_bytes": 0, "expanded_read_bytes": 0, "read_calls": 0,
        "entries": 0, "filesystem_entries": 0, "tar_headers": 0, "stat_checks": 0,
        "written_bytes": 0, "write_calls": 0, "fsync_calls": 0}
LOGS, PACKAGES, ROOTS, CLEANUP = {}, [], [], []
CURRENT, OUTPUT_FD = None, None


def need(ok, message):
    if not ok:
        raise RuntimeError(message)


def clock(final=False):
    need(time.monotonic() <= (FINAL_DEADLINE if final else WORK_DEADLINE),
         "final_deadline" if final else "work_deadline")


def error(exc):
    return {"type": type(exc).__name__, "message": str(exc)[:4096]}


def encoded(value):
    return (json.dumps(value, ensure_ascii=True, sort_keys=True,
                       separators=(",", ":"), allow_nan=False) + "\n").encode("ascii")


def metadata(st):
    return [st.st_dev, st.st_ino, st.st_mode, st.st_uid, st.st_gid, st.st_nlink,
            st.st_size, str(st.st_mtime_ns), str(st.st_ctime_ns), st.st_blocks]


def inspect(path, expected=None, directory=False):
    clock()
    COST["stat_checks"] += 1
    need(COST["stat_checks"] <= 2000000, "stat_check_limit")
    st = path.lstat()
    need(path.resolve(strict=True) == path, "canonical_input_path")
    need(stat.S_ISDIR(st.st_mode) if directory else stat.S_ISREG(st.st_mode),
         "ordinary_directory" if directory else "ordinary_regular_file")
    if not directory:
        need(st.st_nlink == 1 and st.st_size >= 0, "single_link_regular_file")
    observed = metadata(st)
    need(expected is None or observed == expected, "input_metadata_changed:" + str(path))
    return observed


def add_entry(kind):
    COST["entries"] += 1
    COST[kind] += 1
    need(COST["entries"] <= ENTRY_LIMIT, "combined_filesystem_tar_entry_limit")


def read_block(stream, amount, expanded=False):
    clock()
    need(0 < amount <= CHUNK, "bounded_read_request")
    used = COST["physical_read_bytes"] + COST["expanded_read_bytes"]
    need(amount <= READ_LIMIT - used, "read_reservation_8GiB")
    COST["read_calls"] += 1
    need(COST["read_calls"] <= 1000000, "read_call_limit")
    raw = stream.read(amount)
    need(isinstance(raw, bytes) and len(raw) <= amount, "bounded_read_return")
    COST["expanded_read_bytes" if expanded else "physical_read_bytes"] += len(raw)
    return raw


def read_regular(path, expected=None, keep=False, limit=FILE_LIMIT):
    before = inspect(path, expected)
    need(before[6] <= limit, "regular_file_size_limit")
    digest, total, chunks = sha256(), 0, []
    fd = os.open(path, os.O_RDONLY | os.O_CLOEXEC | os.O_NOFOLLOW)
    with os.fdopen(fd, "rb", buffering=0) as stream:
        need(metadata(os.fstat(stream.fileno())) == before, "opened_exact_regular_inode")
        while total < before[6]:
            raw = read_block(stream, min(CHUNK, before[6] - total))
            need(raw, "unexpected_regular_eof")
            total += len(raw)
            digest.update(raw)
            if keep:
                chunks.append(raw)
        need(read_block(stream, 1) == b"", "regular_growth_eof")
        need(metadata(os.fstat(stream.fileno())) == before, "stable_open_file_metadata")
    inspect(path, before)
    return {"bytes": total, "sha256": digest.hexdigest()}, (b"".join(chunks) if keep else None), before


class NewLog:
    def __init__(self, name):
        need(name in {"SOURCE_MEMBERS.jsonl", "CARGO_GENERATED.jsonl", "PACKAGES.jsonl",
                      "RESULT.json", "MANIFEST.json"}, "fixed_output_name")
        self.path = OUTPUT / name
        need(OUTPUT_FD is not None, "owned_report_directory_open")
        self.fd = os.open(name, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_CLOEXEC |
                          os.O_NOFOLLOW, 0o600, dir_fd=OUTPUT_FD)
        self.bytes, self.lines, self.digest, self.closed = 0, 0, sha256(), False
        LOGS[name] = self

    def put(self, value, final=False):
        clock(final)
        raw = encoded(value)
        ceiling = OUTPUT_LIMIT if final else OUTPUT_LIMIT - REPORT_RESERVE
        need(len(raw) <= ceiling - COST["written_bytes"], "total_output_reservation_32MiB")
        position = 0
        while position < len(raw):
            clock(final)
            count = os.write(self.fd, raw[position:position + CHUNK])
            need(0 < count <= min(CHUNK, len(raw) - position), "owned_output_write")
            self.digest.update(raw[position:position + count])
            self.bytes += count
            COST["written_bytes"] += count
            COST["write_calls"] += 1
            position += count
        self.lines += 1

    def close(self):
        if not self.closed:
            try:
                os.fsync(self.fd)
                COST["fsync_calls"] += 1
            finally:
                os.close(self.fd)
                self.closed = True

    def identity(self):
        return {"bytes": self.bytes, "sha256": self.digest.hexdigest(),
                "records": self.lines, "closed": self.closed}


def child_names(path, before):
    result = []
    with os.scandir(path) as entries:
        for entry in entries:
            clock()
            add_entry("filesystem_entries")
            name = entry.name
            need(name not in ("", ".", "..") and "/" not in name and "\\" not in name and
                 len(name.encode("utf-8")) <= 255, "bounded_child_name")
            result.append(name)
    inspect(path, before, directory=True)
    return sorted(result)


def walk_package(path, root_index):
    dirs, files, pending = {}, {}, [("", path)]
    while pending:
        relative, directory = pending.pop()
        before = inspect(directory, directory=True)
        dirs[relative] = before
        for name in child_names(directory, before):
            child = directory / name
            local = (relative + "/" + name).lstrip("/")
            need(len(local.encode("utf-8")) <= 2048 and len(PurePosixPath(local).parts) <= 64,
                 "source_path_bound")
            st = child.lstat()
            COST["stat_checks"] += 1
            need(COST["stat_checks"] <= 2000000, "stat_check_limit")
            if stat.S_ISDIR(st.st_mode):
                pending.append((local, child))
            else:
                files[local] = {"metadata": inspect(child), "pin": None}
        inspect(directory, before, directory=True)
    need(files and len(files) <= 20000, "nonempty_bounded_source_package")
    return {"root": root_index, "name": path.name, "path": path, "directories": dirs,
            "files": files, "complete": False, "archive": None, "first_error": None,
            "source_set_sha256": None, "generated_raw_names": [], "records_complete": False}


def discover():
    for root_index, base in enumerate(BASES):
        src = base / "src"
        before = inspect(src, directory=True)
        need(child_names(src, before) == [REGISTRY], "single_fixed_registry_namespace")
        index = src / REGISTRY
        index_before = inspect(index, directory=True)
        row = {"root": str(src), "metadata": before, "registry_metadata": index_before,
               "package_count": 0, "regular_bytes": 0, "directory_bytes": before[6] + index_before[6],
               "allocated_512_blocks": before[9] + index_before[9],
               "discovery_complete": False, "final_metadata_equal": False}
        ROOTS.append(row)
        for name in child_names(index, index_before):
            need(name and all(c.isascii() and (c.isalnum() or c in "._+-") for c in name)
                 and name not in (".", ".."), "ordinary_package_basename")
            package = walk_package(index / name, root_index)
            PACKAGES.append(package)
            row["package_count"] += 1
            row["regular_bytes"] += sum(r["metadata"][6] for r in package["files"].values())
            row["directory_bytes"] += sum(m[6] for m in package["directories"].values())
            row["allocated_512_blocks"] += sum(m[9] for m in package["directories"].values())
            row["allocated_512_blocks"] += sum(r["metadata"][9] for r in package["files"].values())
        inspect(index, index_before, directory=True)
        inspect(src, before, directory=True)
        row["discovery_complete"] = True


def octal(raw):
    value = raw.rstrip(b"\0 ").lstrip(b" ")
    need(all(48 <= b <= 55 for b in value), "canonical_tar_octal")
    return int(value, 8) if value else 0


def pax_fields(raw):
    values, position = {}, 0
    allowed = {"path", "size", "mtime", "atime", "ctime", "uid", "gid",
               "uname", "gname", "comment", "hdrcharset"}
    while position < len(raw):
        space = raw.find(b" ", position, position + 12)
        need(space > position, "pax_length_field")
        digits = raw[position:space]
        need(digits.isdigit() and not digits.startswith(b"0"), "pax_positive_length")
        end = position + int(digits)
        need(space + 2 < end <= len(raw) and raw[end - 1:end] == b"\n", "pax_record_extent")
        field = raw[space + 1:end - 1]
        need(b"=" in field, "pax_key_value")
        key, value = field.split(b"=", 1)
        key, value = key.decode("ascii"), value.decode("utf-8")
        need(key in allowed and key not in values, "known_unique_nonlink_pax_key")
        values[key] = value
        position = end
    return values


def preflight_tar(data):
    need(len(data) >= 1024 and len(data) % 512 == 0, "whole_tar_blocks")
    at, metadata_chain, pending_size = 0, 0, None
    while at + 512 <= len(data):
        clock()
        header = data[at:at + 512]
        if header == b"\0" * 512:
            need(len(data) - at <= 1024 ** 2 and
                 data[at + 512:at + 1024] == b"\0" * 512 and
                 not any(data[at:]), "two_tar_ends_and_bounded_zero_trailer")
            need(metadata_chain == 0, "no_dangling_tar_metadata")
            return
        add_entry("tar_headers")
        need(octal(header[148:156]) == sum(header[:148]) + 8 * 32 + sum(header[156:]),
             "tar_header_checksum")
        size, kind = octal(header[124:136]), header[156:157]
        need(kind in (b"0", b"\0", b"5", b"x", b"g", b"L") and
             not header[157:257].rstrip(b"\0"), "no_tar_link_or_special_type")
        end = at + 512 + ((size + 511) // 512) * 512
        need(end <= len(data), "tar_payload_inside_archive")
        if kind in (b"x", b"g", b"L"):
            metadata_chain += 1
            need(metadata_chain <= 4 and size <= 1024 ** 2, "bounded_tar_metadata_chain")
            payload = data[at + 512:at + 512 + size]
            if kind in (b"x", b"g"):
                fields = pax_fields(payload)
                need(kind != b"g" or not ({"path", "size"} & fields.keys()), "global_pax_no_path_or_size")
                if "size" in fields:
                    need(fields["size"].isdigit() and len(fields["size"]) <= 10, "pax_size_decimal")
                    pending_size = int(fields["size"])
            else:
                need(payload.endswith(b"\0") and len(payload.rstrip(b"\0")) <= 2048,
                     "bounded_gnu_long_name")
        else:
            need(size <= FILE_LIMIT and (kind != b"5" or size == 0), "tar_regular_payload_bound")
            need(pending_size is None or pending_size == size, "pax_and_physical_size_agree")
            metadata_chain, pending_size = 0, None
        at = end
    raise RuntimeError("missing_complete_tar_end")


def inflate(raw):
    chunks, total = [], 0
    with gzip.GzipFile(fileobj=io.BytesIO(raw), mode="rb") as stream:
        while True:
            size = min(CHUNK, INFLATED_LIMIT + 1 - total)
            need(size > 0, "inflated_archive_limit")
            piece = read_block(stream, size, expanded=True)
            total += len(piece)
            need(total <= INFLATED_LIMIT, "inflated_archive_limit")
            if not piece:
                break
            chunks.append(piece)
    return b"".join(chunks)


def source_identity(package):
    digest = sha256()
    for relative, value in sorted(package["directories"].items()):
        digest.update(encoded(["d", relative, value]))
    for relative, value in sorted(package["files"].items()):
        digest.update(encoded(["f", relative, value["metadata"], value["pin"]]))
    return digest.hexdigest()


def compare_package(package):
    root_index, name, path = package["root"], package["name"], package["path"]
    archive = BASES[root_index] / "cache" / REGISTRY / (name + ".crate")
    archive_pin, raw, archive_metadata = read_regular(archive, keep=True, limit=ARCHIVE_LIMIT)
    package["archive"] = {"path": str(archive), "pin": archive_pin,
                          "metadata": archive_metadata, "second_full_hash_equal": False}
    data = inflate(raw)
    preflight_tar(data)
    seen, ordinary, allowed_dirs = set(), set(), {""}
    with tarfile.open(fileobj=io.BytesIO(data), mode="r:") as stream:
        for member in stream:
            clock()
            member_name = member.name.rstrip("/") if member.isdir() else member.name
            parts = PurePosixPath(member_name).parts
            need(member_name and not member_name.startswith("/") and
                 "\\" not in member_name and "\0" not in member_name and
                 "/".join(parts) == member_name and all(p not in ("", ".", "..") for p in parts) and
                 parts[0] == name and len(member_name.encode("utf-8")) <= 2304,
                 "canonical_archive_member_inside_package")
            need(member_name not in seen, "unique_archive_member")
            seen.add(member_name)
            need((member.isdir() or member.isfile()) and not member.issparse() and
                 not member.linkname and not member.mode & 0o7000, "ordinary_archive_member")
            relative = "/".join(parts[1:])
            for parent in PurePosixPath(relative).parents:
                allowed_dirs.add("" if str(parent) == "." else str(parent))
            if member.isdir():
                need(relative in package["directories"] and member.size == 0,
                     "archive_directory_present_in_source")
                allowed_dirs.add(relative)
                continue
            need(relative in package["files"] and relative not in ordinary and
                 0 <= member.size <= FILE_LIMIT and 0 <= member.offset_data and
                 member.offset_data + member.size <= len(data), "bounded_archive_file_in_source")
            expected = {"bytes": member.size,
                        "sha256": sha256(memoryview(data)[member.offset_data:
                                                         member.offset_data + member.size]).hexdigest()}
            actual, _, _ = read_regular(path / relative, package["files"][relative]["metadata"])
            need(actual == expected, "source_archive_content_mismatch:" + relative)
            package["files"][relative]["pin"] = actual
            ordinary.add(relative)
    need(ordinary and set(package["files"]) - ordinary <= GENERATED, "no_extra_non_cargo_file")
    need(set(package["directories"]) <= allowed_dirs, "no_extra_non_archive_directory")
    for relative in sorted(GENERATED & package["files"].keys()):
        record = package["files"][relative]
        pin, generated_raw, _ = read_regular(path / relative, record["metadata"], True, GENERATED_LIMIT)
        need(record["pin"] is None or record["pin"] == pin, "generated_file_archive_match")
        record["pin"] = pin
        LOGS["CARGO_GENERATED.jsonl"].put({"root": root_index, "package": name,
             "relative": relative, "pin": pin, "metadata": record["metadata"],
             "raw_base64": base64.b64encode(generated_raw).decode("ascii")})
        package["generated_raw_names"].append(relative)
    need(all(row["pin"] is not None for row in package["files"].values()), "all_source_content_pinned")
    del data, raw
    for relative, row in sorted(package["files"].items()):
        current, _, _ = read_regular(path / relative, row["metadata"])
        need(current == row["pin"], "second_source_full_hash_changed:" + relative)
    for relative, value in package["directories"].items():
        inspect(path / relative, value, directory=True)
    second, _, _ = read_regular(archive, archive_metadata, limit=ARCHIVE_LIMIT)
    need(second == archive_pin, "second_archive_full_hash_changed")
    package["archive"]["second_full_hash_equal"] = True
    package["source_set_sha256"] = source_identity(package)
    package["complete"] = True


def package_summary(package):
    return {"root": package["root"], "package": package["name"], "archive": package["archive"],
            "directory_count": len(package["directories"]), "file_count": len(package["files"]),
            "regular_bytes": sum(row["metadata"][6] for row in package["files"].values()),
            "allocated_512_blocks": sum(m[9] for m in package["directories"].values()) +
                                   sum(row["metadata"][9] for row in package["files"].values()),
            "source_set_sha256": package["source_set_sha256"],
            "generated_raw_names": package["generated_raw_names"],
            "locally_content_verified": package["complete"],
            "member_records_complete": package["records_complete"],
            "first_error": package["first_error"], "deletion_authorized": False}


def record_package(package):
    for relative, value in sorted(package["directories"].items()):
        LOGS["SOURCE_MEMBERS.jsonl"].put({"root": package["root"], "package": package["name"],
                                       "type": "directory", "relative": relative, "metadata": value})
    for relative, row in sorted(package["files"].items()):
        LOGS["SOURCE_MEMBERS.jsonl"].put({"root": package["root"], "package": package["name"],
             "type": "file", "relative": relative, "metadata": row["metadata"], "pin": row["pin"],
             "restore_from": "generated_raw" if relative in GENERATED else "archive_member"})
    package["records_complete"] = True
    LOGS["PACKAGES.jsonl"].put(package_summary(package))


def final_metadata():
    for package in PACKAGES:
        need(package["complete"] and package["records_complete"], "all_packages_fully_recorded")
        for relative, row in package["files"].items():
            inspect(package["path"] / relative, row["metadata"])
        for relative, value in package["directories"].items():
            inspect(package["path"] / relative, value, directory=True)
        inspect(Path(package["archive"]["path"]), package["archive"]["metadata"])
    for i, row in enumerate(ROOTS):
        inspect(BASES[i] / "src" / REGISTRY, row["registry_metadata"], directory=True)
        inspect(BASES[i] / "src", row["metadata"], directory=True)
        need(row["discovery_complete"], "both_discoveries_complete")
        digest = sha256()
        digest.update(encoded(["root", row["metadata"], row["registry_metadata"]]))
        for package in sorted((p for p in PACKAGES if p["root"] == i), key=lambda p: p["name"]):
            digest.update(encoded([package["name"], package["source_set_sha256"]]))
        row["source_set_sha256"] = digest.hexdigest()
        row["final_metadata_equal"] = True


def main():
    global CURRENT, OUTPUT_FD
    result = {"schema": "hepta.registry-source-readonly-probe.v1", "passed": False,
              "first_error": None, "cleanup_errors": CLEANUP, "roots": ROOTS,
              "discovered_packages": 0, "verified_and_recorded_packages": 0,
              "active_package": None, "source_before": None, "source_after": None,
              "deletion_authorized": False, "input_writes": 0,
              "model_calls": 0, "network_calls": 0,
              "python": {"executable": sys.executable, "version": sys.version},
              "scope": "ordinary names and exact content; metadata observations are not atomic",
              "restoration_scope": "archive members plus retained generated raw bytes; not original inode identities",
              "global_writer_absence_proved": False,
              "caps": {"read_bytes_including_expansion": READ_LIMIT, "combined_entries": ENTRY_LIMIT,
                       "output_bytes": OUTPUT_LIMIT, "work_seconds": 230, "final_seconds": 238,
                       "host_seconds": 240, "host_memory_bytes": 1024 ** 3,
                       "stat_checks": 2000000, "read_calls": 1000000,
                       "archive_bytes": ARCHIVE_LIMIT, "inflated_bytes": INFLATED_LIMIT,
                       "file_bytes": FILE_LIMIT, "generated_raw_bytes_per_file": GENERATED_LIMIT}}
    output_ready = False
    try:
        need(len(sys.argv) == 2 and len(sys.argv[1]) == 64 and
             all(c in "0123456789abcdef" for c in sys.argv[1]), "one_fixed_source_sha256")
        need(Path(__file__).absolute() == SOURCE, "fixed_probe_source_location")
        inspect(ROOT, directory=True)
        OUTPUT.mkdir(mode=0o700)
        output_ready = True
        output_metadata = inspect(OUTPUT, directory=True)
        OUTPUT_FD = os.open(OUTPUT, os.O_RDONLY | os.O_CLOEXEC | os.O_DIRECTORY | os.O_NOFOLLOW)
        need(metadata(os.fstat(OUTPUT_FD)) == output_metadata, "owned_report_directory_identity")
        source_pin, _, source_metadata = read_regular(SOURCE, limit=128 * 1024)
        result["source_before"] = {"pin": source_pin, "metadata": source_metadata}
        need(source_pin["sha256"] == sys.argv[1], "full_probe_source_sha256")
        for name in ("SOURCE_MEMBERS.jsonl", "CARGO_GENERATED.jsonl", "PACKAGES.jsonl"):
            NewLog(name)
        CURRENT = {"phase": "discover"}
        discover()
        result["discovered_packages"] = len(PACKAGES)
        for package in PACKAGES:
            CURRENT = {"root": package["root"], "package": package["name"], "phase": "compare"}
            try:
                compare_package(package)
                CURRENT["phase"] = "record_members"
                record_package(package)
            except BaseException as exc:
                package["first_error"] = error(exc)
                try:
                    LOGS["PACKAGES.jsonl"].put(package_summary(package), final=True)
                except BaseException as reporting_error:
                    CLEANUP.append({"phase": "partial_package_report", **error(reporting_error)})
                raise
            result["verified_and_recorded_packages"] += 1
        CURRENT = {"phase": "final_registered_metadata"}
        final_metadata()
        source_after, _, source_after_metadata = read_regular(SOURCE, source_metadata, limit=128 * 1024)
        result["source_after"] = {"pin": source_after, "metadata": source_after_metadata}
        need(source_after == source_pin, "source_full_bytes_before_after")
        result["passed"] = True
        CURRENT = None
    except BaseException as exc:
        result["first_error"] = error(exc)
    result["discovered_packages"] = len(PACKAGES)
    result["active_package"] = CURRENT
    for name in ("SOURCE_MEMBERS.jsonl", "CARGO_GENERATED.jsonl", "PACKAGES.jsonl"):
        if name in LOGS:
            try:
                LOGS[name].close()
            except BaseException as exc:
                CLEANUP.append({"phase": "close_" + name, **error(exc)})
    if CLEANUP:
        result["passed"] = False
        if result["first_error"] is None:
            result["first_error"] = {"type": "RuntimeError", "message": "report_cleanup_error"}
    result["cost_before_result_write"] = dict(COST)
    result["elapsed_seconds_before_result_write"] = time.monotonic() - START
    result["report_files_before_result"] = {k: v.identity() for k, v in LOGS.items()}
    terminal_error = None
    if output_ready:
        try:
            writer = NewLog("RESULT.json")
            writer.put(result, final=True)
            writer.close()
            manifest = NewLog("MANIFEST.json")
            manifest.put({"schema": "hepta.registry-source-readonly-probe.manifest.v1",
                          "files": {k: v.identity() for k, v in LOGS.items() if k != "MANIFEST.json"},
                          "cost_before_manifest_write": dict(COST),
                          "first_error": result["first_error"], "passed": result["passed"]}, final=True)
            manifest.close()
            clock(final=True)
            need(metadata(OUTPUT.lstat())[:2] == output_metadata[:2] and
                 OUTPUT.resolve(strict=True) == OUTPUT, "retained_owned_report_directory")
            os.fsync(OUTPUT_FD)
            COST["fsync_calls"] += 1
        except BaseException as exc:
            terminal_error = error(exc)
    for name, writer in LOGS.items():
        if not writer.closed:
            try:
                writer.close()
            except BaseException as exc:
                CLEANUP.append({"phase": "last_close_" + name, **error(exc)})
                if terminal_error is None:
                    terminal_error = error(exc)
    if OUTPUT_FD is not None:
        try:
            os.close(OUTPUT_FD)
        except BaseException as exc:
            if terminal_error is None:
                terminal_error = error(exc)
        OUTPUT_FD = None
    completed = result["passed"] and output_ready and terminal_error is None
    summary = {"passed": completed, "deletion_authorized": False,
               "verified_packages": result["verified_and_recorded_packages"],
               "discovered_packages": result["discovered_packages"],
               "first_error": result["first_error"], "terminal_error": terminal_error,
               "result": LOGS["RESULT.json"].identity() if "RESULT.json" in LOGS else None,
               "cost_after_reports": COST}
    sys.stdout.write(json.dumps(summary, sort_keys=True, allow_nan=False) + "\n")
    return 0 if completed else 1


if __name__ == "__main__":
    raise SystemExit(main())
