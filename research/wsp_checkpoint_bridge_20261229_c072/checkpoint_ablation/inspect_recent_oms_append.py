"""Look only for appended configured OMS bytes after the prior fixed audit.

This does not certify broker state or alter the recovery ledger. Account and
order identities are never printed. A same-sized file is not claimed to have
the old full SHA unless rehashed; this probe deliberately avoids that rescan.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import time


def run(args):
    job_path = args.learning_root / "wsp-feature-capture-20261205-30796-v1/capture-v1/ORIGINAL_JOB.json"
    job = json.loads(job_path.read_text())
    path = Path(job["oms_path"])
    previous_bytes = 53092563
    report = {"schema": "hepta.configured-oms-append-readonly.v1", "at_unix_ms": int(time.time()*1000),
              "prior_audit_date": "2026-12-25T18:12:19.414-05:00", "prior_audit_bytes": previous_bytes,
              "prior_full_sha256": "1ca0aac88a70ba36cac799b2e6b91805f2a08ab2debc5cf0682a8048a04a2e80",
              "source_path_sha256": hashlib.sha256(str(path).encode()).hexdigest(),
              "source_selection": "Pinned original job oms_path", "full_prior_hash_reverified": False,
              "broker_requests": 0, "service_mutations": 0, "ledger_mutations": 0,
              "recovery_authority_granted": False}
    fd = os.open(path, os.O_RDONLY | os.O_CLOEXEC | os.O_NOFOLLOW)
    try:
        before = os.fstat(fd)
        report.update(current_bytes=before.st_size, mtime_unix_ns=before.st_mtime_ns,
                      bytes_beyond_prior_audited_extent=max(0, before.st_size-previous_bytes),
                      extent_shrank=before.st_size<previous_bytes)
        count = min(1048576, max(0, before.st_size-previous_bytes))
        raw = os.pread(fd, count, previous_bytes) if count else b""
        report["appended_bytes_read"] = len(raw)
        report["appended_read_complete"] = count == max(0,before.st_size-previous_bytes)
        rows = []
        parse_failures = 0
        for line in raw[:raw.rfind(b"\n")+1].splitlines():
            try:
                item = json.loads(line)
            except ValueError:
                parse_failures += 1
                continue
            rows.append({"record_sha256": hashlib.sha256(line).hexdigest(), "event": item.get("event"),
                         "ts_ms": item.get("ts_ms"), "candidate_only_not_authority": True})
        after = os.fstat(fd)
        report["metadata_stable_during_read"] = (before.st_ino,before.st_size,before.st_mtime_ns) == (after.st_ino,after.st_size,after.st_mtime_ns)
        report["appended_records"] = rows
        report["parse_failures"] = parse_failures
    finally:
        os.close(fd)
    with args.output.open("x") as handle:
        json.dump(report,handle,indent=2,sort_keys=True,allow_nan=False)
        handle.write("\n")
    print(json.dumps(report,sort_keys=True))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--learning-root", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    run(parser.parse_args())
