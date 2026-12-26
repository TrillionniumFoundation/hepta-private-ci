#!/usr/bin/env python3
"""Read-only collection of the frozen owner chain; no candidate imports or subprocess."""
import time
START_NS = time.monotonic_ns()
import argparse
import contextlib
import gzip
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import stat
import sys
import tarfile
import traceback

CHUNK = 1024 * 1024
LIMIT = {}
OUT = None
WRITTEN = 0
DEADLINE_NS = START_NS + 540 * 1_000_000_000


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def clock():
    require(time.monotonic_ns() < DEADLINE_NS, "collector wall limit")


def state(s):
    return {k: getattr(s, k) for k in (
        "st_dev", "st_ino", "st_mode", "st_nlink", "st_uid", "st_gid",
        "st_size", "st_mtime_ns", "st_ctime_ns")}


def absolute(path):
    p = Path(path)
    require(p.is_absolute() and ".." not in p.parts, "absolute path required")
    return p


def parents(path):
    p = absolute(path)
    for d in reversed(p.parents):
        require(stat.S_ISDIR(d.lstat().st_mode), "non-directory/symlink ancestor")
    return p


@contextlib.contextmanager
def regular(path, max_bytes=None):
    p = parents(path)
    before = p.lstat()
    require(stat.S_ISREG(before.st_mode) and before.st_nlink == 1, "not single-link regular")
    require(0 <= before.st_size <= (max_bytes if max_bytes is not None else LIMIT.get("max_file_bytes", 33554432)), "file size limit")
    fd = os.open(p, os.O_RDONLY | os.O_NOFOLLOW)
    with os.fdopen(fd, "rb") as f:
        require(state(os.fstat(f.fileno())) == state(before), "open identity changed")
        yield f, before
        require(state(os.fstat(f.fileno())) == state(before), "opened file changed")
    require(state(p.lstat()) == state(before), "path identity changed")


def inspect(path, expected=None, capture=False, max_bytes=None, capture_max=None):
    clock()
    with regular(path, max_bytes) as (f, before):
        if capture:
            require(before.st_size <= (capture_max if capture_max is not None else LIMIT.get("metadata_read_max", 131072)), "metadata cap")
        sha = hashlib.sha256()
        git = hashlib.sha1(b"blob " + str(before.st_size).encode("ascii") + b"\0")
        chunks = [] if capture else None
        total = 0
        while True:
            clock()
            chunk = f.read(CHUNK)
            if not chunk:
                break
            total += len(chunk)
            require(total <= before.st_size, "file grew")
            sha.update(chunk)
            git.update(chunk)
            if capture:
                chunks.append(chunk)
        require(total == before.st_size, "short file")
    row = {"path": str(path), "bytes": total, "sha256": sha.hexdigest(),
           "git_blob_oid": git.hexdigest(), "stat": state(before)}
    if expected is not None:
        require(all(row[k] == expected[k] for k in ("path", "bytes", "sha256")), "pin mismatch: " + str(path))
    return row, b"".join(chunks) if capture else None


def json_pin(pin):
    _, data = inspect(pin["path"], pin, True)
    return json.loads(data)


def sync_dir(path):
    fd = os.open(path, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


class BoundedWriter:
    def __init__(self, raw, cap):
        self.raw, self.cap, self.count = raw, cap, 0

    def write(self, data):
        global WRITTEN
        clock()
        require(self.count + len(data) <= self.cap, "output file cap")
        require(WRITTEN + len(data) <= LIMIT["max_output_bytes"], "total output cap")
        n = self.raw.write(data)
        require(n == len(data), "short output write")
        self.count += n
        WRITTEN += n
        return n

    def tell(self):
        return self.count

    def flush(self):
        self.raw.flush()


@contextlib.contextmanager
def create_file(path, cap):
    p = parents(path)
    fd = os.open(p, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    with os.fdopen(fd, "wb") as f:
        try:
            yield BoundedWriter(f, cap)
        finally:
            f.flush()
            os.fsync(f.fileno())
    sync_dir(p.parent)


def encoded(obj):
    return (json.dumps(obj, sort_keys=True, ensure_ascii=False, indent=2) + "\n").encode("utf-8")


def write_json(name, obj):
    data = encoded(obj)
    with create_file(OUT / name, LIMIT["max_file_bytes"]) as f:
        f.write(data)
    return inspect(OUT / name)[0]


def write_jsonl(name, rows):
    with create_file(OUT / name, LIMIT["max_file_bytes"]) as f:
        for row in rows:
            f.write((json.dumps(row, sort_keys=True, ensure_ascii=False) + "\n").encode("utf-8"))
    return inspect(OUT / name)[0]


def safe_member(name):
    p = PurePosixPath(name)
    require(name and not p.is_absolute() and all(x not in ("", ".", "..") for x in p.parts), "unsafe member")
    require(str(p) == name and "\0" not in name, "noncanonical member")
    return name


def original_gates(cfg):
    g = {name: json_pin(pin) for name, pin in cfg["gates"].items() if not name.endswith("_md")}
    full = g["test_collection"]
    require(full["collection_status"] == "COMPLETE" and full["original_exit"] == 0, "test collection")
    require(full["confirmed_tests"] == 403 and full["all_seventeen_new_once"] is True, "403/17 count")
    require(full["counts"]["xml_counts"] == {"error": 0, "failure": 0, "passed": 403, "skipped": 0, "testcases": 403}, "XML counts")
    require(full["counts"]["run_uuid"] == cfg["attribution"]["run_uuid"], "original UUID")
    require(full["source_inputs_unchanged"] is True and full["cost"]["complete_scientific_active_ns"] is None, "test source/cost")
    require(g["old_failure_collection"]["original_exit"] == 101, "old compile failure")
    require(g["old_failure_collection"]["confirmed_tests"] is None, "old unknown count")
    require(g["failed_apply"]["mutation_attempted"] is False and g["failed_apply"]["os_replace_returned"] is False, "original failed apply")
    require(g["manual_apply"]["status"] == "APPLIED_SOURCE_ONLY_NOT_RECOMPILED", "manual apply")
    require(g["manual_apply"]["not_formatting_only"] is True and g["manual_apply"]["windows_test_execution"] is False, "manual attribution")
    require(g["peer_review"]["status"] == "GO_STATIC_WITH_LIMITS" and g["peer_review"]["direction"] == "POST_FIX_TO_FINAL", "peer scope")
    final_sources = []
    source_names = None
    for key in ("tested_manifest", "postfix_manifest", "final_manifest"):
        manifest = g[key]
        require(manifest["combined_paths"] == 37 and len(manifest["files"]) == 26 and len(manifest["inherited_a_unchanged"]) == 11, "source count")
        require(manifest["parent"] == cfg["qualification_parent"] and manifest["tree"] == cfg["qualification_tree"], "qualification parent")
        if key != "tested_manifest":
            require(manifest["missing_paths"] == [] and manifest["outside_paths"] == [], "source scope")
            require(manifest["no_after_fix_or_format_tests"] is True, "post-test boundary")
        seen = set()
        for inherited, rows in ((False, manifest["files"]), (True, manifest["inherited_a_unchanged"])):
            for item in rows:
                require(item["repo_path"] not in seen, "duplicate source")
                seen.add(item["repo_path"])
                pin = item["retained"] if key == "tested_manifest" else item["after"]["retained"]
                row, _ = inspect(pin["path"], pin)
                if key == "final_manifest":
                    blob = item.get("git_blob") if inherited else item["after"]["git_blob"]
                    require(blob == row["git_blob_oid"], "retained Git blob")
                    final_sources.append({"repo_path": item["repo_path"], "inherited_a": inherited, "original": row})
        require(source_names is None or seen == source_names, "snapshot path set")
        source_names = seen
    return g, final_sources


def runtime_gates(cfg):
    summaries = []
    for job in cfg["runtime_jobs"]:
        req, end, witness = (json_pin(job[k]) for k in ("request", "exit", "witness"))
        for obj in (req, end, witness):
            require(obj["job_id"] == job["job_id"] and obj["launch_nonce"] == job["launch_nonce"], "runtime identity")
        require(req["request_digest"] == job["request_digest"], "request digest")
        require(end["exit_code"] == job["expected_exit_code"] and end["at_unix_ms"] == job["terminal_unix_ms"], "terminal outcome")
        require(witness["exit_sha256"] == job["exit"]["sha256"], "exit witness")
        require(end["output_complete"] is True and end["output_durable"] is True and not end["timed_out"] and not end["cancelled"], "terminal incomplete")
        d = Path(cfg["runtime_root"]) / job["job_id"]
        started_row, started_raw = inspect(d / "started.json", capture=True)
        started = json.loads(started_raw)
        require(started["job_id"] == job["job_id"] and started["launch_nonce"] == job["launch_nonce"], "start identity")
        require(started["at_unix_ms"] <= end["at_unix_ms"], "time order")
        for stream in ("stdout", "stderr"):
            row, _ = inspect(d / (stream + ".log"))
            sizes = end["log_bytes"][stream]
            require(sizes["seen"] == sizes["stored"] == row["bytes"], "truncated stream")
            require(end["log_synced"][stream] is True and end["log_errors"][stream] is None and end["log_truncated"][stream] is False, "unsynced stream")
        summaries.append({**job, "started": started_row,
                          "supervisor_realtime_span_ms": end["at_unix_ms"] - started["at_unix_ms"],
                          "complete_scientific_active_ns": None, "cpu_ns": None, "peak_rss_bytes": None})
    return summaries


def inventory(cfg):
    rows, directories, names, sources = [], {}, set(), set()
    total = 0

    def add(path, member):
        nonlocal total
        safe_member(member)
        require(member not in names and str(path) not in sources, "duplicate inventory")
        require(len(rows) < LIMIT["max_files"], "member limit")
        row, _ = inspect(path)
        row["member"] = member
        total += row["bytes"]
        require(total <= LIMIT["max_original_bytes"], "original bytes limit")
        names.add(member)
        sources.add(str(path))
        rows.append(row)

    def walk(path, prefix, depth):
        clock()
        require(depth <= LIMIT["max_depth"] and len(directories) < LIMIT["max_directories"], "directory limit")
        p = parents(path)
        before = p.lstat()
        require(stat.S_ISDIR(before.st_mode), "non-directory root")
        require(str(p) not in directories, "overlapping roots")
        directories[str(p)] = state(before)
        with os.scandir(p) as scan:
            entries = []
            for entry in scan:
                clock()
                require(len(entries) < LIMIT["max_files"] + LIMIT["max_directories"], "directory entry limit")
                entries.append(entry)
        for entry in sorted(entries, key=lambda e: e.name):
            require(entry.name not in (".", "..") and "/" not in entry.name, "bad leaf")
            child = p / entry.name
            kind = entry.stat(follow_symlinks=False).st_mode
            if stat.S_ISDIR(kind):
                walk(child, prefix + "/" + entry.name, depth + 1)
            else:
                require(stat.S_ISREG(kind), "symlink/special source")
                add(child, prefix + "/" + entry.name)
        require(state(p.lstat()) == state(before), "directory changed during scan")

    for root in cfg["roots"]:
        walk(root["path"], "roots/" + root["label"], 0)
    for item in cfg["static_files"]:
        add(item["path"], item["label"])
    for job in cfg["runtime_jobs"]:
        d = Path(cfg["runtime_root"]) / job["job_id"]
        for name in cfg["runtime_files"]:
            add(d / name, "runtime/" + job["job_id"] + "/" + name)
        for name in cfg["runtime_optional"]:
            if os.path.lexists(d / name):
                add(d / name, "runtime/" + job["job_id"] + "/" + name)
    return sorted(rows, key=lambda r: r["member"]), directories


class HashReader:
    def __init__(self, raw, size):
        self.raw, self.remaining = raw, size
        self.sha = hashlib.sha256()

    def read(self, n=-1):
        clock()
        require(0 <= n <= CHUNK, "unbounded tar read")
        data = self.raw.read(min(n, self.remaining))
        self.remaining -= len(data)
        self.sha.update(data)
        return data


def archive_rows(rows):
    archive = OUT / "OWNER_COMPLETE_RAW_V1.tar.gz"
    with create_file(archive, LIMIT["max_archive_bytes"]) as target:
        with gzip.GzipFile(filename="", mode="wb", compresslevel=6, fileobj=target, mtime=0) as gz:
            with tarfile.open(fileobj=gz, mode="w|", format=tarfile.PAX_FORMAT) as tar:
                for row in rows:
                    clock()
                    with regular(row["path"]) as (source, before):
                        require(state(before) == row["stat"], "archive source identity")
                        member = tarfile.TarInfo(row["member"])
                        member.size, member.mode, member.mtime = row["bytes"], stat.S_IMODE(before.st_mode), 0
                        member.uid = member.gid = 0
                        reader = HashReader(source, row["bytes"])
                        tar.addfile(member, reader)
                        require(reader.remaining == 0 and reader.sha.hexdigest() == row["sha256"], "archive copied bytes")
                    tar.members.clear()
    return inspect(archive, max_bytes=LIMIT["max_archive_bytes"])[0]


def verify_archive(archive, rows):
    count = 0
    with regular(archive["path"], LIMIT["max_archive_bytes"]) as (source, before):
        require(state(before) == archive["stat"], "archive identity")
        with gzip.GzipFile(fileobj=source, mode="rb") as gz:
            with tarfile.open(fileobj=gz, mode="r|", stream=True) as tar:
                for member in tar:
                    require(count < len(rows), "extra archive member")
                    row = rows[count]
                    require(member.isreg() and member.name == row["member"] and member.size == row["bytes"], "archive member mismatch")
                    require(member.mode == stat.S_IMODE(row["stat"]["st_mode"]), "archive mode")
                    item = tar.extractfile(member)
                    require(item is not None, "missing archive stream")
                    digest = hashlib.sha256()
                    with regular(row["path"]) as (original, st):
                        require(state(st) == row["stat"], "reopen source identity")
                        remaining = row["bytes"]
                        while remaining:
                            clock()
                            n = min(CHUNK, remaining)
                            left, right = item.read(n), original.read(n)
                            require(len(left) == n and left == right, "member differs from original")
                            digest.update(left)
                            remaining -= n
                        require(item.read(1) == b"" and original.read(1) == b"", "member/source extra bytes")
                    require(digest.hexdigest() == row["sha256"], "member SHA")
                    tar.members.clear()
                    count += 1
            tail = gz.read(tarfile.RECORDSIZE + 1)
            require(len(tail) <= tarfile.RECORDSIZE and not tail.strip(b"\0") and gz.read(1) == b"", "extra decompressed content")
    require(count == len(rows), "missing archive member")
    inspect(archive["path"], archive, max_bytes=LIMIT["max_archive_bytes"])
    return count


def split_archive(archive):
    part_root = OUT / "git-parts"
    part_root.mkdir(mode=0o700)
    sync_dir(OUT)
    parts, combined = [], hashlib.sha256()
    with regular(archive["path"], LIMIT["max_archive_bytes"]) as (source, _):
        index = 0
        while True:
            clock()
            data = source.read(LIMIT["part_bytes"])
            if not data:
                break
            path = part_root / ("OWNER_COMPLETE_RAW_V1.tar.gz.part%04d" % index)
            with create_file(path, LIMIT["part_bytes"]) as target:
                target.write(data)
            row, copied = inspect(path, capture=True, capture_max=LIMIT["part_bytes"])
            require(copied == data, "part byte mismatch")
            combined.update(copied)
            parts.append({k: row[k] for k in ("path", "bytes", "sha256", "git_blob_oid")})
            index += 1
    require(sum(p["bytes"] for p in parts) == archive["bytes"] and combined.hexdigest() == archive["sha256"], "part reassembly")
    return parts


def failure_record(error):
    if OUT is None or not OUT.is_dir():
        return
    partial = []
    for path in sorted(OUT.rglob("*")):
        if len(partial) >= 512:
            break
        s = path.lstat()
        partial.append({"path": str(path), "bytes": s.st_size, "mode": s.st_mode})
    record = {"schema": "hepta.mem-credit.owner-pack-failure.v1",
              "error": type(error).__name__ + ": " + str(error),
              "traceback": traceback.format_exc()[-12000:], "partial_output": partial,
              "no_cleanup_or_retry": True, "candidate_imports": 0, "new_scientific_calls": 0}
    data = encoded(record)
    if len(data) > 131072:
        record["partial_output"] = partial[:64]
        record["partial_directory_listing_truncated"] = True
        data = encoded(record)
    require(len(data) <= 131072, "failure metadata cap")
    fd = os.open(OUT / "PACK_FAILURE_V1.json", os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    with os.fdopen(fd, "wb") as f:
        f.write(data)
        f.flush()
        os.fsync(f.fileno())
    sync_dir(OUT)


def main():
    global OUT, LIMIT, DEADLINE_NS
    parser = argparse.ArgumentParser()
    parser.add_argument("--inputs", required=True)
    parser.add_argument("--inputs-sha256", required=True)
    parser.add_argument("--self-sha256", required=True)
    args = parser.parse_args()
    require(__debug__ and sys.flags.isolated and sys.flags.ignore_environment and sys.flags.no_user_site and sys.flags.no_site and sys.dont_write_bytecode, "isolated interpreter required")
    require(sys.pycache_prefix == "/dev/null", "cache prefix")
    own, _ = inspect(Path(__file__))
    require(own["sha256"] == args.self_sha256, "self SHA")
    input_row, raw = inspect(args.inputs, capture=True)
    require(input_row["sha256"] == args.inputs_sha256, "input SHA")
    cfg = json.loads(raw)
    require(cfg["schema"] == "hepta.mem-credit.owner-complete-packer-inputs.v1", "input schema")
    LIMIT = cfg["limits"]
    require(LIMIT["wall_seconds"] == 540 and LIMIT["part_bytes"] == 480000, "fixed budget")
    DEADLINE_NS = START_NS + LIMIT["wall_seconds"] * 1_000_000_000
    require(Path(sys.executable) == Path(cfg["python"]["path"]), "Python path")
    inspect(cfg["python"]["path"], cfg["python"])
    destination = parents(cfg["output"])
    require(all(destination != Path(r["path"]) and destination not in Path(r["path"]).parents and Path(r["path"]) not in destination.parents for r in cfg["roots"]), "overlapping output")
    destination.mkdir(mode=0o700)
    OUT = destination
    sync_dir(OUT.parent)
    write_json("PACK_BEGIN_V1.json", {"schema": "hepta.mem-credit.owner-pack-begin.v1", "script": own, "inputs": input_row, "python": cfg["python"], "limits": LIMIT, "candidate_imports": 0, "new_scientific_calls": 0})
    gates, final_sources = original_gates(cfg)
    jobs = runtime_gates(cfg)
    require(len(jobs) == 13 and len({j["job_id"] for j in jobs}) == 13, "thirteen explicit jobs")
    before, directories = inventory(cfg)
    selected = {row["path"] for row in before}
    require(all(pin["path"] in selected for pin in cfg["gates"].values()), "gate original absent from inventory")
    require(all(row["original"]["path"] in selected for row in final_sources), "final source absent from inventory")
    manifest = write_jsonl("ORIGINALS_MANIFEST_V1.jsonl", before)
    write_json("DIRECTORIES_BEFORE_V1.json", directories)
    final_index = write_json("FINAL_SOURCE_INDEX_V1.json", {"qualification_parent": cfg["qualification_parent"], "qualification_tree": cfg["qualification_tree"], "publication_reported_by_root": cfg["publication_reported_by_root"], "files": final_sources, "not_recompiled_after_fix_or_fmt": True})
    summary = write_json("CHAIN_SUMMARY_V1.json", {"schema": "hepta.mem-credit.owner-chain-summary.v1", "attribution": cfg["attribution"], "runtime_attempts": jobs, "root_gates": cfg["gates"], "test_cost_as_original": gates["test_collection"]["cost"], "old_test_cost_as_original": gates["old_failure_collection"]["cost"], "final_source_index": final_index, "publication_reported_by_root": cfg["publication_reported_by_root"], "original_pinned_json_bytes_copied_without_reencoding": True})
    exclusions = write_json("EXCLUSIONS_V1.json", {"scope": cfg["exclusions"], "whole_parent_repository_bytes_included": False, "no_atomic_snapshot_claim": True})
    controls = [manifest, summary, exclusions, final_index]
    members = list(before)
    for row in controls:
        row = dict(row)
        row["member"] = "collection/" + Path(row["path"]).name
        members.append(row)
    require(len(members) <= LIMIT["max_files"] and len({r["member"] for r in members}) == len(members), "combined member cap")
    member_manifest = write_jsonl("ARCHIVE_MEMBERS_V1.jsonl", members)
    archive = archive_rows(members)
    count = verify_archive(archive, members)
    parts = split_archive(archive)
    after, after_directories = inventory(cfg)
    require(before == after and directories == after_directories, "original inventory changed")
    after_manifest = write_jsonl("ORIGINALS_AFTER_V1.jsonl", after)
    require(manifest["bytes"] == after_manifest["bytes"] and manifest["sha256"] == after_manifest["sha256"], "before/after rows differ")
    runtime_gates(cfg)
    inspect(cfg["python"]["path"], cfg["python"])
    transfer = write_json("GIT_PARTS_MANIFEST_V1.json", {"schema": "hepta.mem-credit.owner-archive-parts.v1", "archive": archive, "part_bytes": LIMIT["part_bytes"], "parts": parts, "joined_sha256_verified": archive["sha256"], "git_blobs_uploaded": False, "git_refs_modified": False})
    clock()
    result = {"schema": "hepta.mem-credit.owner-complete-pack.v1", "status": "PASS_READ_ONLY_COLLECTION", "archive": archive, "archive_members": count, "original_file_count": len(before), "original_bytes": sum(r["bytes"] for r in before), "originals_manifest": manifest, "originals_after": after_manifest, "archive_members_manifest": member_manifest, "transfer_manifest": transfer, "every_member_reopened_and_compared_to_original": True, "all_original_stat_sha_unchanged": True, "runtime_jobs": len(jobs), "final_sources": 37, "owner_overlay": 26, "inherited_a": 11, "new_scientific_calls": 0, "candidate_imports": 0, "no_post_format_tests": True, "publication_reported_by_root": cfg["publication_reported_by_root"], "metadata_wall_ns_before_final_receipt": time.monotonic_ns() - START_NS, "receipt_fsync_print_exit_tail_additional": True, "authoritative_h_terminal_still_required": True}
    write_json("PACK_RESULT_V1.json", result)
    print(json.dumps({"status": result["status"], "result": str(OUT / "PACK_RESULT_V1.json"), "archive_sha256": archive["sha256"], "members": count}, sort_keys=True), flush=True)


if __name__ == "__main__":
    try:
        main()
    except Exception as error:
        try:
            failure_record(error)
        except Exception as retention_error:
            print("failure retention error: " + repr(retention_error), file=sys.stderr, flush=True)
        traceback.print_exc()
        raise SystemExit(1)
