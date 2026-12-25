"""Explicitly authorized removal of fixed, independently rechecked registry source packages."""
from pathlib import Path, PurePosixPath
from hashlib import sha256
import base64
import json
import os
import stat
import sys
import time

ROOT = Path("/home/qian-qi/.cache/ndu-native35-retire-registry-apply-282018167c22-v1")
SOURCE = ROOT / "source_v1/retire_apply.py"
REGISTRY = "index.crates.io-1949cf8c6b5b557f"
BASES = {n: Path("/home/qian-qi/.cache/ndu-generation-worker-observed-path-validation-282018167c22-v" + str(n)) / "dependency_run_v1/cargo_home/registry" for n in (1, 5)}
PROOFS = {n: Path("/home/qian-qi/.cache/ndu-native35-retire-registry-probe-282018167c22-v" + str(v)) / "probe_run_v1" for n, v in ((1, 1), (5, 2))}
REPORT_NAMES = ("SOURCE_MEMBERS.jsonl", "CARGO_GENERATED.jsonl", "PACKAGES.jsonl", "RESULT.json", "MANIFEST.json")
GENERATED = {".cargo-ok", ".cargo-checksum.json"}
READ_LIMIT, OUTPUT_LIMIT, RESERVED = 8 * 1024 ** 3, 32 * 1024 ** 2, 1024 ** 2
CHUNK, FILE_LIMIT, REPORT_LIMIT = 65536, 64 * 1024 ** 2, 32 * 1024 ** 2
LIMITS = {"host_seconds": 240, "work_seconds": 230, "final_seconds": 238,
          "host_memory_bytes": 1024 ** 3, "cpu_quota_percent": 100,
          "read_bytes": READ_LIMIT, "output_bytes": OUTPUT_LIMIT,
          "combined_report_rows_and_directory_names": 150000,
          "metadata_checks": 2000000, "read_calls": 1000000, "fsync_calls": 1000000,
          "selected_packages": 4096, "mutation_calls": 150000}
START = time.monotonic()
COST = {"read_bytes": 0, "read_calls": 0, "entries": 0, "metadata_checks": 0,
        "written_bytes": 0, "write_calls": 0, "fsync_calls": 0}
STATE = {"phase": "startup", "first_error": None, "cleanup_errors": [], "pending": None,
         "namespace_calls_attempted": 0, "namespace_calls_returned": 0,
         "confirmed_operations": 0, "removed_regular_files": 0, "removed_directories": 0,
         "removed_logical_file_bytes": 0, "removed_file_512_blocks": 0}
OUT_FD, OUTPUT = None, None
LOGS, INPUTS, PACKAGES, DIR_NOW = {}, {}, [], {}
CONTEXT = {}


def need(ok, message):
    if not ok:
        raise RuntimeError(message)


def clock(final=False):
    need(time.monotonic() - START <= LIMITS["final_seconds" if final else "work_seconds"],
         "final_deadline" if final else "work_deadline")


def err(exc):
    return {"type": type(exc).__name__, "message": str(exc)[:4096]}


def encode(value):
    return (json.dumps(value, ensure_ascii=True, sort_keys=True, separators=(",", ":"),
                       allow_nan=False) + "\n").encode("ascii")


def strict_object(pairs):
    result = {}
    for key, value in pairs:
        need(key not in result, "duplicate_json_key")
        result[key] = value
    return result


def reject_constant(value):
    raise RuntimeError("nonfinite_json:" + value)


def parse(raw):
    return json.loads(raw, object_pairs_hook=strict_object, parse_constant=reject_constant)


def hexword(value, size=64):
    return isinstance(value, str) and len(value) == size and all(c in "0123456789abcdef" for c in value)


def pin(value, limit=FILE_LIMIT):
    need(type(value) is dict and set(value) == {"bytes", "sha256"} and
         type(value["bytes"]) is int and 0 <= value["bytes"] <= limit and
         hexword(value["sha256"]), "bounded_exact_pin")
    return value


def stamp(st):
    return [st.st_dev, st.st_ino, st.st_mode, st.st_uid, st.st_gid, st.st_nlink,
            st.st_size, str(st.st_mtime_ns), str(st.st_ctime_ns), st.st_blocks]


def metadata(st, expected=None, directory=False):
    clock()
    COST["metadata_checks"] += 1
    need(COST["metadata_checks"] <= LIMITS["metadata_checks"], "metadata_check_limit")
    need(stat.S_ISDIR(st.st_mode) if directory else stat.S_ISREG(st.st_mode),
         "ordinary_directory" if directory else "ordinary_file")
    need(directory or st.st_nlink == 1, "single_link_source_or_archive")
    value = stamp(st)
    need(expected is None or value == expected, "metadata_changed")
    return value


def inspect(path, expected=None, directory=False):
    need(path.resolve(strict=True) == path, "canonical_path_without_symlink")
    return metadata(path.lstat(), expected, directory)


def charge_entry():
    COST["entries"] += 1
    need(COST["entries"] <= LIMITS["combined_report_rows_and_directory_names"],
         "combined_entry_limit")


def read_fd(fd, expected, keep=False, limit=FILE_LIMIT):
    metadata(os.fstat(fd), expected)
    need(expected[6] <= limit, "bounded_file_length")
    total, digest, pieces = 0, sha256(), []
    while True:
        clock()
        request = min(CHUNK, expected[6] - total) if total < expected[6] else 1
        need(request <= READ_LIMIT - COST["read_bytes"], "read_budget_reservation")
        COST["read_calls"] += 1
        need(COST["read_calls"] <= LIMITS["read_calls"], "read_call_limit")
        raw = os.read(fd, request)
        COST["read_bytes"] += len(raw)
        need(len(raw) <= request, "read_return_bound")
        if total == expected[6]:
            need(not raw, "file_growth_after_declared_size")
            break
        need(raw, "unexpected_file_eof")
        total += len(raw)
        digest.update(raw)
        if keep:
            pieces.append(raw)
    metadata(os.fstat(fd), expected)
    return {"bytes": total, "sha256": digest.hexdigest()}, b"".join(pieces) if keep else None


def close_fds(fds, primary=None):
    first = None
    for fd in fds:
        if fd is None:
            continue
        try:
            os.close(fd)
        except BaseException as exc:
            STATE["cleanup_errors"].append({"phase": "close_fd_once", **err(exc)})
            if first is None:
                first = exc
    if first is not None and primary is None:
        raise first


def read_file(path, expected=None, keep=False, limit=FILE_LIMIT):
    before = inspect(path, expected)
    fd = os.open(path, os.O_RDONLY | os.O_CLOEXEC | os.O_NOFOLLOW)
    failure = None
    try:
        observed, raw = read_fd(fd, before, keep, limit)
    except BaseException as exc:
        failure = exc
        raise
    finally:
        close_fds([fd], failure)
    inspect(path, before)
    return observed, raw, before


def sync(fd):
    clock(final=True)
    COST["fsync_calls"] += 1
    need(COST["fsync_calls"] <= LIMITS["fsync_calls"], "fsync_call_limit")
    os.fsync(fd)


class Log:
    def __init__(self, name):
        need(name in ("VALIDATION.json", "JOURNAL.jsonl", "RESULT.json", "MANIFEST.json"),
             "fixed_output_file")
        self.fd = os.open(name, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW |
                          os.O_CLOEXEC, 0o600, dir_fd=OUT_FD)
        self.bytes, self.records, self.digest, self.closed = 0, 0, sha256(), False
        self.close_attempted = False
        LOGS[name] = self

    def put(self, value, final=False, durable=False):
        clock(final)
        raw = encode(value)
        need(len(raw) <= OUTPUT_LIMIT - (0 if final else RESERVED) - COST["written_bytes"],
             "output_budget_reservation")
        at = 0
        while at < len(raw):
            clock(final)
            count = os.write(self.fd, raw[at:at + CHUNK])
            need(0 < count <= min(CHUNK, len(raw) - at), "partial_write_accounted")
            self.digest.update(raw[at:at + count])
            self.bytes += count
            COST["written_bytes"] += count
            COST["write_calls"] += 1
            at += count
        self.records += 1
        if durable:
            sync(self.fd)

    def close(self):
        if not self.close_attempted:
            self.close_attempted, failure = True, None
            try:
                sync(self.fd)
            except BaseException as exc:
                failure = exc
                raise
            finally:
                close_fds([self.fd], failure)
                self.closed = True

    def identity(self):
        return {"bytes": self.bytes, "sha256": self.digest.hexdigest(),
                "records": self.records, "closed": self.closed}


def read_bound(path, expected, label, limit=REPORT_LIMIT):
    observed, raw, before = read_file(path, keep=True, limit=limit)
    need(observed == expected, "exact_input_pin:" + label)
    INPUTS[label] = {"path": str(path), "pin": observed, "metadata": before}
    return raw


def rows(raw):
    for number, line in enumerate(raw.splitlines(keepends=True), 1):
        clock()
        charge_entry()
        need(line.endswith(b"\n") and line.strip(), "complete_nonempty_jsonl_line")
        yield number, parse(line)


def basename(name):
    return isinstance(name, str) and 0 < len(name) <= 255 and name not in (".", "..") and all(
        c.isascii() and (c.isalnum() or c in "._+-") for c in name)


def relative_name(value, allow_empty=False):
    need(isinstance(value, str) and (value or allow_empty), "relative_name_type")
    if not value:
        return
    parts = PurePosixPath(value).parts
    need(not value.startswith("/") and "\\" not in value and "\0" not in value and
         "/".join(parts) == value and all(p not in ("", ".", "..") for p in parts) and
         len(parts) <= 64 and len(value.encode("utf-8")) <= 2048, "safe_source_relative_name")


def original_stamp(value, directory):
    need(type(value) is list and len(value) == 10, "exact_stat_shape")
    need(all(type(value[i]) is int and value[i] >= 0 for i in (0, 1, 2, 3, 4, 5, 6, 9)),
         "integer_stat_fields")
    need(all(type(value[i]) is str and len(value[i]) <= 24 and
             value[i].lstrip("-").isdigit() for i in (7, 8)), "bounded_time_fields")
    need(stat.S_ISDIR(value[2]) if directory else stat.S_ISREG(value[2]), "stat_type")
    need(directory or value[5] == 1, "recorded_single_link")
    return value


def authorize(version, source_sha, authority_sha):
    auth_path = ROOT / ("transport_v1/AUTH_V" + str(version) + ".json")
    auth_pin, raw, auth_meta = read_file(auth_path, keep=True, limit=1024 ** 2)
    need(auth_pin["sha256"] == authority_sha, "root_authority_full_hash")
    INPUTS["authority"] = {"path": str(auth_path), "pin": auth_pin, "metadata": auth_meta}
    auth = parse(raw)
    keys = {"schema", "approved", "source_pin", "source_publication", "root_version",
            "output_root", "probe_source_pin", "probe_publication", "probe_h",
            "probe_expected_result", "report_pins", "selected_packages", "selected_count",
            "acknowledgements", "limits"}
    need(type(auth) is dict and set(auth) == keys, "exact_authority_fields")
    need(auth["schema"] == "hepta.registry-source-retirement.authority.v1" and
         auth["approved"] is True and type(auth["root_version"]) is int and
         auth["root_version"] == version and auth["output_root"] == str(OUTPUT),
         "explicit_root_authorization_and_scope")
    need(pin(auth["source_pin"]) == INPUTS["source"]["pin"] and
         auth["source_pin"]["sha256"] == source_sha and
         hexword(auth["source_publication"], 40) and hexword(auth["probe_publication"], 40),
         "published_authority_source_and_proof")
    pin(auth["probe_source_pin"])
    need(auth["limits"] == LIMITS, "unchanged_finite_apply_limits")
    acknowledgements = {"exact_selected_packages_only", "partial_deletion_no_rollback",
                        "archives_and_generated_raw_retained", "unknown_other_users_not_disproved",
                        "checked_unlink_is_not_an_atomic_no_writer_proof"}
    need(type(auth["acknowledgements"]) is dict and set(auth["acknowledgements"]) == acknowledgements
         and all(v is True for v in auth["acknowledgements"].values()), "explicit_scope_acknowledgements")
    h = auth["probe_h"]
    need(type(h) is dict and set(h) == {"job_id", "request_digest", "exit_code",
         "complete", "durable", "terminal"} and isinstance(h["job_id"], str) and
         0 < len(h["job_id"]) <= 128 and hexword(h["request_digest"]) and
         type(h["exit_code"]) is int and h["exit_code"] in (0, 1) and
         h["complete"] is True and h["durable"] is True and h["terminal"] is True,
         "root_retained_actual_probe_terminal")
    selected = auth["selected_packages"]
    need(type(selected) is list and 0 < len(selected) <= LIMITS["selected_packages"] and
         all(basename(n) for n in selected) and len(set(selected)) == len(selected) and
         type(auth["selected_count"]) is int and len(selected) == auth["selected_count"],
         "nonempty_explicit_unique_selection")
    need(type(auth["report_pins"]) is dict and set(auth["report_pins"]) == set(REPORT_NAMES),
         "exact_five_proof_reports")
    report_raw = {name: read_bound(PROOFS[version] / name, pin(auth["report_pins"][name], REPORT_LIMIT), name)
                  for name in REPORT_NAMES}
    need(sum(len(raw) for raw in report_raw.values()) <= REPORT_LIMIT, "combined_proof_32MiB")
    result, manifest = parse(report_raw["RESULT.json"]), parse(report_raw["MANIFEST.json"])
    need(result["schema"] == "hepta.registry-source-readonly-probe.v1" and
         manifest["schema"] == "hepta.registry-source-readonly-probe.manifest.v1",
         "original_probe_schemas")
    need(set(manifest["files"]) == set(REPORT_NAMES) - {"MANIFEST.json"}, "exact_proof_manifest_members")
    for name, value in manifest["files"].items():
        need({k: value[k] for k in ("bytes", "sha256")} == auth["report_pins"][name] and
             value["closed"] is True, "proof_manifest_pin_and_close:" + name)
    expected = auth["probe_expected_result"]
    need(type(expected) is dict and set(expected) == {"passed", "first_error", "deletion_authorized"} and
         {k: result[k] for k in expected} == expected and result["deletion_authorized"] is False and
         result["cleanup_errors"] == [], "preserve_original_probe_result_status")
    need(manifest["passed"] == result["passed"] and manifest["first_error"] == result["first_error"],
         "original_manifest_status_same")
    need(result["source_before"]["pin"] == auth["probe_source_pin"] and
         (result["source_after"] is None or result["source_after"]["pin"] == auth["probe_source_pin"]),
         "probe_exact_authorized_source_identity")
    allowed_roots = [str(BASES[1] / "src"), str(BASES[5] / "src")] if version == 1 else [str(BASES[5] / "src")]
    need([r["root"] for r in result["roots"]] == allowed_roots, "fixed_proof_roots_and_index_zero")
    need(type(result["passed"]) is bool and (h["exit_code"] == 0) == result["passed"],
         "probe_exit_status_not_reclassified")
    selected_set = set(selected)
    summaries = {}
    for _, value in rows(report_raw["PACKAGES.jsonl"]):
        if value["root"] == 0 and value["package"] in selected_set:
            name = value["package"]
            need(name not in summaries and value["locally_content_verified"] is True and
                 value["member_records_complete"] is True and value["first_error"] is None and
                 value["archive"]["second_full_hash_equal"] is True,
                 "only_unique_fully_verified_and_recorded_packages")
            summaries[name] = value
    need(set(summaries) == selected_set, "every_selected_package_has_complete_record")
    packages = {name: {"name": name, "summary": summaries[name], "directories": {}, "files": {},
                       "generated": {}} for name in selected}
    for line, value in rows(report_raw["SOURCE_MEMBERS.jsonl"]):
        if value["root"] != 0 or value["package"] not in selected_set:
            continue
        p = packages[value["package"]]
        relative = value["relative"]
        kind = value["type"]
        need(kind in ("directory", "file"), "source_member_kind")
        relative_name(relative, allow_empty=kind == "directory")
        need(relative not in p["directories"] and relative not in p["files"], "unique_source_member")
        keys = {"root", "package", "type", "relative", "metadata"}
        need(set(value) == keys | ({"pin", "restore_from"} if kind == "file" else set()), "exact_source_member_fields")
        original_stamp(value["metadata"], kind == "directory")
        if kind == "file":
            pin(value["pin"])
            need(value["pin"]["bytes"] == value["metadata"][6] and
                 value["restore_from"] == ("generated_raw" if relative in GENERATED else "archive_member"),
                 "file_pin_and_restoration_source")
            p["files"][relative] = {"metadata": value["metadata"], "pin": value["pin"], "line": line}
        else:
            p["directories"][relative] = value["metadata"]
    for _, value in rows(report_raw["CARGO_GENERATED.jsonl"]):
        if value["root"] != 0 or value["package"] not in selected_set:
            continue
        p, relative = packages[value["package"]], value["relative"]
        need(relative in GENERATED and relative in p["files"] and relative not in p["generated"],
             "one_retained_generated_raw")
        raw = base64.b64decode(value["raw_base64"], validate=True)
        need(len(raw) <= 4 * 1024 ** 2 and value["metadata"] == p["files"][relative]["metadata"] and
             value["pin"] == p["files"][relative]["pin"] ==
             {"bytes": len(raw), "sha256": sha256(raw).hexdigest()}, "generated_raw_full_bytes")
        p["generated"][relative] = value["pin"]
    for name in sorted(packages):
        p, digest = packages[name], sha256()
        summary = p["summary"]
        need("" in p["directories"] and p["files"] and
             len(p["files"]) == summary["file_count"] and len(p["directories"]) == summary["directory_count"],
             "complete_package_member_counts")
        need(set(p["generated"]) == GENERATED & p["files"].keys() and
             summary["generated_raw_names"] == sorted(p["generated"]), "every_generated_raw_retained")
        for relative, value in sorted(p["directories"].items()):
            digest.update(encode(["d", relative, value]))
        for relative, value in sorted(p["files"].items()):
            digest.update(encode(["f", relative, value["metadata"], value["pin"]]))
        need(digest.hexdigest() == summary["source_set_sha256"], "exact_probe_package_source_identity")
        archive = summary["archive"]
        need(archive["path"] == str(BASES[version] / "cache" / REGISTRY / (name + ".crate")),
             "fixed_retained_archive_path")
        pin(archive["pin"])
        original_stamp(archive["metadata"], False)
        p["path"] = BASES[version] / "src" / REGISTRY / name
        PACKAGES.append(p)
    CONTEXT.update({"authority": auth, "probe_status": expected, "probe_h": h,
                    "root_record": result["roots"][0], "version": version,
                    "selected_packages": sorted(selected), "selection_fully_validated": False})


def directory_names(path, expected):
    inspect(path, expected, directory=True)
    names = []
    with os.scandir(path) as entries:
        for entry in entries:
            clock()
            charge_entry()
            name = entry.name
            need(name not in ("", ".", "..") and "/" not in name and "\\" not in name and
                 len(name.encode("utf-8")) <= 255, "ordinary_directory_entry_name")
            names.append(name)
    inspect(path, expected, directory=True)
    return sorted(names)


def verify_package(package):
    base, found_dirs, found_files, pending = package["path"], {}, {}, [""]
    while pending:
        relative = pending.pop()
        relative_name(relative, allow_empty=True)
        path = base / relative
        observed = inspect(path, directory=True)
        need(relative in package["directories"] and observed == package["directories"][relative],
             "complete_directory_identity_before_delete")
        found_dirs[relative] = observed
        for name in directory_names(path, observed):
            local = relative + "/" + name if relative else name
            relative_name(local)
            child = path / name
            st = child.lstat()
            if stat.S_ISDIR(st.st_mode):
                pending.append(local)
            else:
                found_files[local] = inspect(child)
    need(all(m[0] == CONTEXT["root_record"]["metadata"][0] for m in found_dirs.values()) and
         all(m[0] == CONTEXT["root_record"]["metadata"][0] for m in found_files.values()),
         "selected_package_on_recorded_source_filesystem")
    need(set(found_dirs) == set(package["directories"]) and set(found_files) == set(package["files"]),
         "whole_selected_package_member_set_before_delete")
    for relative, value in package["files"].items():
        need(found_files[relative] == value["metadata"], "every_file_metadata_before_delete")
        observed, _, _ = read_file(base / relative, value["metadata"])
        need(observed == value["pin"], "every_file_full_hash_before_delete:" + relative)
    for relative, value in package["directories"].items():
        inspect(base / relative, value, directory=True)
        DIR_NOW[(package["name"], relative)] = list(value)
    archive = package["summary"]["archive"]
    observed, _, _ = read_file(Path(archive["path"]), archive["metadata"])
    need(observed == archive["pin"], "retained_archive_full_hash_before_delete")
    package["validated"] = True


def recheck_fixed_inputs():
    for value in INPUTS.values():
        observed, _, _ = read_file(Path(value["path"]), value["metadata"], limit=REPORT_LIMIT)
        need(observed == value["pin"], "fixed_proof_or_authority_changed")


def operation_intent(seq, package, kind, relative):
    value = package["files"][relative]["metadata"] if kind == "unlink" else package["directories"][relative]
    return {"event": "intent", "seq": seq, "root_version": CONTEXT["version"],
            "package": package["name"], "kind": kind, "relative": relative,
            "expected_device": value[0], "expected_inode": value[1]}


def operation_done(seq):
    return {"event": "done", "seq": seq, "observed_remaining_links": 0, "parent_directory_fsynced": True}


def validate_all():
    STATE["phase"] = "complete_selected_set_and_content_validation"
    version, root_record = CONTEXT["version"], CONTEXT["root_record"]
    src, registry = BASES[version] / "src", BASES[version] / "src" / REGISTRY
    inspect(src, root_record["metadata"], directory=True)
    CONTEXT["registry_metadata"] = inspect(registry, root_record["registry_metadata"], directory=True)
    for package in PACKAGES:
        STATE["active_package"] = package["name"]
        verify_package(package)
    recheck_fixed_inputs()
    for package in PACKAGES:
        for relative, row in package["files"].items():
            inspect(package["path"] / relative, row["metadata"])
        for relative, value in package["directories"].items():
            inspect(package["path"] / relative, value, directory=True)
        archive = package["summary"]["archive"]
        inspect(Path(archive["path"]), archive["metadata"])
    inspect(src, root_record["metadata"], directory=True)
    inspect(registry, CONTEXT["registry_metadata"], directory=True)
    operations, digest, reserved = [], sha256(), 0
    for package in PACKAGES:
        entries = [("unlink", r) for r in sorted(package["files"])]
        entries += [("rmdir", r) for r in sorted(package["directories"],
                    key=lambda s: (len(PurePosixPath(s).parts), s), reverse=True)]
        for kind, relative in entries:
            seq = len(operations)
            need(seq < LIMITS["mutation_calls"], "mutation_count_before_delete")
            intent = operation_intent(seq, package, kind, relative)
            raw = encode(intent)
            reserved += len(raw) + len(encode(operation_done(seq)))
            digest.update(raw)
            operations.append((package, kind, relative, intent))
    need(reserved <= OUTPUT_LIMIT - RESERVED - COST["written_bytes"], "entire_journal_reserved_before_delete")
    CONTEXT["selection_fully_validated"] = True
    CONTEXT["operation_count"], CONTEXT["operation_plan_sha256"] = len(operations), digest.hexdigest()
    validation = {"schema": "hepta.registry-source-retirement.validation.v1",
                  "source": INPUTS["source"], "authority": INPUTS["authority"],
                  "probe_status_preserved": CONTEXT["probe_status"], "proof_inputs": {
                      name: INPUTS[name] for name in REPORT_NAMES},
                  "root_version": version, "root_record": root_record,
                  "selected_count": len(PACKAGES), "operation_count": len(operations),
                  "operation_plan_sha256": digest.hexdigest(), "journal_bytes_reserved": reserved,
                  "packages": [{"name": p["name"], "source_set_sha256": p["summary"]["source_set_sha256"],
                                "files": len(p["files"]), "directories": len(p["directories"]),
                                "archive": p["summary"]["archive"]} for p in PACKAGES],
                  "scope": "full current selected names, content hashes and metadata checked before first namespace mutation",
                  "last_all_selected_metadata_equal": True, "global_writer_absence_proved": False}
    writer = Log("VALIDATION.json")
    writer.put(validation)
    writer.close()
    header = {"event": "authorized_plan", "authority_sha256": INPUTS["authority"]["pin"]["sha256"],
              "operation_plan_sha256": digest.hexdigest(), "root_version": version,
              "operation_count": len(operations), "probe_original_status": CONTEXT["probe_status"]}
    need(reserved + len(encode(header)) <= OUTPUT_LIMIT - RESERVED - COST["written_bytes"],
         "journal_and_validation_fit_before_delete")
    Log("JOURNAL.jsonl").put(header, durable=True)
    sync(OUT_FD)
    STATE["active_package"] = None
    return operations


def open_parent(registry_fd, package, relative):
    metadata(os.fstat(registry_fd), CONTEXT["registry_metadata"], directory=True)
    fds = []
    try:
        current = os.open(package["name"], os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW | os.O_CLOEXEC,
                          dir_fd=registry_fd)
        fds.append(current)
        metadata(os.fstat(current), DIR_NOW[(package["name"], "")], directory=True)
        parent = str(PurePosixPath(relative).parent)
        if parent != ".":
            built = []
            for part in PurePosixPath(parent).parts:
                built.append(part)
                current = os.open(part, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW | os.O_CLOEXEC,
                                  dir_fd=current)
                fds.append(current)
                metadata(os.fstat(current), DIR_NOW[(package["name"], "/".join(built))], directory=True)
        return current, fds, "" if parent == "." else parent
    except BaseException as exc:
        close_fds(reversed(fds), exc)
        raise


def unlink_or_empty_directory(registry_fd, package, kind, relative, intent):
    clock()
    source_record = package["files"][relative] if kind == "unlink" else None
    expected = source_record["metadata"] if source_record else DIR_NOW[(package["name"], relative)]
    fds, object_fd = [], None
    parent_relative, failure = None, None
    try:
        if relative:
            parent_fd, fds, parent_relative = open_parent(registry_fd, package, relative)
            name = PurePosixPath(relative).name
        else:
            parent_fd, name = registry_fd, package["name"]
            metadata(os.fstat(parent_fd), CONTEXT["registry_metadata"], directory=True)
        parent_expected = DIR_NOW[(package["name"], parent_relative)] if relative else CONTEXT["registry_metadata"]
        parent_before = metadata(os.fstat(parent_fd), parent_expected, directory=True)
        before = metadata(os.stat(name, dir_fd=parent_fd, follow_symlinks=False), expected,
                          directory=kind == "rmdir")
        flags = os.O_RDONLY | os.O_CLOEXEC | os.O_NOFOLLOW
        if kind == "rmdir":
            flags |= os.O_DIRECTORY
        object_fd = os.open(name, flags, dir_fd=parent_fd)
        metadata(os.fstat(object_fd), before, directory=kind == "rmdir")
        if kind == "unlink":
            observed, _ = read_fd(object_fd, before)
            need(observed == source_record["pin"], "last_full_file_hash_before_unlink")
        else:
            with os.scandir(object_fd) as entries:
                for entry in entries:
                    charge_entry()
                    raise RuntimeError("selected_directory_not_empty:" + entry.name)
        metadata(os.stat(name, dir_fd=parent_fd, follow_symlinks=False), before,
                 directory=kind == "rmdir")
        metadata(os.fstat(parent_fd), parent_before, directory=True)
        LOGS["JOURNAL.jsonl"].put(intent, durable=True)
        STATE["pending"] = dict(intent, namespace_call_returned=False, inode_unlinked_observed=False)
        clock()
        metadata(os.fstat(parent_fd), parent_before, directory=True)
        metadata(os.stat(name, dir_fd=parent_fd, follow_symlinks=False), before,
                 directory=kind == "rmdir")
        metadata(os.fstat(object_fd), before, directory=kind == "rmdir")
        STATE["namespace_calls_attempted"] += 1
        need(STATE["namespace_calls_attempted"] <= LIMITS["mutation_calls"], "mutation_call_limit")
        if kind == "unlink":
            os.unlink(name, dir_fd=parent_fd)
        else:
            os.rmdir(name, dir_fd=parent_fd)
        STATE["namespace_calls_returned"] += 1
        STATE["pending"]["namespace_call_returned"] = True
        after = stamp(os.fstat(object_fd))
        need(after[:5] == before[:5] and after[5] == 0 and
             (kind == "rmdir" or (after[6], after[7], after[9]) == (before[6], before[7], before[9])),
             "opened_expected_inode_observed_unlinked")
        STATE["pending"]["inode_unlinked_observed"] = True
        sync(parent_fd)
        parent_after = metadata(os.fstat(parent_fd), directory=True)
        need(parent_after[:5] == parent_before[:5] and
             parent_after[5] == parent_before[5] - (1 if kind == "rmdir" else 0),
             "parent_stable_identity_and_expected_link_delta")
        if relative:
            DIR_NOW[(package["name"], parent_relative)] = parent_after
        else:
            CONTEXT["registry_metadata"] = parent_after
        LOGS["JOURNAL.jsonl"].put(operation_done(intent["seq"]), durable=True)
        STATE["confirmed_operations"] += 1
        if kind == "unlink":
            STATE["removed_regular_files"] += 1
            STATE["removed_logical_file_bytes"] += before[6]
            STATE["removed_file_512_blocks"] += before[9]
        else:
            STATE["removed_directories"] += 1
        STATE["pending"] = None
    except BaseException as exc:
        failure = exc
        raise
    finally:
        close_fds([object_fd] + list(reversed(fds)), failure)


def apply_plan(operations):
    version = CONTEXT["version"]
    src = BASES[version] / "src"
    src_fd, registry_fd, failure = None, None, None
    STATE["phase"] = "retiring_explicit_checked_names"
    try:
        inspect(src, CONTEXT["root_record"]["metadata"], directory=True)
        src_fd = os.open(src, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW | os.O_CLOEXEC)
        metadata(os.fstat(src_fd), CONTEXT["root_record"]["metadata"], directory=True)
        registry_fd = os.open(REGISTRY, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW | os.O_CLOEXEC,
                              dir_fd=src_fd)
        metadata(os.fstat(registry_fd), CONTEXT["registry_metadata"], directory=True)
        for package, kind, relative, intent in operations:
            STATE["active_package"] = package["name"]
            metadata(os.stat(REGISTRY, dir_fd=src_fd, follow_symlinks=False),
                     CONTEXT["registry_metadata"], directory=True)
            unlink_or_empty_directory(registry_fd, package, kind, relative, intent)
        STATE["phase"] = "post_retirement_preserved_inputs"
        for package in PACKAGES:
            try:
                os.stat(package["name"], dir_fd=registry_fd, follow_symlinks=False)
            except FileNotFoundError:
                pass
            else:
                raise RuntimeError("selected_package_reappeared:" + package["name"])
            archive = package["summary"]["archive"]
            observed, _, _ = read_file(Path(archive["path"]), archive["metadata"])
            need(observed == archive["pin"], "retained_archive_after_full_hash")
        metadata(os.fstat(registry_fd), CONTEXT["registry_metadata"], directory=True)
        inspect(src, CONTEXT["root_record"]["metadata"], directory=True)
        recheck_fixed_inputs()
        need(STATE["pending"] is None and STATE["confirmed_operations"] == len(operations),
             "all_explicit_operations_confirmed")
        LOGS["JOURNAL.jsonl"].put({"event": "retirement_complete",
             "confirmed_operations": len(operations), "all_retained_archives_after_full_hash": True},
             final=True, durable=True)
        STATE["phase"], STATE["active_package"] = "completed", None
    except BaseException as exc:
        failure = exc
        raise
    finally:
        close_fds([registry_fd, src_fd], failure)


def main():
    global OUT_FD, OUTPUT
    passed, ready, final_error = False, False, None
    try:
        need(len(sys.argv) == 4 and hexword(sys.argv[1]) and sys.argv[2] in ("1", "5") and
             hexword(sys.argv[3]), "source_sha_root_version_authority_sha")
        version = int(sys.argv[2])
        OUTPUT = ROOT / ("root_v" + str(version) + "_run_v1")
        need(Path(__file__).absolute() == SOURCE, "fixed_apply_source_path")
        inspect(ROOT, directory=True)
        OUTPUT.mkdir(mode=0o700)
        output_meta = inspect(OUTPUT, directory=True)
        OUT_FD = os.open(OUTPUT, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW | os.O_CLOEXEC)
        metadata(os.fstat(OUT_FD), output_meta, directory=True)
        ready = True
        source_pin, _, source_meta = read_file(SOURCE, limit=128 * 1024)
        need(source_pin["sha256"] == sys.argv[1], "actual_apply_source_sha256")
        INPUTS["source"] = {"path": str(SOURCE), "pin": source_pin, "metadata": source_meta}
        STATE["phase"] = "root_authority_and_single_probe"
        authorize(version, sys.argv[1], sys.argv[3])
        operations = validate_all()
        need(not STATE["cleanup_errors"], "no_cleanup_failure_before_any_mutation")
        apply_plan(operations)
        passed = not STATE["cleanup_errors"]
    except BaseException as exc:
        if STATE["first_error"] is None:
            STATE["first_error"] = err(exc)
    for name in ("VALIDATION.json", "JOURNAL.jsonl"):
        if name in LOGS and not LOGS[name].close_attempted:
            try:
                LOGS[name].close()
            except BaseException as exc:
                STATE["cleanup_errors"].append({"phase": "close_" + name, **err(exc)})
                if STATE["first_error"] is None:
                    STATE["first_error"] = err(exc)
    passed = passed and STATE["first_error"] is None and not STATE["cleanup_errors"]
    result = {"schema": "hepta.registry-source-retirement.result.v1", "passed": passed,
              "state": STATE, "limits": LIMITS, "fixed_inputs": INPUTS,
              "root_version": CONTEXT.get("version"), "selected_count": len(PACKAGES),
              "selection_fully_validated_before_mutation": CONTEXT.get("selection_fully_validated", False),
              "operation_count": CONTEXT.get("operation_count"),
              "operation_plan_sha256": CONTEXT.get("operation_plan_sha256"),
              "original_probe_status_preserved": CONTEXT.get("probe_status"),
              "actual_probe_h_as_authorized_by_root": CONTEXT.get("probe_h"),
              "no_rollback_attempted": True, "unselected_packages_not_intentionally_modified": True,
              "global_writer_absence_proved": False,
              "concurrent_namespace_race_eliminated": False,
              "free_disk_bytes_not_measured": True,
              "cost_before_result": dict(COST), "elapsed_seconds_before_result": time.monotonic() - START,
              "files_before_result": {k: v.identity() for k, v in LOGS.items()},
              "python": {"executable": sys.executable, "version": sys.version},
              "network_calls": 0, "model_calls": 0, "cargo_calls": 0}
    if ready:
        try:
            writer = Log("RESULT.json")
            writer.put(result, final=True)
            writer.close()
            manifest = Log("MANIFEST.json")
            manifest.put({"schema": "hepta.registry-source-retirement.manifest.v1",
                          "files": {k: v.identity() for k, v in LOGS.items() if k != "MANIFEST.json"},
                          "passed": passed, "first_error": STATE["first_error"],
                          "cost_before_manifest": dict(COST)}, final=True)
            manifest.close()
            clock(final=True)
            need(stamp(OUTPUT.lstat())[:2] == output_meta[:2] and
                 OUTPUT.resolve(strict=True) == OUTPUT, "retained_owned_report_directory")
            sync(OUT_FD)
        except BaseException as exc:
            final_error = err(exc)
    for name, writer in LOGS.items():
        if not writer.close_attempted:
            try:
                writer.close()
            except BaseException as exc:
                STATE["cleanup_errors"].append({"phase": "last_close_" + name, **err(exc)})
                if final_error is None:
                    final_error = err(exc)
    if OUT_FD is not None:
        try:
            os.close(OUT_FD)
        except BaseException as exc:
            if final_error is None:
                final_error = err(exc)
        OUT_FD = None
    completed = passed and ready and final_error is None
    sys.stdout.write(json.dumps({"passed": completed, "first_error": STATE["first_error"],
         "final_error": final_error, "confirmed_operations": STATE["confirmed_operations"],
         "pending": STATE["pending"], "removed_regular_files": STATE["removed_regular_files"],
         "removed_directories": STATE["removed_directories"],
         "result": LOGS["RESULT.json"].identity() if "RESULT.json" in LOGS else None,
         "cost_after_reports": COST}, sort_keys=True, allow_nan=False) + "\n")
    return 0 if completed else 1


if __name__ == "__main__":
    raise SystemExit(main())
