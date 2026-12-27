#!/usr/bin/env python3
"""Package existing Stage A success/final evidence; zero new execution."""
import argparse
import gzip
import hashlib
import io
import json
import os
from pathlib import Path
import shutil
import stat
import sys
import tarfile
import time
import traceback

BASE = Path("/home/alex/work/cell-fcf2-mem-direct-adapter-tests-20261224-v1")
OUT = Path("/home/alex/work/cell-fcf2-mem-direct-stage-a-success-delivery-20261224-v2")
TESTED = Path("/home/alex/work/cell-fcf2-mem-direct-phase-a-test-evidence-20261224-v2r2")
FINAL = Path("/home/alex/work/cell-fcf2-mem-direct-stage-a-finalization-20261224-v2")
RUNTIME = Path("/home/alex/.local/state/hepta-runtime-mac-worker/jobs")
JOB = "1a2a7195a3f-d253-19c80"
DIGEST = "e482f136917c89ef3c02ce781d6e60a3f6e7fdc67183ae9d8dccfa68c597bb78"
COLLECT_JOB = "1a2a72b10bb-d253-19e7a"
MAX_MEMBERS, MAX_FILE, MAX_TOTAL = 4096, 64 << 20, 256 << 20
SMALL, PIECE = 1 << 20, 512 << 10
START = time.monotonic_ns()
DEADLINE = START + 180_000_000_000

def check():
    if time.monotonic_ns() >= DEADLINE:
        raise TimeoutError("packaging original 180s deadline exceeded")

def encode(value):
    return (json.dumps(value, sort_keys=True, indent=2, ensure_ascii=False) + "\n").encode()

def write(path, data):
    with path.open("xb") as stream:
        stream.write(data)
        stream.flush()
        os.fsync(stream.fileno())

def stable(s):
    return [s.st_dev, s.st_ino, s.st_mode, s.st_nlink, s.st_size, s.st_mtime_ns, s.st_ctime_ns]

def file_pin(path):
    check()
    prior = path.lstat()
    if not stat.S_ISREG(prior.st_mode) or prior.st_nlink != 1 or prior.st_size > MAX_FILE:
        raise ValueError("not a bounded unique regular file: " + str(path))
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    digest = hashlib.sha256()
    count = 0
    with os.fdopen(fd, "rb") as stream:
        if stable(os.fstat(stream.fileno())) != stable(prior):
            raise ValueError("changed before read: " + str(path))
        while data := stream.read(1 << 20):
            check()
            digest.update(data)
            count += len(data)
        after_fd = os.fstat(stream.fileno())
    if count != prior.st_size or stable(after_fd) != stable(prior) or stable(path.lstat()) != stable(prior):
        raise ValueError("changed while hashing: " + str(path))
    return {"path": str(path), "bytes": count, "sha256": digest.hexdigest(), "stat_identity": stable(prior)}

def read_json(path):
    pin = file_pin(path)
    if pin["bytes"] > 1 << 20:
        raise ValueError("oversized metadata")
    raw = path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != pin["sha256"]:
        raise ValueError("metadata changed")
    return json.loads(raw)

def tree(root):
    if not stat.S_ISDIR(root.lstat().st_mode):
        raise ValueError("source root not a directory")
    dirs, files = [], []
    for current, names, leaves in os.walk(root, followlinks=False):
        check()
        names.sort()
        leaves.sort()
        cur = Path(current)
        if len(names) + len(leaves) > MAX_MEMBERS:
            raise ValueError("fanout bound")
        s = cur.lstat()
        if not stat.S_ISDIR(s.st_mode):
            raise ValueError("non-directory in frontier")
        dirs.append({"path": str(cur), "relative": cur.relative_to(root).as_posix(), "stat_identity": stable(s)})
        for name in names:
            if not stat.S_ISDIR((cur / name).lstat().st_mode):
                raise ValueError("symlink or non-directory")
        for name in leaves:
            p = cur / name
            files.append({"relative": p.relative_to(root).as_posix(), **file_pin(p)})
        if len(dirs) + len(files) > MAX_MEMBERS:
            raise ValueError("frontier member bound")
    return {"root": str(root), "directories": dirs, "files": files}

def terminal(job, expected):
    data = read_json(RUNTIME / job / "exit.json")
    if not (data.get("job_id") == job and data.get("exit_code") == expected
            and data.get("output_complete") is True and data.get("output_durable") is True
            and data.get("cancelled") is False and data.get("timed_out") is False):
        raise ValueError("original terminal does not match")
    return data

def need(value, message):
    if not value:
        raise ValueError(message)

def checked_json(pin):
    actual = file_pin(Path(pin["path"]))
    need(all(actual[k] == pin[k] for k in ("path", "bytes", "sha256")), "input pin changed")
    return read_json(Path(pin["path"]))

def main():
    need(sys.flags.isolated and sys.flags.dont_write_bytecode and not sys.flags.optimize, "use -I -B")
    parser = argparse.ArgumentParser()
    parser.add_argument("--binding", required=True)
    parser.add_argument("--binding-sha256", required=True)
    args = parser.parse_args()
    binding_pin = file_pin(Path(args.binding))
    need(binding_pin["sha256"] == args.binding_sha256, "package binding SHA")
    binding = read_json(Path(args.binding))
    need(binding["schema"] == "hepta.research.mem-direct-final-package-binding.v2"
         and binding["original_test_job"] == JOB, "package lineage")
    original = checked_json(binding["test_collection"])
    need(binding["test_collection"]["path"] == str(TESTED / "COLLECTION_RESULT.json")
         and binding["test_collection"]["sha256"] == "35de862d4d02eb752a0184f443a29f26f0ff9a481cd5c79f400c7f0c4dd3dc36", "original collection identity")
    need(original["collection_status"] == "COMPLETE" and original["original_job"] == JOB
         and original["confirmed_rust_tests"] == 583 and original["six_new_once"] is True, "unique original test")
    need(binding["source_manifest"] == original["source_manifest"], "source revision separate from request digest")
    checked_json(binding["source_manifest"])
    final = checked_json(binding["final_observation"])
    need(binding["final_observation"]["path"] == str(FINAL / "final/OBSERVATION_RESULT.json")
         and final["phase"] == "final" and final["observation_complete"]
         and final["original_command_succeeded"] and final["scope_gate_passed"]
         and final["frontiers_and_originals_unchanged_during_observation"]
         and final["diff_check_exit"] == 0, "final observation not complete")
    need(binding["final_source_manifest"] == final["snapshot_manifest"], "final manifest binding")
    snapshot = checked_json(binding["final_source_manifest"])
    need(snapshot["phase"] == "final" and snapshot["original_test_job"] == JOB
         and snapshot["original_source_manifest"] == binding["source_manifest"]
         and len(snapshot["files"]) == 12 and not snapshot["outside_paths"]
         and not snapshot["missing_paths"], "final twelve/lineage")
    for row in snapshot["files"]:
        pin = row["after"]["retained"]
        need(pin["path"] == str(FINAL / "final/FINAL_SOURCE" / row["repo_path"]), "retained final source")
        actual = file_pin(Path(pin["path"]))
        need(all(actual[k] == pin[k] for k in ("path", "bytes", "sha256")), "final source identity")
    first = {"path": "/home/alex/work/cell-fcf2-mem-direct-stage-a-failure-delivery-20261224-v1/STAGE_A_COMPILE_FAILURE_V1.tar.gz",
        "bytes": 4476006, "sha256": "f97b7f6e4f3a1df603e401927f46d40a3bd37d436ba457cbaf649fb15555254a"}
    need(binding["first_failure_reference"] == first, "retain separately delivered first failure")
    restored = checked_json(binding["scope_restoration"])
    need(binding["scope_restoration"]["path"] == str(FINAL / "scope-restoration/ROOT_SCOPE_RESTORATION_V2.json")
         and restored["status"] == "COMPLETE" and len(restored["restored"]) == 2
         and restored["all_12_post_fix_candidates_unchanged"] and restored["all_16_guards_unchanged"], "scope restoration evidence")
    fixed = {"original_test": (JOB, 0),
        "failed_metadata_collector": ("1a2a7256c34-d253-19da2", 1),
        "successful_metadata_closure": (COLLECT_JOB, 0),
        "original_fix": ("1a2a72c9d6b-d253-19e9a", 0),
        "post_fix_scope_observer": ("1a2a734bfd6-d253-19fc4", 1),
        "scope_restoration": ("1a2a73dc497-d253-1a10f", 0),
        "original_fmt": ("1a2a73e18da-d253-1a11c", 0)}
    jobs = binding["original_jobs"]
    need(set(jobs) == set(fixed) | {"final_observer"}, "exact original stages")
    need(len({j["job_id"] for j in jobs.values()}) == 8, "duplicate job roles")
    need(snapshot["original_command_job"] == jobs["original_fmt"]["job_id"], "fmt source lineage")
    for role, row in jobs.items():
        job = row["job_id"]
        need(job and all(ch.isalnum() or ch == "-" for ch in job), "runtime path")
        if role in fixed:
            need((job, row["expected_exit"]) == fixed[role], "original stage identity")
        else:
            need(row["expected_exit"] == 0, "final observer must succeed")
        exit_record = terminal(job, row["expected_exit"])
        status = checked_json(row["authoritative_status"])
        request = read_json(RUNTIME / job / "request.json")
        need(request["job_id"] == job and request["request_digest"] == row["request_digest"], "original request binding")
        need(status["job_id"] == job and status["launch_nonce"] == request["launch_nonce"]
             and exit_record["launch_nonce"] == request["launch_nonce"]
             and status["terminal_publication_confirmed"] is True, "original h identity")
        for key in ("exit_code", "cancelled", "timed_out", "output_complete", "output_durable", "at_unix_ms"):
            need(status[key] == exit_record[key], "h and raw terminal mismatch")
    scopes = [
        ("successful-collection", TESTED, False),
        ("failed-metadata-collector", Path("/home/alex/work/cell-fcf2-mem-direct-phase-a-test-evidence-20261224-v2"), False),
        ("finalization", FINAL, False),
        ("source/collector-v2", BASE / "terminal-collector-v2", False),
        ("source/closure-v2r2", BASE / "terminal-closure-v2r2", False),
        ("source/finalization", BASE / "finalization-metadata-v2", False),
        ("source/scope-restoration", BASE / "scope-restoration-v2", False),
        ("source/applied-v2", BASE / "stage-a-v2", False),
    ]
    scopes += [("original-runtime/" + role, RUNTIME / row["job_id"], False) for role, row in sorted(jobs.items())]
    originals, members = {}, {}
    def add_file(name, pin):
        need(name not in members, "duplicate member")
        members[name] = {"kind": "file", **pin}
    for prefix, root, _ in scopes:
        frontier = tree(root)
        originals[prefix] = frontier
        for d in frontier["directories"]:
            name = prefix if d["relative"] == "." else prefix + "/" + d["relative"]
            need(name not in members, "duplicate directory")
            members[name] = {"kind": "directory", "path": d["path"], "stat_identity": d["stat_identity"]}
        for pin in frontier["files"]:
            add_file(prefix + "/" + pin["relative"], pin)
    for name in ("FULL_TEST_EXECUTION_REQUEST_V1.json", "TERMINAL_COLLECTION_AND_FINALIZATION_PLAN_V1.json"):
        add_file("source/plans/" + name, file_pin(BASE / name))
    add_file("packaging/package_stage_a_final_v2.py", file_pin(Path(__file__).resolve()))
    add_file("packaging/PACKAGING_PLAN_V2.json", file_pin(Path(__file__).with_name("PACKAGING_PLAN_V2.json")))
    add_file("packaging/PACKAGE_BINDING_V2.json", binding_pin)
    for role, row in sorted(jobs.items()):
        add_file("packaging/authoritative-status/" + role + ".json", file_pin(Path(row["authoritative_status"]["path"])))
    need(len(members) + 3 <= MAX_MEMBERS, "total bounded member count")
    total = sum(x.get("bytes", 0) for x in members.values())
    need(total <= MAX_TOTAL and shutil.disk_usage(OUT.parent).free >= 3 * total + (128 << 20), "payload/disk reserve")
    need(not os.path.lexists(OUT), "create-only delivery")
    OUT.mkdir()
    (OUT / "parts").mkdir()
    write(OUT / "PACKAGE_BEGIN.json", encode({"schema": "hepta.research.mem-direct-final-package-begin.v2",
        "binding": binding_pin, "original_test": JOB, "original_unique_tests": 583,
        "metadata_only": True, "new_build_test_scientific_calls": 0, "monotonic_start_ns": START}))
    description = ("Retained Stage A V2: 583 passed; six new tests each once within that cohort. "
        "The original suite includes existing numeric/training-prediction regressions. This does not imply "
        "a new HIA f0 qualification or formal E access. Failed metadata collector, successful UUID closure, "
        "scoped fix, failed scope observation, two-file restoration, format and final observation are preserved. "
        "Full original logs, attributed JUnit, tested12, final12 and source frontiers are included. Tested and "
        "final bytes remain distinct; no post-fix/fmt tests. Stage B plans remain unexecuted. The first "
        "compilation failure is referenced by its separately delivered immutable archive pin. No sharedtarget, "
        "current worktree/JUnit, Git repository/refs, binaries, official study or E payload is opened. "
        "Original nested costs are never added; future legitimate Git changes are not tested-source drift. "
        "This packaging executes no builds, tests, formatting, model/native calls or Git commands.\n").encode()
    write(OUT / "README.txt", description)
    manifest = {"schema": "hepta.research.mem-direct-final-archive-manifest.v2",
        "binding": binding_pin, "original_test_job": JOB, "original_request_digest": DIGEST,
        "source_manifest": binding["source_manifest"], "original_unique_tests": 583,
        "six_new_tests_are_included_not_additional": True, "first_failure_reference_only": first,
        "payload_members": members, "source_directory_frontiers_before": originals,
        "payload_file_bytes": total, "no_original_mutation": True, "archive_mtime": 0}
    write(OUT / "MEMBER_MANIFEST_V2.json", encode(manifest))
    archive_members = dict(members)
    for name in ("PACKAGE_BEGIN.json", "README.txt", "MEMBER_MANIFEST_V2.json"):
        archive_members[name] = {"kind": "file", **file_pin(OUT / name)}
    archive = OUT / "STAGE_A_SUCCESS_AND_FINAL_V2.tar.gz"
    with archive.open("xb") as raw:
        with gzip.GzipFile(fileobj=raw, mode="wb", filename="", mtime=0, compresslevel=6) as gz:
            with tarfile.open(fileobj=gz, mode="w|", format=tarfile.PAX_FORMAT) as tar:
                for name in sorted(archive_members):
                    check()
                    row = archive_members[name]
                    info = tarfile.TarInfo(name)
                    info.uid = info.gid = 0
                    info.uname = info.gname = ""
                    info.mtime = 0
                    info.mode = stat.S_IMODE(row["stat_identity"][2])
                    if row["kind"] == "directory":
                        info.type = tarfile.DIRTYPE
                        tar.addfile(info)
                    else:
                        info.size = row["bytes"]
                        p = Path(row["path"])
                        if stable(p.lstat()) != row["stat_identity"]:
                            raise ValueError("member changed before archive")
                        with p.open("rb") as stream:
                            tar.addfile(info, stream)
                tar.members.clear()
        raw.flush()
        os.fsync(raw.fileno())
    seen = set()
    with tarfile.open(archive, "r|gz") as tar:
        for member in tar:
            check()
            name = member.name.rstrip("/") if member.isdir() else member.name
            if name not in archive_members or name in seen:
                raise ValueError("unexpected or duplicate archive member")
            row = archive_members[name]
            seen.add(name)
            if row["kind"] == "directory":
                if not member.isdir():
                    raise ValueError("archive directory mismatch")
            else:
                if not member.isfile() or member.size != row["bytes"]:
                    raise ValueError("archive member type or length")
                digest = hashlib.sha256()
                with tar.extractfile(member) as stream:
                    while block := stream.read(1 << 20):
                        check()
                        digest.update(block)
                if digest.hexdigest() != row["sha256"]:
                    raise ValueError("archive member hash")
            tar.members.clear()
    if seen != set(archive_members):
        raise ValueError("archive member coverage")
    for prefix, root, _ in scopes:
        if tree(root) != originals[prefix]:
            raise ValueError("original directory frontier changed")
    for row in members.values():
        if row["kind"] == "file" and file_pin(Path(row["path"])) != {k: v for k, v in row.items() if k not in ("kind", "relative")}:
            raise ValueError("original file changed after archive")
    whole = file_pin(archive)
    parts, combined = [], hashlib.sha256()
    with archive.open("rb") as stream:
        while data := stream.read(PIECE):
            check()
            path = OUT / "parts" / ("part-%04d.bin" % len(parts))
            write(path, data)
            part = file_pin(path)
            combined.update(data)
            parts.append(part)
    if sum(p["bytes"] for p in parts) != whole["bytes"] or combined.hexdigest() != whole["sha256"]:
        raise ValueError("part concatenation mismatch")
    index = {"schema": "hepta.research.mem-direct-success-final-delivery.v2", "status": "COMPLETE",
        "archive": whole, "archive_member_count": len(archive_members),
        "payload_members": len(members), "payload_regular_files": sum(x["kind"] == "file" for x in members.values()),
        "payload_file_bytes": total, "member_manifest": file_pin(OUT / "MEMBER_MANIFEST_V2.json"),
        "all_archive_file_pins": {k: v for k, v in archive_members.items() if v["kind"] == "file"},
        "part_limit_bytes": PIECE, "parts": parts, "parts_exact_concatenation": True,
        "original_frontiers_unchanged": True, "all_members_verified": True,
        "original_test_job": JOB, "confirmed_unique_tests": 583, "six_new_within_583": True,
        "final_is_not_claimed_as_recompiled": True, "first_failure_reference_only": first,
        "no_current_git_or_worktree_state_requirement": True, "new_build_test_scientific_calls": 0,
        "packaging_observed_monotonic_ns": time.monotonic_ns() - START,
        "packaging_final_index_and_transfer_writes_unmeasured": True}
    write(OUT / "DELIVERY_INDEX_V2.json", encode(index))
    transfer = {"schema": "hepta.research.mem-direct-success-final-transfer.v2", "status": "COMPLETE",
        "archive": whole, "index": file_pin(OUT / "DELIVERY_INDEX_V2.json"),
        "member_manifest": index["member_manifest"], "member_count": len(archive_members),
        "part_limit_bytes": PIECE, "parts": parts, "concatenation_order": "ascending part filename",
        "all_members_verified": True, "original_frontiers_unchanged": True,
        "original_test_job": JOB, "unique_tests": 583, "new_build_test_scientific_calls": 0,
        "first_failure_reference_only": first, "requires_authoritative_packaging_exit_zero": True}
    write(OUT / "TRANSFER_INDEX_V2.json", encode(transfer))
    check()
    print(json.dumps({"status": "COMPLETE", "archive": whole,
        "transfer": file_pin(OUT / "TRANSFER_INDEX_V2.json"), "parts": len(parts),
        "members": len(archive_members), "new_scientific_calls": 0}, sort_keys=True))

if __name__ == "__main__":
    try:
        main()
    except BaseException:
        if OUT.is_dir() and not (OUT / "PACKAGE_FAILURE.txt").exists():
            write(OUT / "PACKAGE_FAILURE.txt", traceback.format_exc().encode())
        raise
