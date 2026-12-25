"""Read-only filesystem metadata observation after a terminated backbone job."""
import base64
import csv
import hashlib
import io
import json
import os
import stat
import sys
import time
from email.parser import Parser
from pathlib import Path

START = time.monotonic()
BASE = Path("/usr/local/lib/python3.13/dist-packages")
TARGET = BASE / "google/__init__.py"
READS = {}
TOTAL = 0


def read(path, maximum):
    global TOTAL
    if time.monotonic() - START >= 45:
        raise TimeoutError("metadata_observation_deadline")
    s = path.lstat()
    if not stat.S_ISREG(s.st_mode) or s.st_nlink != 1 or s.st_size > maximum:
        raise ValueError("bounded_regular_metadata_file:" + str(path))
    raw = path.read_bytes()
    after = path.lstat()
    if (s.st_dev, s.st_ino, s.st_size, s.st_mtime_ns, s.st_ctime_ns) != (after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns, after.st_ctime_ns) or len(raw) != s.st_size:
        raise ValueError("metadata_changed_during_read")
    TOTAL += len(raw)
    if TOTAL > 128 * 1024 * 1024:
        raise ValueError("metadata_total_read_cap")
    READS[str(path)] = {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}
    return raw


def main():
    source = read(Path(__file__).resolve(), 65536)
    target = read(TARGET, 65536)
    names = tuple(sorted(p.name for p in BASE.glob("*.dist-info")))
    if len(names) > 4096:
        raise ValueError("distribution_count_cap")
    owners, missing = [], []
    for name in names:
        directory = BASE / name
        if directory.is_symlink() or not directory.is_dir():
            raise ValueError("distribution_directory_not_ordinary")
        record = directory / "RECORD"
        if not record.exists():
            missing.append(name)
            continue
        rows = csv.reader(io.StringIO(read(record, 8 * 1024 * 1024).decode("utf-8")))
        matches = []
        for row in rows:
            if len(row) != 3:
                raise ValueError("record_row_shape")
            if os.path.normpath(str(BASE / row[0])) == str(TARGET):
                matches.append(row)
        if matches:
            metadata_raw = read(directory / "METADATA", 4 * 1024 * 1024)
            wheel_raw = read(directory / "WHEEL", 65536)
            metadata = Parser().parsestr(metadata_raw.decode("utf-8"))
            wheel = Parser().parsestr(wheel_raw.decode("utf-8"))
            encoded = "sha256=" + base64.urlsafe_b64encode(hashlib.sha256(target).digest()).decode().rstrip("=")
            owners.append({"dist_info": name, "name": metadata["Name"], "version": metadata["Version"], "wheel_tags": wheel.get_all("Tag", []), "record_rows": matches,
                           "record_rows_match_current_bytes": all(row[1] == encoded and row[2] == str(len(target)) for row in matches),
                           "metadata": metadata_raw.decode("utf-8"), "wheel": wheel_raw.decode("utf-8")})
    if names != tuple(sorted(p.name for p in BASE.glob("*.dist-info"))):
        raise ValueError("distribution_inventory_changed")
    for path, identity in tuple(READS.items()):
        if time.monotonic() - START >= 45:
            raise TimeoutError("metadata_final_deadline")
        p = Path(path)
        s = p.lstat()
        if not stat.S_ISREG(s.st_mode) or s.st_nlink != 1:
            raise ValueError("metadata_final_file_type")
        raw = p.read_bytes()
        if len(raw) != identity["bytes"] or hashlib.sha256(raw).hexdigest() != identity["sha256"]:
            raise ValueError("metadata_final_identity")
    result = {"schema": "hepta.omni.google-owner.post-failure-metadata.v1", "passed": True,
              "scope": "Current installed metadata claims after failure; not upstream authentication or historical byte proof.",
              "startup_boundary": "Provider startup is outside this script; only standard-library modules are imported by this script.",
              "parent_science_job": "915840fb-9b7a-4cc9-a2a6-b11800dabeb7", "python": sys.version,
              "source_sha256": hashlib.sha256(source).hexdigest(), "target": str(TARGET),
              "target_bytes_base64": base64.b64encode(target).decode(), "target_identity": READS[str(TARGET)],
              "owners": owners, "distribution_count": len(names), "distributions_without_record": missing,
              "first_pass_read_bytes": TOTAL, "file_identities": READS, "all_observed_bytes_unchanged": True,
              "model_calls": 0, "candidate_imports": 0, "network_calls": 0, "wall_seconds_before_write": time.monotonic() - START}
    raw = (json.dumps(result, sort_keys=True, separators=(",", ":")) + "\n").encode()
    if len(raw) > 2 * 1024 * 1024:
        raise ValueError("metadata_output_cap")
    with Path("google_owner_metadata.json").open("xb") as handle:
        handle.write(raw)
        handle.flush()
        os.fsync(handle.fileno())
    print(json.dumps({"passed": True, "owners": [{"name": r["name"], "version": r["version"], "record_rows_match_current_bytes": r["record_rows_match_current_bytes"]} for r in owners], "result_bytes": len(raw), "result_sha256": hashlib.sha256(raw).hexdigest(), "model_calls": 0}, sort_keys=True))


if __name__ == "__main__":
    main()
