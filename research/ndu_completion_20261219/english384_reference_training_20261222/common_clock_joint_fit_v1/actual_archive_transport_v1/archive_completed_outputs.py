"""Lossless archive of one completed 44-file common-clock run; no scientific replay."""
import gzip
import hashlib
import json
import os
from pathlib import Path
import stat
import sys
import time

START = time.monotonic()
SOURCE = Path("/dev/shm/ndu-english384-common-clock-joint-282018167c22-v1/run_v1")
DEST = Path("/home/qian-qi/.cache/ndu-common-clock-actual-282018167c22-v1.json.gz")
MAX_TOTAL, MAX_FILE, MAX_BUNDLE, MAX_GZIP = 32 << 20, 16 << 20, 64 << 20, 16 << 20
DEADLINE = START + 100
IO = dict(opens=0, closes=0, read_calls=0, read_bytes=0, write_calls=0, write_bytes=0, fsyncs=0)
CLEANUP = []
REPORT = dict(schema="hepta.common-clock-lossless-archive-summary.v1",
              passed=False, first_error=None, late_error=None, source=str(SOURCE),
              destination=str(DEST), science_replayed=False, files=0,
              source_bytes=0, bundle_pin=None, gzip_pin=None, source_before={},
              source_after={}, io=IO, cleanup=CLEANUP)

def need(ok, why):
    if not ok:
        raise ValueError(why)

def clock():
    need(time.monotonic() < DEADLINE, "archive_deadline")

def pin(raw):
    return dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())

def stamp(st):
    return [st.st_dev, st.st_ino, st.st_mode, st.st_uid, st.st_gid,
            st.st_nlink, st.st_size, st.st_mtime_ns, st.st_ctime_ns]

def unique(pairs):
    out = {}
    for key, value in pairs:
        need(key not in out, "duplicate_JSON_key")
        out[key] = value
    return out

def decode(raw):
    return json.loads(raw, object_pairs_hook=unique,
        parse_constant=lambda _: (_ for _ in ()).throw(ValueError("nonfinite_JSON")))

def close(fd):
    try:
        os.close(fd)
        IO["closes"] += 1
    except BaseException as exc:
        CLEANUP.append(dict(type=type(exc).__name__, message=str(exc)[:1000]))
        raise

def canonical_path(path):
    need(path.is_absolute() and path.resolve(strict=True) == path
         and not any(p.is_symlink() for p in (path, *path.parents)), "canonical_no_symlink")

def read_file(path, expected, cap):
    clock()
    canonical_path(path)
    before = path.lstat()
    need(stat.S_ISREG(before.st_mode) and before.st_nlink == 1
         and before.st_uid == os.getuid() and stat.S_IMODE(before.st_mode) == 0o600
         and 0 < before.st_size <= cap and before.st_size == expected["bytes"],
         "owned_private_bounded_regular")
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC)
    IO["opens"] += 1
    chunks, count, primary = [], 0, None
    try:
        need(stamp(os.fstat(fd)) == stamp(before), "opened_identity")
        while True:
            clock()
            ask = min(65536, before.st_size - count + 1)
            need(ask > 0 and IO["read_calls"] < 4096
                 and IO["read_bytes"] + ask <= 96 << 20, "read_cap")
            raw = os.read(fd, ask)
            IO["read_calls"] += 1
            IO["read_bytes"] += len(raw)
            count += len(raw)
            need(count <= before.st_size, "no_read_growth")
            if not raw:
                break
            chunks.append(raw)
        raw = b"".join(chunks)
        need(pin(raw) == expected and stamp(os.fstat(fd)) == stamp(before)
             and stamp(path.lstat()) == stamp(before), "whole_pin_and_metadata")
    except BaseException as exc:
        primary = exc
    try:
        close(fd)
    except BaseException as exc:
        if primary is None:
            primary = exc
    if primary is not None:
        raise primary
    return raw, dict(pin=pin(raw), metadata=stamp(before))

def write_new(raw):
    clock()
    canonical_path(DEST.parent)
    need(not os.path.lexists(DEST) and len(raw) <= MAX_GZIP, "create_only_archive")
    os.umask(0o077)
    fd = os.open(DEST, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW | os.O_CLOEXEC, 0o600)
    IO["opens"] += 1
    primary = None
    try:
        pos = 0
        while pos < len(raw):
            clock()
            need(IO["write_calls"] < 512, "write_call_cap")
            size = os.write(fd, raw[pos:pos+65536])
            need(0 < size <= min(65536, len(raw)-pos), "write_progress")
            pos += size
            IO["write_calls"] += 1
            IO["write_bytes"] += size
        os.fsync(fd)
        IO["fsyncs"] += 1
        need(os.fstat(fd).st_size == len(raw), "full_archive_written")
    except BaseException as exc:
        primary = exc
    try:
        close(fd)
    except BaseException as exc:
        if primary is None:
            primary = exc
    if primary is not None:
        raise primary
    fd = os.open(DEST.parent, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW | os.O_CLOEXEC)
    IO["opens"] += 1
    try:
        os.fsync(fd)
        IO["fsyncs"] += 1
    finally:
        close(fd)

def main():
    try:
        need(len(sys.argv) == 3 and sys.argv[1] == "--config-sha", "whole_stdin_pin")
        raw_config = sys.stdin.buffer.read(32769)
        need(len(raw_config) <= 32768 and hashlib.sha256(raw_config).hexdigest() == sys.argv[2],
             "bounded_full_config")
        config = decode(raw_config)
        need(set(config) == {"schema", "source", "destination", "manifest", "original_H"}
             and config["schema"] == "hepta.common-clock-lossless-archive-request.v1"
             and config["source"] == str(SOURCE) and config["destination"] == str(DEST),
             "one_fixed_source_destination")
        h = config["original_H"]
        need(h["host"] == "rog" and h["job_id"] == "1a2b57e4710-d253-38dc5"
             and h["request_digest"] == "66fb0344a73a153bfaa158b13921c594e1efafea79f36ca1783a8250debb9ef2"
             and h["exit_code"] == 0 and all(h[k] is True for k in
                 ("complete", "durable", "terminal_confirmed", "stdout_eof", "stderr_eof")),
             "Root_observed_original_complete_H0")
        manifest_raw, manifest_before = read_file(SOURCE/"OUTPUT_MANIFEST.json", config["manifest"], 65536)
        manifest = decode(manifest_raw)
        need(manifest["schema"] == "hepta.english384.common-clock-outputs.v1"
             and not manifest["incomplete_names"] and not manifest["unobserved_names"]
             and len(manifest["members"]) == 43, "complete_original_manifest")
        wanted = dict(manifest["members"])
        wanted["OUTPUT_MANIFEST.json"] = config["manifest"]
        need(len(wanted) == 44 and sum(p["bytes"] for p in wanted.values()) <= MAX_TOTAL,
             "44_member_total_bound")
        need(set(os.listdir(SOURCE)) == set(wanted), "exact_original_directory_set")
        files = []
        for name in sorted(wanted):
            need(type(name) is str and name.endswith(".json") and "/" not in name
                 and "\\" not in name and ".." not in name, "flat_JSON_member")
            data, observation = read_file(SOURCE/name, wanted[name], MAX_FILE)
            REPORT["source_before"][name] = observation
            files.append(dict(name=name, bytes=len(data), sha256=wanted[name]["sha256"],
                              content=data.decode("utf-8")))
        need(REPORT["source_before"]["OUTPUT_MANIFEST.json"] == manifest_before, "same_manifest")
        REPORT["files"] = len(files)
        REPORT["source_bytes"] = sum(x["bytes"] for x in files)
        bundle = dict(schema="hepta.common-clock-lossless-output-bundle.v1",
                      original_H=h, source=str(SOURCE), files=files)
        bundle_raw = (json.dumps(bundle, ensure_ascii=False, separators=(",", ":"),
                                 allow_nan=False)+"\n").encode("utf-8")
        need(len(bundle_raw) <= MAX_BUNDLE, "bounded_lossless_bundle")
        compressed = gzip.compress(bundle_raw, compresslevel=1, mtime=0)
        need(len(compressed) <= MAX_GZIP, "bounded_gzip")
        REPORT["bundle_pin"], REPORT["gzip_pin"] = pin(bundle_raw), pin(compressed)
        write_new(compressed)
        first_raw, first_archive = read_file(DEST, pin(compressed), MAX_GZIP)
        need(first_raw == compressed, "exact_archive_readback")
        for name in sorted(wanted):
            _, after = read_file(SOURCE/name, wanted[name], MAX_FILE)
            REPORT["source_after"][name] = after
            need(after == REPORT["source_before"][name], "unchanged_original:"+name)
        need(set(os.listdir(SOURCE)) == set(wanted), "unchanged_exact_directory")
        final_raw, final_archive = read_file(DEST, pin(compressed), MAX_GZIP)
        need(first_archive == final_archive and final_raw == compressed, "stable_archive")
        clock()
        need(IO["opens"] == IO["closes"] and not CLEANUP, "all_descriptors_closed")
        REPORT["passed"] = True
    except BaseException as exc:
        REPORT["first_error"] = dict(type=type(exc).__name__, message=str(exc)[:2000])
    REPORT["elapsed_seconds"] = time.monotonic() - START
    print(json.dumps(REPORT, sort_keys=True, separators=(",", ":"), allow_nan=False), flush=True)
    return 0 if REPORT["passed"] else 1

if __name__ == "__main__":
    raise SystemExit(main())
