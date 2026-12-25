#!/usr/bin/env python3
"""Package existing Stage B success/final evidence; zero new execution."""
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
OUT = Path("/home/alex/work/cell-fcf2-mem-direct-stage-b-success-delivery-20261224-v1")
TESTED = Path("/home/alex/work/cell-fcf2-mem-direct-stage-b-test-evidence-20261224-v1")
FINAL = Path("/home/alex/work/cell-fcf2-mem-direct-stage-b-finalization-20261224-v1")
RUNTIME = Path("/home/alex/.local/state/hepta-runtime-mac-worker/jobs")
JOB = "1a2a74cfa5f-d253-1a336"
DIGEST = "b0beb7dce23e979530c6f17b0f1f90cd4bb8730267a050aabd8e92624b2baee1"
COLLECT_JOB = "1a2a7572515-d253-1a4a2"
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
    need(binding["schema"] == "hepta.research.mem-direct-stage-b-final-package-binding.v1"
         and binding["original_test_job"] == JOB, "package lineage")
    original = checked_json(binding["test_collection"])
    need(binding["test_collection"]["path"] == str(TESTED / "COLLECTION_RESULT.json")
         and binding["test_collection"]["sha256"] == "5fadc173e0073d5693f826696b136a33926a8182203b3f354290a729354bfa7b", "original collection identity")
    need(original["collection_status"] == "COMPLETE" and original["original_job"] == JOB
         and original["confirmed_rust_tests"] == 5 and original["five_new_once"] is True, "unique original test")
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
         and len(snapshot["files"]) == 2 and not snapshot["outside_paths"]
         and not snapshot["missing_paths"], "final two/lineage")
    for row in snapshot["files"]:
        pin = row["after"]["retained"]
        need(pin["path"] == str(FINAL / "final/FINAL_SOURCE" / row["repo_path"]), "retained final source")
        actual = file_pin(Path(pin["path"]))
        need(all(actual[k] == pin[k] for k in ("path", "bytes", "sha256")), "final source identity")
    parent_reference = {"commit": "39d15a87b7b075578e1f837be9cbe26edb4d3055",
        "tree": "52a4c1e1ffc10b2ad22efabcde5d3fc1589cb5d6",
        "stage_a_final_manifest": {"path": str(BASE.parent / "cell-fcf2-mem-direct-stage-a-finalization-20261224-v2/final/SOURCE_SNAPSHOT_MANIFEST_V2.json"),
            "bytes": 20976, "sha256": "b1915668ec5c5529c43bf8f38a399a3e77d3e8ad36c5cc6ccab2e061298e8d1a"}}
    need(binding["parent_implementation_reference"] == parent_reference, "published parent reference")
    checked_json(parent_reference["stage_a_final_manifest"])
    restored = checked_json(binding["scope_restoration"])
    need(binding["scope_restoration"]["path"] == str(FINAL / "scope-restoration/ROOT_SCOPE_RESTORATION_V1.json")
         and restored["status"] == "COMPLETE" and len(restored["restored"]) == 2
         and restored["all_2_post_fix_candidates_unchanged"] and restored["all_28_guards_unchanged"], "scope restoration evidence")
    need(final["original_scope_restoration"]["result"] == binding["scope_restoration"]
         and final["original_scope_restoration"]["job_id"] == "1a2a7653485-d253-1a6a6",
         "final observation binds original restoration")
    publication = binding["publication_observation"]
    need(publication["product"]["commit"] == "c96eb633e3617ac83d67c810899d8592cff073d9"
         and publication["product"]["tree"] == "678488c0cf690b9a2844c46c2ac1abf53eb5194d"
         and publication["product"]["parent"] == parent_reference["commit"],
         "root-reported actual publication observation")
    fixed = {"source_preparation": ("1a2a74ba228-d253-1a30b", 0),
        "original_test": (JOB, 0), "successful_metadata_collection": (COLLECT_JOB, 0),
        "original_fix": ("1a2a757d706-d253-1a4b7", 0),
        "post_fix_scope_observer": ("1a2a75da0c2-d253-1a583", 1),
        "scope_restoration": ("1a2a7653485-d253-1a6a6", 0),
        "original_fmt": ("1a2a765b75b-d253-1a6bf", 0),
        "final_observer": ("1a2a7699b6e-d253-1a74e", 0)}
    jobs = binding["original_jobs"]
    need(set(jobs) == set(fixed), "exact original stages")
    need(jobs["original_test"]["request_digest"] == DIGEST, "fixed original request digest")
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
        ("source-preparation", Path("/home/alex/work/cell-fcf2-mem-direct-stage-b-preparation-20261224-v1"), False),
        ("successful-collection", TESTED, False), ("finalization", FINAL, False),
        ("source/preparation", BASE / "stage-b-preparation-v1", False),
        ("source/collector", BASE / "stage-b-collector-v1", False),
        ("source/collector-peer", BASE / "stage-b-collector-peer-v1", False),
        ("source/restoration", BASE / "stage-b-restoration-v1", False),
        ("source/original-tests", BASE / "stage-b", False),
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
    for name in ("SOURCE_MANIFEST_STAGE_B_V1.json", "STAGE_B_TEST_PLAN_V1.json",
                 "STAGE_B_OWNED_TESTS_V1.patch", "prepare_stage_a_v1.py"):
        add_file("source/plans/" + name, file_pin(BASE / name))
    add_file("source/parent/STAGE_A_FINAL_SOURCE_MANIFEST.json",
             file_pin(Path(parent_reference["stage_a_final_manifest"]["path"])))
    restoration_preparation = checked_json(restored["preparation"])
    for row in restoration_preparation["files"]:
        add_file("source/retained-complete-parent/" + row["repo_path"], file_pin(Path(row["parent"]["path"])))
    add_file("packaging/package_stage_b_final_v1.py", file_pin(Path(__file__).resolve()))
    add_file("packaging/PACKAGING_PLAN_V1.json", file_pin(Path(__file__).with_name("PACKAGING_PLAN_V1.json")))
    add_file("packaging/PACKAGE_BINDING_V1.json", binding_pin)
    for role, row in sorted(jobs.items()):
        add_file("packaging/authoritative-status/" + role + ".json", file_pin(Path(row["authoritative_status"]["path"])))
    need(len(members) + 3 <= MAX_MEMBERS, "total bounded member count")
    total = sum(x.get("bytes", 0) for x in members.values())
    need(total <= MAX_TOTAL and shutil.disk_usage(OUT.parent).free >= 3 * total + (128 << 20), "payload/disk reserve")
    need(not os.path.lexists(OUT), "create-only delivery")
    OUT.mkdir()
    (OUT / "parts").mkdir()
    write(OUT / "PACKAGE_BEGIN.json", encode({"schema": "hepta.research.mem-direct-stage-b-final-package-begin.v1",
        "binding": binding_pin, "original_test": JOB, "original_unique_tests": 5,
        "metadata_only": True, "new_build_test_scientific_calls": 0, "monotonic_start_ns": START}))
    description = ("Retained Stage B: the single original target passed five tests, each once. "
        "They exercise actual parameter/artifact owners, original decoder/currentness/receipts and checked "
        "candidates using explicit fixtures. Parent Stage A 583 is a separate source/test cohort and is not added. "
        "Full original logs, attributed original JUnit, tested2, published parent12 and final2 are retained. "
        "Original fix succeeded; its scope observer failed on two parent files. Complete two-file restoration, "
        "format and final observation are retained with their original runtime records. Tested and formatted "
        "final bytes remain distinct; no after-fix/fmt tests. Companion credit-owner/native integration or "
        "production adoption is not claimed by these five tests. The complete published parent is identified "
        "by Git commit/tree and source frontiers; neither its live checkout nor the separate Stage A archive "
        "is repackaged. No sharedtarget, current worktree/JUnit, Git repository/refs, binaries, official study "
        "or E payload is opened. Original nested costs are never added; unavailable measurements remain null. "
        "This packaging executes no builds, tests, formatting, model/native calls or Git commands.\n").encode()
    write(OUT / "README.txt", description)
    manifest = {"schema": "hepta.research.mem-direct-stage-b-final-archive-manifest.v1",
        "binding": binding_pin, "original_test_job": JOB, "original_request_digest": DIGEST,
        "source_manifest": binding["source_manifest"], "original_unique_tests": 5,
        "five_tests_are_entire_target": True, "parent_implementation_reference": parent_reference,
        "payload_members": members, "source_directory_frontiers_before": originals,
        "root_publication_observation": publication,
        "payload_file_bytes": total, "no_original_mutation": True, "archive_mtime": 0}
    write(OUT / "MEMBER_MANIFEST_V1.json", encode(manifest))
    archive_members = dict(members)
    for name in ("PACKAGE_BEGIN.json", "README.txt", "MEMBER_MANIFEST_V1.json"):
        archive_members[name] = {"kind": "file", **file_pin(OUT / name)}
    archive = OUT / "STAGE_B_SUCCESS_AND_FINAL_V1.tar.gz"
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
    index = {"schema": "hepta.research.mem-direct-stage-b-success-final-delivery.v1", "status": "COMPLETE",
        "archive": whole, "archive_member_count": len(archive_members),
        "payload_members": len(members), "payload_regular_files": sum(x["kind"] == "file" for x in members.values()),
        "payload_file_bytes": total, "member_manifest": file_pin(OUT / "MEMBER_MANIFEST_V1.json"),
        "all_archive_file_pins": {k: v for k, v in archive_members.items() if v["kind"] == "file"},
        "part_limit_bytes": PIECE, "parts": parts, "parts_exact_concatenation": True,
        "original_frontiers_unchanged": True, "all_members_verified": True,
        "original_test_job": JOB, "confirmed_unique_tests": 5, "parent_stage_a_tests_not_added": True,
        "root_publication_observation": publication,
        "final_is_not_claimed_as_recompiled": True, "parent_implementation_reference": parent_reference,
        "no_current_git_or_worktree_state_requirement": True, "new_build_test_scientific_calls": 0,
        "packaging_observed_monotonic_ns": time.monotonic_ns() - START,
        "packaging_final_index_and_transfer_writes_unmeasured": True}
    write(OUT / "DELIVERY_INDEX_V1.json", encode(index))
    transfer = {"schema": "hepta.research.mem-direct-stage-b-success-final-transfer.v1", "status": "COMPLETE",
        "archive": whole, "index": file_pin(OUT / "DELIVERY_INDEX_V1.json"),
        "member_manifest": index["member_manifest"], "member_count": len(archive_members),
        "part_limit_bytes": PIECE, "parts": parts, "concatenation_order": "ascending part filename",
        "all_members_verified": True, "original_frontiers_unchanged": True,
        "original_test_job": JOB, "unique_tests": 5, "new_build_test_scientific_calls": 0,
        "parent_implementation_reference": parent_reference, "root_publication_observation": publication,
        "requires_authoritative_packaging_exit_zero": True}
    write(OUT / "TRANSFER_INDEX_V1.json", encode(transfer))
    check()
    print(json.dumps({"status": "COMPLETE", "archive": whole,
        "transfer": file_pin(OUT / "TRANSFER_INDEX_V1.json"), "parts": len(parts),
        "members": len(archive_members), "new_scientific_calls": 0}, sort_keys=True))

if __name__ == "__main__":
    try:
        main()
    except BaseException:
        if OUT.is_dir() and not (OUT / "PACKAGE_FAILURE.txt").exists():
            write(OUT / "PACKAGE_FAILURE.txt", traceback.format_exc().encode())
        raise
