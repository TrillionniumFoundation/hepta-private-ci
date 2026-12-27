"""Bounded pure qualifier; this source is not an execution authorization."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import resource
import stat
import sys
import time
import traceback
import zipfile

SOURCE = Path(__file__).absolute().parent
ROOT = SOURCE.parent
PYTHON_SHA = "52e0a13e60a981d8c4b6478be2ba5176f69da07948a056bf49cf6f077e30cb41"
OUTPUT_CAP, ARCHIVE_CAP = 4 * 1024 * 1024, 8 * 1024 * 1024


def read_regular(path, cap, *, single_link=True):
    fd = os.open(str(path), os.O_RDONLY | os.O_NOFOLLOW)
    try:
        before = os.fstat(fd)
        if (not stat.S_ISREG(before.st_mode) or before.st_size > cap
                or (single_link and before.st_nlink != 1)):
            raise ValueError("bounded regular input required: " + str(path))
        data = bytearray()
        while len(data) < before.st_size:
            block = os.read(fd, min(65536, before.st_size - len(data)))
            if not block:
                raise OSError("short source/control read")
            data.extend(block)
        after = os.fstat(fd)
        fields = ("st_dev", "st_ino", "st_mode", "st_nlink", "st_size", "st_mtime_ns", "st_ctime_ns")
        if any(getattr(before, k) != getattr(after, k) for k in fields):
            raise ValueError("input changed during read")
        return bytes(data)
    finally:
        os.close(fd)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def control(path, value):
    data = (json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2,
                       allow_nan=False) + "\n").encode()
    if len(data) > 512 * 1024:
        raise ValueError("control byte cap")
    fd = os.open(str(path), os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    try:
        offset = 0
        while offset < len(data):
            n = os.write(fd, data[offset:])
            if n <= 0:
                raise OSError("nonpositive control write")
            offset += n
        os.fsync(fd)
    finally:
        os.close(fd)
    if read_regular(path, 512 * 1024) != data:
        raise OSError("control full readback differs")


def snapshot(expected_sha):
    raw = read_regular(SOURCE / "SOURCE_MANIFEST.json", 65536)
    if sha(raw) != expected_sha:
        raise ValueError("source manifest SHA")
    manifest = json.loads(raw)
    if manifest["schema"] != "ndu.quotient-fraction.source-manifest.v1":
        raise ValueError("source manifest schema")
    rows = manifest["files"]
    if type(rows) is not list or len(rows) != 7:
        raise ValueError("exact seven payloads")
    originals = {}
    for row in rows:
        name = row["path"]
        if type(name) is not str or "/" in name or name in originals:
            raise ValueError("unique flat source member")
        data = read_regular(SOURCE / name, 128 * 1024)
        if len(data) != row["bytes"] or sha(data) != row["sha256"]:
            raise ValueError("source member differs: " + name)
        originals[name] = data.decode()
    return manifest, originals


def main():
    started = time.monotonic_ns()
    p = argparse.ArgumentParser()
    p.add_argument("--commit", required=True)
    p.add_argument("--source-manifest-sha256", required=True)
    p.add_argument("--output", required=True)
    args = p.parse_args()
    if not re.fullmatch("[0-9a-f]{40}", args.commit):
        raise ValueError("actual publication commit required")
    if not re.fullmatch("[0-9a-f]{64}", args.source_manifest_sha256):
        raise ValueError("exact source manifest required")
    out = Path(args.output).absolute()
    if out.parent != ROOT or out.name != "first_qualification_q1":
        raise ValueError("fixed independent output")
    out.mkdir(mode=0o700, exist_ok=False)
    resource.setrlimit(resource.RLIMIT_CPU, (10, 12))
    resource.setrlimit(resource.RLIMIT_AS, (256 * 1024 * 1024,) * 2)
    resource.setrlimit(resource.RLIMIT_FSIZE, (ARCHIVE_CAP,) * 2)
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    control(out / "REQUEST.original.json", {
        "argv": sys.argv, "cwd": os.getcwd(), "commit": args.commit,
        "source_manifest_sha256": args.source_manifest_sha256,
        "wall_cooperative_seconds": 15, "cpu_soft_hard": [10, 12],
        "as_bytes": 268435456, "automatic_retry": False})
    status, failure, journal, meter, done = "FAILED", None, None, None, []
    before, verification, close_errors = None, None, []
    try:
        if sys.version_info[:2] != (3, 14) or sys.executable != "/usr/bin/python3.14":
            raise ValueError("frozen ROG Python profile")
        if not sys.flags.isolated or not sys.flags.no_site or not sys.dont_write_bytecode:
            raise ValueError("required -I -S -B flags")
        # Existing trusted interpreter is bound by full SHA, not source nlink.
        exe = read_regular(Path(sys.executable), 64 * 1024 * 1024, single_link=False)
        if sha(exe) != PYTHON_SHA:
            raise ValueError("interpreter SHA")
        pub_raw = read_regular(ROOT / "ROOT_ACTUAL_PUBLICATION.json", 16384)
        pub = json.loads(pub_raw)
        if (pub.get("schema") != "ndu.quotient-fraction.publication.v1"
                or pub.get("commit") != args.commit
                or pub.get("source_manifest_sha256") != args.source_manifest_sha256
                or pub.get("source_full_readback_passed") is not True
                or pub.get("authorize_once") != "quotient_fraction_qualification_q1"):
            raise ValueError("publication/one-run authorization")
        before, originals = snapshot(args.source_manifest_sha256)
        control(out / "SOURCE_ORIGINALS.json", {
            "manifest": before, "files": originals, "publication_original": pub_raw.decode(),
            "python_version": sys.version, "python_sha256": sha(exe)})
        sys.path.insert(0, str(SOURCE))
        import retention
        import qualification_cases as cases
        table = json.loads(originals["CASE_TABLE.json"])
        if tuple(row["id"] for row in table["cases"]) != cases.IDS or table["expected"] != cases.EXPECTED:
            raise ValueError("source case table and code matrix differ")
        journal = retention.Journal(out)
        meter = retention.Meter(journal, started)
        journal.save("RUN_START", {"cases": cases.IDS, "expected": cases.EXPECTED,
                                  "source_manifest_sha256": args.source_manifest_sha256})
        for name in cases.IDS:
            meter.check()
            meter.case = name
            journal.save("CASE_REQUEST", {"case": name})
            evidence = cases.run(name, meter)
            journal.save("CASE_EVIDENCE", {"case": name, "value": evidence})
            if not all(type(ok) is bool and ok for _, ok in evidence["checks"]):
                raise AssertionError("fixed case predicate: " + name)
            journal.save("CASE_RESULT", {"case": name, "passed": True})
            done.append(name)
        observed = dict(meter.counts, groups=len(done), reference_evidence=len(done),
                        records=journal.seq + 1)
        matches = observed == cases.EXPECTED
        journal.save("RUN_RESULT", {"observed": observed, "expected": cases.EXPECTED,
                                    "counts_match": matches, "cases": tuple(done)})
        if not matches:
            raise AssertionError("fixed call/return/refusal/record matrix")
        journal.close()
        verification = journal.verify_complete()
        if verification["events"] != {
            "RUN_START": 1, "CASE_REQUEST": 16, "REQUEST": 21, "RETURN": 16,
            "EXCEPTION": 5, "CASE_EVIDENCE": 16, "CASE_RESULT": 16, "RUN_RESULT": 1
        }:
            raise AssertionError("complete event matrix")
        after, _ = snapshot(args.source_manifest_sha256)
        if after != before:
            raise ValueError("source-after differs")
        control(out / "SOURCE_AFTER.json", after)
        meter.check()
        retention.write_new(out / "RESULT.json", {
            "schema": "ndu.quotient-fraction.result.v1", "status": "PASSED",
            "cases": tuple(done), "counts": observed, "journal": verification,
            "candidate_scope": "new pure Fraction contracts only",
            "old_qualification_runs": 0, "exp_log_calls": 0,
            "model_native_codec_targets_fd_vjp": 0}, 128 * 1024)
        status = "PASSED"
    except BaseException as error:
        failure = {
            "type": type(error).__name__, "args_repr": repr(error.args),
            "traceback": traceback.format_exc(), "completed_cases": done,
            "counts": meter.counts if meter else None,
            "pending_record": journal.pending if journal else None,
            "journal_written_bytes": journal.written if journal else 0,
            "journal_retained_records": journal.retained if journal else 0}
    finally:
        if journal:
            try:
                journal.close()
            except BaseException as error:
                close_errors.append({"type": type(error).__name__, "message": str(error)})
        if before is not None and not (out / "SOURCE_AFTER.json").exists():
            try:
                after, _ = snapshot(args.source_manifest_sha256)
                control(out / "SOURCE_AFTER.json", after)
                if after != before:
                    raise ValueError("failure-path source-after differs")
            except BaseException as error:
                close_errors.append({"phase": "failure_source_after",
                                     "type": type(error).__name__, "message": str(error)})
        if failure is not None:
            control(out / "FAILURE.json", failure)
        if close_errors:
            status = "FAILED"
        control(out / "PROCESS.json", {
            "qualification_phase_status": status,
            "intended_exit_code": 0 if status == "PASSED" else 1,
            "completed_cases": done, "close_errors": close_errors,
            "elapsed_ns": str(time.monotonic_ns() - started),
            "whole_return_readback": verification,
            "source_before_complete": before is not None,
            "normal_exit0_and_complete_archive_also_required": True})
    rows, total = [], 0
    for path in sorted(out.iterdir()):
        data = read_regular(path, OUTPUT_CAP)
        total += len(data)
        if total > OUTPUT_CAP:
            raise ValueError("raw output cap; existing prefix retained")
        rows.append({"path": path.name, "bytes": len(data), "sha256": sha(data)})
    control(out / "FILE_MANIFEST.json", {"files": rows})
    if sum(p.stat().st_size for p in out.iterdir()) > OUTPUT_CAP:
        raise ValueError("total output cap including manifest")
    archive = ROOT / "first_qualification_q1.original.zip"
    with zipfile.ZipFile(archive, "x", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as z:
        for path in sorted(out.iterdir()):
            z.write(path, arcname=path.name)
    if archive.stat().st_size > ARCHIVE_CAP:
        raise ValueError("archive cap; prefix retained")
    with zipfile.ZipFile(archive, "r") as z:
        if z.testzip() is not None:
            raise ValueError("archive CRC failure")
        expected_names = sorted([r["path"] for r in rows] + ["FILE_MANIFEST.json"])
        if sorted(z.namelist()) != expected_names:
            raise ValueError("archive complete member set")
        for row in rows:
            if sha(z.read(row["path"])) != row["sha256"]:
                raise ValueError("archive member SHA")
        if z.read("FILE_MANIFEST.json") != read_regular(out / "FILE_MANIFEST.json", 512 * 1024):
            raise ValueError("archive manifest readback")
    archive_sha = sha(read_regular(archive, ARCHIVE_CAP))
    control(ROOT / "FIRST_QUALIFICATION_HANDOFF.json", {
        "qualification_phase_status": status, "archive": str(archive),
        "bytes": archive.stat().st_size, "sha256": archive_sha, "output": str(out),
        "source_manifest_sha256": args.source_manifest_sha256,
        "normal_actual_exit0_required_for_pass": True})
    print(json.dumps({"status": status, "output": str(out), "archive_sha256": archive_sha}))
    return 0 if status == "PASSED" else 1


if __name__ == "__main__":
    raise SystemExit(main())
