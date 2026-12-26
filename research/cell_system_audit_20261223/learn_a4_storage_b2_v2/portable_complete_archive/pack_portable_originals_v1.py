#!/usr/bin/env python3
"""Collect only existing portable B2 metadata/source bytes, without candidate imports."""
from pathlib import Path, PurePosixPath
import gzip
import hashlib
import io
import json
import os
import stat
import sys
import tarfile
import time
import traceback

HERE = Path(__file__).absolute().parent
FIELDS = ("st_dev", "st_ino", "st_mode", "st_nlink", "st_size", "st_mtime_ns", "st_ctime_ns")
CAP = 2 * 1048576
TOTAL_CAP = 16 * 1048576
FILE_CAP = 2048


def require(ok, why):
    if not ok:
        raise ValueError(why)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def blob(raw):
    return hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()


def encode(value):
    return (json.dumps(value, indent=2, sort_keys=True, allow_nan=False) + "\n").encode()


def pairs(items):
    result = {}
    for key, value in items:
        require(key not in result, "duplicate JSON key")
        result[key] = value
    return result


def decode(raw):
    return json.loads(raw, object_pairs_hook=pairs,
                      parse_constant=lambda _: (_ for _ in ()).throw(ValueError("nonfinite JSON")))


def sig(s):
    return {key: getattr(s, key) for key in FIELDS}


def components(path):
    path = Path(path)
    require(path.is_absolute() and ".." not in path.parts, "absolute lexical original path")
    for ancestor in reversed(path.parents):
        s = ancestor.lstat()
        require(stat.S_ISDIR(s.st_mode) and not stat.S_ISLNK(s.st_mode), "no symlink parent")
    return path


def read(path, limit=CAP):
    path = components(path)
    first = path.lstat()
    require(stat.S_ISREG(first.st_mode) and first.st_nlink == 1
            and 0 <= first.st_size <= limit, "bounded independent regular file: " + str(path))
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    with os.fdopen(fd, "rb") as stream:
        before = os.fstat(stream.fileno())
        require(sig(before) == sig(first), "unchanged open identity")
        raw = stream.read(limit + 1)
        after = os.fstat(stream.fileno())
    components(path)
    require(sig(before) == sig(after) == sig(path.lstat())
            and len(raw) == before.st_size, "stable complete original read: " + str(path))
    return raw, sig(before)


def pin(path, raw):
    return {"path": str(path), "bytes": len(raw), "sha256": sha(raw), "git_blob": blob(raw)}


def checked(record):
    raw, identity = read(record["path"])
    require(len(raw) == record["bytes"] and sha(raw) == record["sha256"], "original FilePin")
    return raw, identity


def sync_dir(path):
    fd = os.open(path, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def write(path, raw):
    path = Path(path)
    with path.open("xb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    sync_dir(path.parent)
    return pin(path, raw)


def snapshot_tree(root):
    root = components(root)
    require(stat.S_ISDIR(root.lstat().st_mode), "qualification root is a directory")
    records, pending = {}, [root]
    while pending:
        current = pending.pop()
        s = current.lstat()
        require(stat.S_ISDIR(s.st_mode) and not stat.S_ISLNK(s.st_mode), "independent directory")
        rel = "." if current == root else current.relative_to(root).as_posix()
        records[rel] = {"kind": "directory", "identity": sig(s)}
        for child in sorted(current.iterdir()):
            cs = child.lstat()
            cr = child.relative_to(root).as_posix()
            require(not stat.S_ISLNK(cs.st_mode), "no symlink tree member")
            if stat.S_ISDIR(cs.st_mode):
                pending.append(child)
            else:
                require(stat.S_ISREG(cs.st_mode) and cs.st_nlink == 1
                        and cs.st_size <= CAP, "no special or multiple-hardlink member")
                records[cr] = {"kind": "file", "identity": sig(cs)}
            require(len(records) + len(pending) <= FILE_CAP * 2, "bounded qualification tree")
    return records


def member_name(prefix, rel):
    p = PurePosixPath(rel)
    require(not p.is_absolute() and ".." not in p.parts and str(p) == rel, "contained archive member")
    return prefix + "/" + rel


def original_members(config):
    items, originals, total = {}, [], 0

    def add(name, path, expected=None):
        nonlocal total
        require(name not in items and len(items) < FILE_CAP, "unique bounded archive members")
        raw, identity = checked(expected) if expected is not None else read(path)
        total += len(raw)
        require(total <= TOTAL_CAP, "bounded complete original byte set")
        items[name] = raw
        originals.append({"member": name, **pin(path, raw), "identity": identity})

    source = Path(config["source_root"])
    sm_raw, _ = checked(config["source_manifest"])
    sm = decode(sm_raw)
    require(len(sm["files"]) == config["source_member_count"] == 83, "83 frozen core members")
    seen = set()
    for row in sm["files"]:
        rel = row["path"]
        name = member_name("core-v2", rel)
        require(rel not in seen, "unique source path")
        seen.add(rel)
        path = source / rel
        add(name, path, {"path": str(path), "bytes": row["bytes"], "sha256": row["sha256"]})
        require(blob(items[name]) == row["git_blob"], "exact source Git blob")
    add("core-v2/SOURCE_MANIFEST_B2_V2.json", config["source_manifest"]["path"],
        config["source_manifest"])

    qualification = Path(config["qualification_root"])
    tree = snapshot_tree(qualification)
    for rel, record in sorted(tree.items()):
        if record["kind"] == "file":
            add(member_name("qualification", rel), qualification / rel)
    for record in config["qualification_required"]:
        raw, identity = checked(record)
        name = member_name("qualification", Path(record["path"]).relative_to(qualification).as_posix())
        require(items[name] == raw, "required qualification originals included")
    for record in config["runtime_originals"]:
        add(member_name("original-runtime", Path(record["path"]).name), record["path"], record)
    require(len(config["runtime_originals"]) == 5, "five exact runtime originals")
    add("original-parent/QUALIFICATION_WRAPPER_RESULT_V9.json",
        config["parent_qualification"]["path"], config["parent_qualification"])
    return items, originals, tree


def verify_retained_metadata(config, items):
    def qjson(rel):
        return decode(items["qualification/" + rel])
    require(sha(items["qualification/qualify_portable_metadata.py"])
            == config["qualification_runner_sha256"], "original runner identity")
    require(sha(items["qualification/EXECUTION_MANIFEST_V1.json"])
            == config["qualification_execution_manifest_sha256"], "original execution manifest")
    require(sha(items["qualification/ROOT_EXECUTION_GO_V1.json"])
            == config["qualification_go_sha256"], "original root GO")
    result = qjson("qualification-output-v1/RESULT.json")
    terminal = qjson("qualification-output-v1/TERMINAL.json")
    require(result["status"] == terminal["status"] == "PASS"
            and result["active_or_unverified"] is None and result["error"] is None
            and result["actual_calls_begun"] == 7 and len(result["cases"]) == 7,
            "preserved seven original metadata outcomes")
    require(result["new_Reader_native_models"] == result["official_payload_reads"]
            == result["old_qualification_reruns"] == 0, "original zero scientific execution")
    require(result["source_manifest_sha256"] == config["source_manifest"]["sha256"],
            "original core source identity")
    qp = Path(config["qualification_root"])
    result_name = "qualification/qualification-output-v1/RESULT.json"
    require(terminal["result"]["sha256"] == sha(items[result_name])
            and terminal["result"]["bytes"] == len(items[result_name])
            and terminal["observed_end_ns"] < terminal["original_deadline_ns"]
            and terminal["original_started_ns"] == result["original_started_ns"]
            and terminal["original_deadline_ns"] == result["original_deadline_ns"],
            "original terminal linkage and interval")
    outcomes = []
    for ordinal, row in enumerate(result["cases"], 1):
        require(row["ordinal"] == ordinal and row["expected_matched"] is True, "original case order")
        for role in ("input", "outcome"):
            record = row[role]
            rel = Path(record["path"]).relative_to(qp).as_posix()
            raw = items["qualification/" + rel]
            require(len(raw) == record["bytes"] and sha(raw) == record["sha256"],
                    "actual retained case FilePin")
        folder = Path(row["input"]["path"]).parent.relative_to(qp).as_posix()
        begun = qjson(folder + "/BEGIN.json")
        outcome = qjson(folder + "/OUTCOME.json")
        require(begun["ordinal"] == ordinal and begun["case"] == row["case"]
                and begun["input"] == row["input"] and begun["attempt"] == 1,
                "retained original case intent linkage")
        expected = "RETURNED" if ordinal == 1 else "RAISED"
        require(outcome["state"] == expected
                and (ordinal == 1 or outcome["type"] == "ValueError"), "retained original outcome kind")
        outcomes.append({"case": row["case"], "state": outcome["state"]})
    request = decode(items["original-runtime/request.json"])
    started = decode(items["original-runtime/started.json"])
    exit_value = decode(items["original-runtime/exit.json"])
    require(request["job_id"] == started["job_id"] == exit_value["job_id"]
            == config["original_job_id"], "same original runtime job")
    require(request["launch_nonce"] == started["launch_nonce"] == exit_value["launch_nonce"]
            == config["original_launch_nonce"], "same original launch nonce")
    require(request["request_digest"] == config["original_request_digest"]
            and request["timeout_seconds"] == 60
            and exit_value["exit_code"] == 0 and exit_value["cancelled"] is False
            and exit_value["timed_out"] is False
            and exit_value["output_complete"] is True and exit_value["output_durable"] is True,
            "original runtime terminal success")
    return {"scope": "Pure checks of already retained originals, not a new qualification",
            "original_metadata_calls": 7, "original_outcomes": outcomes,
            "new_metadata_qualification_calls": 0, "new_scientific_calls": 0,
            "original_result": terminal["result"], "original_job_id": config["original_job_id"]}


def unchanged(originals, qualification_root, tree):
    require(snapshot_tree(qualification_root) == tree, "entire qualification tree remains unchanged")
    for row in originals:
        raw, identity = read(row["path"])
        require(identity == row["identity"] and len(raw) == row["bytes"]
                and sha(raw) == row["sha256"] and blob(raw) == row["git_blob"],
                "all original bytes and POSIX identities remain unchanged")


def make_archive(path, members):
    with Path(path).open("xb") as file:
        with gzip.GzipFile(fileobj=file, mode="wb", filename="", mtime=0, compresslevel=9) as gz:
            with tarfile.open(fileobj=gz, mode="w", format=tarfile.PAX_FORMAT) as tar:
                for name, raw in sorted(members.items()):
                    info = tarfile.TarInfo(name)
                    info.size = len(raw)
                    info.mode = 0o600
                    info.uid = info.gid = 0
                    info.mtime = 0
                    tar.addfile(info, io.BytesIO(raw))
        file.flush()
        os.fsync(file.fileno())
    sync_dir(Path(path).parent)


def reopen_archive(path, members):
    seen = set()
    with tarfile.open(path, mode="r:gz") as tar:
        for member in tar:
            require(member.name in members and member.name not in seen and member.isfile()
                    and not member.issym() and not member.islnk(), "exact independent tar members")
            raw = tar.extractfile(member).read()
            require(member.size == len(members[member.name]) and raw == members[member.name],
                    "byte-for-byte reopened archive member")
            seen.add(member.name)
    require(seen == set(members), "all archive members compared")
    return len(seen)


def main():
    started_ns = time.monotonic_ns()
    require(__debug__ and sys.flags.optimize == 0 and len(sys.argv) == 3,
            "explicit source and input pins without optimization")
    source_raw, source_identity = read(Path(__file__).absolute())
    input_raw, input_identity = read(HERE / "PACK_INPUTS_V1.json")
    require(sha(source_raw) == sys.argv[1] and sha(input_raw) == sys.argv[2], "frozen collector inputs")
    config = decode(input_raw)
    require(config["archive_compressed_limit"] == 4 * 1048576
            and config["raw_total_limit"] == TOTAL_CAP and config["max_file_bytes"] == CAP
            and config["max_files"] == FILE_CAP and config["part_bytes"] == 480000,
            "frozen bounded collection contract")
    output = HERE / "evidence"
    require(str(output) == config["output_root"], "create-only independent output root")
    output.mkdir(mode=0o700)
    sync_dir(HERE)
    write(output / "COLLECTION_BEGIN_V1.json", encode({
        "collector": pin(Path(__file__).absolute(), source_raw),
        "inputs": pin(HERE / "PACK_INPUTS_V1.json", input_raw),
        "started_monotonic_ns": started_ns, "python": sys.version,
        "executable": sys.executable, "scientific_execution": 0,
        "no_candidate_imports": True, "originals_never_modified": True}))
    try:
        items, originals, tree = original_members(config)
        summary = verify_retained_metadata(config, items)
        control_names = ("pack_portable_originals_v1.py", "PACK_INPUTS_V1.json",
                         "README_ARCHIVE_SCOPE_ZH.md", "H_STATUS_OBSERVATION_ORIGINAL.json",
                         "PYTHON_FILE_INFO_ORIGINAL.json")
        controls = []
        for name in control_names:
            raw, identity = read(HERE / name)
            items["collection/" + name] = raw
            controls.append({"member": "collection/" + name, **pin(HERE / name, raw), "identity": identity})
        observed = decode(items["collection/H_STATUS_OBSERVATION_ORIGINAL.json"])
        require(observed["job_id"] == config["original_job_id"] and observed["state"] == "succeeded"
                and observed["exit_code"] == 0 and observed["cancelled"] is False
                and observed["timed_out"] is False and observed["terminal_publication_confirmed"] is True,
                "prior authoritative observation is preserved")
        require(time.monotonic_ns() - started_ns < 80_000_000_000, "bounded collector before packing")
        manifest = {"schema": "hepta.research.portable-b2-complete-archive.v1",
            "scope": "Exact frozen 83 core members plus source manifest; all regular files in the "
                     "qualification root; five named original runtime files; one same-byte V9 parent",
            "original_files": originals, "original_file_count": len(originals),
            "original_byte_count": sum(row["bytes"] for row in originals),
            "qualification_root": config["qualification_root"], "qualification_tree_before": tree,
            "qualification_file_count": sum(row["kind"] == "file" for row in tree.values()),
            "runtime_original_count": 5, "core_original_count_including_manifest": 84,
            "parent_original_count": 1, "collection_control_files": controls,
            "self_member": "ARCHIVE_MANIFEST_V1.json",
            "self_hash_not_self_referential": True, "new_scientific_calls": 0,
            "new_qualification_calls": 0, "no_symlinks_special_files_or_multiple_hardlinks": True,
            "no_original_paths_rewritten_inside_raw_files": True,
            "claimed_scope_is_not_whole_machine_or_whole_runtime_directory": True,
            "not_crash_atomic_filesystem_snapshot": True,
            "source_expected": config["source_manifest"], "retained_metadata_check": summary}
        manifest_raw = encode(manifest)
        manifest_pin = write(output / "ARCHIVE_MANIFEST_V1.json", manifest_raw)
        items["ARCHIVE_MANIFEST_V1.json"] = manifest_raw
        archive = output / "RAW_PORTABLE_COMPLETE_V1.tar.gz"
        make_archive(archive, items)
        require(archive.stat().st_size <= config["archive_compressed_limit"], "four-MiB compressed limit")
        compared = reopen_archive(archive, items)
        unchanged(originals, config["qualification_root"], tree)
        for row in controls:
            raw, identity = read(row["path"])
            require(identity == row["identity"] and sha(raw) == row["sha256"]
                    and blob(raw) == row["git_blob"], "collector control bytes unchanged")
        archive_raw, archive_identity = read(archive, limit=4 * 1048576)
        archive_pin = pin(archive, archive_raw)
        parts = []
        for ordinal, offset in enumerate(range(0, len(archive_raw), config["part_bytes"])):
            raw = archive_raw[offset:offset + config["part_bytes"]]
            record = write(output / ("RAW_PORTABLE_COMPLETE_V1.tar.gz.part%03d" % ordinal), raw)
            record.update({"offset": offset, "ordinal": ordinal})
            parts.append(record)
        rejoined = b"".join(read(row["path"])[0] for row in parts)
        require(rejoined == archive_raw, "all transfer parts rejoin original archive")
        transfer = {"schema": "hepta.research.portable-b2-complete-transfer.v1",
                    "archive": archive_pin, "manifest": manifest_pin, "parts": parts,
                    "part_bytes_limit": config["part_bytes"], "rejoined_equal": True,
                    "git_refs_changed": False, "upload_not_performed_by_collector": True}
        transfer_pin = write(output / "TRANSFER_MANIFEST_V1.json", encode(transfer))
        checked_ns = time.monotonic_ns()
        require(checked_ns - started_ns < 80_000_000_000, "bounded complete archive verification")
        result = {"schema": "hepta.research.portable-b2-complete-collection-result.v1",
                  "status": "PASS", "archive": archive_pin, "manifest": manifest_pin,
                  "transfer": transfer_pin, "archive_members_reopened_and_byte_equal": compared,
                  "original_file_count": len(originals),
                  "original_byte_count": sum(row["bytes"] for row in originals),
                  "all_original_bytes_and_identities_unchanged": True,
                  "whole_qualification_tree_before_after_equal": True,
                  "original_metadata_result_preserved": summary,
                  "new_candidate_imports": 0, "new_qualification_calls": 0,
                  "new_Reader_native_models": 0, "official_payload_reads": 0,
                  "original_started_ns": started_ns, "observed_before_result_ns": checked_ns,
                  "observed_collection_ns": checked_ns - started_ns,
                  "result_and_print_tail_requires_own_h_terminal": True}
        result_pin = write(output / "PACK_RESULT_V1.json", encode(result))
        print(json.dumps({"status": "PASS", "result": result_pin,
                          "archive": archive_pin, "members": compared}), flush=True)
    except BaseException:
        failure = {"status": "FAIL", "traceback": traceback.format_exc(),
                   "partial_outputs_preserved": True, "automatic_retry": False,
                   "no_candidate_or_model_execution": True}
        try:
            write(output / "COLLECTION_FAILURE_V1.json", encode(failure))
        except BaseException:
            print(traceback.format_exc(), file=sys.stderr, flush=True)
        raise


if __name__ == "__main__":
    main()
