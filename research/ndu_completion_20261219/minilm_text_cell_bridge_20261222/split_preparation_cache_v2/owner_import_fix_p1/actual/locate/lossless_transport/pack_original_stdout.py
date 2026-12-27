"""Lossless transport of one completed job stdout; no scientific execution."""
import gzip
import hashlib
import json
import os
import resource
import signal
import stat
import sys

resource.setrlimit(resource.RLIMIT_AS, (256 << 20, 256 << 20))
resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
signal.alarm(45)

def need(ok, label):
    if not ok:
        raise RuntimeError(label)

def stamp(s):
    return [s.st_dev, s.st_ino, s.st_mode, s.st_uid, s.st_gid, s.st_nlink,
            s.st_size, s.st_mtime_ns, s.st_ctime_ns]

def read_exact(path, maximum):
    before = os.stat(path, follow_symlinks=False)
    need(stat.S_ISREG(before.st_mode) and before.st_nlink == 1
         and 0 <= before.st_size <= maximum, "bounded_single_regular_file")
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    try:
        need(stamp(os.fstat(fd)) == stamp(before), "opened_identity")
        chunks, size = [], 0
        while size < before.st_size:
            part = os.read(fd, min(1 << 20, before.st_size - size))
            need(bool(part), "premature_EOF")
            size += len(part)
            chunks.append(part)
        need(os.read(fd, 1) == b"", "whole_EOF")
        need(stamp(os.fstat(fd)) == stamp(before), "unchanged_open_file")
    finally:
        os.close(fd)
    need(stamp(os.stat(path, follow_symlinks=False)) == stamp(before), "unchanged_named_file")
    return b"".join(chunks), stamp(before)

def main():
    need(sys.flags.isolated and sys.flags.no_site and sys.flags.dont_write_bytecode,
         "isolated_no_site_no_bytecode")
    raw_cfg = sys.stdin.buffer.read(4097)
    need(len(raw_cfg) <= 4096, "bounded_config")
    cfg = json.loads(raw_cfg)
    need(set(cfg) == {"host", "hostname", "job_id", "source", "source_pin", "destination"},
         "exact_config_fields")
    need(cfg["host"] in ("desktop", "rog") and cfg["hostname"] == os.uname().nodename,
         "selected_host")
    need(cfg["source"] == "/home/qian-qi/.local/state/hepta-runtime-mac-worker/jobs/"
         + cfg["job_id"] + "/stdout.log" and "/" not in cfg["job_id"]
         and ".." not in cfg["job_id"], "exact_completed_job_log")
    expected_out = "/home/qian-qi/.cache/ndu-locate-stdout-" + cfg["host"] + "-282018-v1.json.gz"
    need(cfg["destination"] == expected_out, "fixed_create_only_destination")
    raw, meta = read_exact(cfg["source"], 8 << 20)
    actual = {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}
    need(actual == cfg["source_pin"], "exact_original_stdout_pin")
    packed = gzip.compress(raw, compresslevel=1, mtime=0)
    need(len(packed) <= 8 << 20 and gzip.decompress(packed) == raw, "lossless_bounded_gzip")
    fd = os.open(expected_out, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    try:
        view = memoryview(packed)
        while view:
            n = os.write(fd, view)
            need(0 < n <= len(view), "write_progress")
            view = view[n:]
        os.fchmod(fd, 0o600)
        os.fsync(fd)
    finally:
        os.close(fd)
    restored, outmeta = read_exact(expected_out, 8 << 20)
    need(restored == packed, "full_destination_readback")
    again, after = read_exact(cfg["source"], 8 << 20)
    need(again == raw and meta == after, "original_stdout_unchanged")
    result = {"schema": "hepta.lossless-original-job-log-transport.v1", "complete": True,
              "host": cfg["host"], "job_id": cfg["job_id"], "source": cfg["source"],
              "source_pin": actual, "source_metadata": meta, "destination": expected_out,
              "packed_pin": {"bytes": len(packed), "sha256": hashlib.sha256(packed).hexdigest()},
              "destination_metadata": outmeta, "scientific_calls": 0, "fit_calls": 0,
              "model_calls": 0, "original_job_replayed": False}
    encoded = (json.dumps(result, sort_keys=True, separators=(",", ":")) + "\n").encode()
    need(sys.stdout.buffer.write(encoded) == len(encoded), "complete_receipt")
    sys.stdout.buffer.flush()

try:
    main()
except BaseException as exc:
    sys.stderr.write(type(exc).__name__ + ": " + str(exc)[:1200] + "\n")
    raise SystemExit(1)
