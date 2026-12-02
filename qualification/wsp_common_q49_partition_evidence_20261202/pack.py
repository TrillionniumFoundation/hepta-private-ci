"""Private addendum for three completed frozen studies; read/hash/archive only."""
import time
CPU0, WALL0 = time.process_time(), time.monotonic()
from pathlib import Path
import hashlib
import json
import os
import shutil
import stat
import sys
import zipfile

BASE = Path(sys.argv[1]).resolve()
OUT = BASE / "common_q49_partition_evidence_v1"
PACKAGE = OUT / "Hepta_Common_Q49_and_Representation_Partition_20261202.zip"
ENTRIES = {}


def digest(path):
    with Path(path).open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def add(name, path, expected=None):
    path = Path(path)
    info = path.lstat()
    assert stat.S_ISREG(info.st_mode), str(path)
    assert name not in ENTRIES and not name.startswith("/") and ".." not in Path(name).parts
    actual = digest(path)
    if expected is not None:
        assert actual == expected, (str(path), expected, actual)
    ENTRIES[name] = {"path": str(path), "bytes": info.st_size, "sha256": actual,
                     "mode": stat.S_IMODE(info.st_mode)}


def add_tree(prefix, source):
    for path in sorted(source.rglob("*")):
        rel = path.relative_to(source)
        if any(part in (".git", "__pycache__", "format_repo") for part in rel.parts):
            continue
        if path.is_file():
            add(prefix + "/" + str(rel), path)


def verify_manifest(root, name="MANIFEST.json"):
    manifest = json.loads((root / name).read_bytes())
    for rel, pin in manifest.items():
        path = root / rel
        assert stat.S_ISREG(path.lstat().st_mode)
        assert path.stat().st_size == pin["bytes"] and digest(path) == pin["sha256"], str(path)


assert not PACKAGE.exists()
assert shutil.disk_usage(OUT).free >= 2 * 1024**3
pins = {
    "common_q49_shift_v1/result/RESULT.json": "861af1113c8d037a979d9c63c756fac196188c1e1e3673640c94e2c55aaa1324",
    "common_q49_farkas_migration_v1/result/RESULT.json": "824799dd44f125adecb259ca05ca471635cdab5aed72695123e27d1668857508",
    "old_native_partition_v1/result/RESULT.json": "11694b56c1bb197d53ac901ea429217c89cf1815b95d91a10404144866e03a60",
    "q_stage_v1/result/FARKAS_CERTIFICATE.private.json": "e542aa9828848a18061592018db6bedabe49a06cae6cf9c5e9640dd2daa370d7",
    "q_stage_v1/result/CONSTRAINT_MATRIX.private.npz": "b175072ea32e116b17fc39f263006d848cc972c65eefcc902793936a15519893",
    "safe_union_diagnostic_v2/result/RESULT.json": "719f376a6800ac9547af027e07afce65c4008fa63213f539276b1013265dc322",
    "native_confidence_gauge_v1/execution_v1/RESULT.json": "471b2a45d91328af45422b6affbd69a4c4c5da7272258ebc37d0f1c3e5ab3be4",
    "native_confidence_gauge_v1/execution_v1/MANIFEST.json": "aef72822e677f76008642cf58413a014dbeb4103bee5ac4a739bac7ccb8b9e1a",
    "result/MANIFEST.json": "3f60d651b96ea6b828bea6c4e606ea789f037a42f4227749c3b5fcf7377dbb15",
}
for rel, expected in pins.items():
    assert digest(BASE / rel) == expected, rel
for study in ("common_q49_shift_v1", "common_q49_farkas_migration_v1", "old_native_partition_v1",
              "q_stage_v1", "safe_union_diagnostic_v2"):
    verify_manifest(BASE / study / "result")
    add_tree("studies/" + study, BASE / study)
verify_manifest(BASE / "result")
add_tree("reference/original_B49/result", BASE / "result")
for name in ("study.py", "PROTOCOL.json"):
    add("reference/original_B49/" + name, BASE / name)
native = BASE / "native_confidence_gauge_v1"
verify_manifest(native / "execution_v1")
add_tree("reference/native08/execution_v1", native / "execution_v1")
for name in ("preparation.py", "audit.py", "driver.py", "PROTOCOL.json", "SOURCE_SEAL.json"):
    add("reference/native08/" + name, native / name)
add_tree("reference/native08/runtime_review_v1", native / "runtime_review_v1")
add("reference/native08/BINARY_RUNTIME_RECEIPT.json", native / "bin/BINARY_RUNTIME_RECEIPT.json",
    "8e5d020da89309dddb7b544b93f1369fab63a7bc4559cb8a39e6d2b90f272e4e")
provenance_path = BASE / "INPUT_PROVENANCE.private.json"
add("reference/INPUT_PROVENANCE.private.json", provenance_path,
    "069aadf2305eb07af69c955e902977fcd7336446c0f44fa137dfef87f60c97fa")
provenance = json.loads(provenance_path.read_bytes())
add("reference/Hepta_Q147_Advantage_Repair_and_Robust_Replay_20261201.zip",
    provenance["archive_path"], "5466a067bad6f75bbbf8e877461b56632fbcaffe6fa2af9dd3248842428e2dca")
add("reference/Hepta_Confidence_Gauge_Four_Arm_Actual_Words_20261201.zip",
    BASE / "confidence_gauge_evidence_v1/bundle_v1/Hepta_Confidence_Gauge_Four_Arm_Actual_Words_20261201.zip",
    "bf1e8e1b99529860f13e828602b611c5e266c073de2c9abd443c0f8bb74316eb")
protocol = json.loads((BASE / "common_q49_shift_v1/PROTOCOL.json").read_bytes())
source_root = Path(provenance["source_root"])
for name, pin in protocol["input_source_pins"].items():
    add("reference/old_program/" + name, source_root / name, pin["sha256"])
kernel = protocol["normalized_kernel"]
add("reference/normalized_kernel/replay.py", kernel["replay_path"], kernel["replay_sha256"])
add("reference/normalized_kernel/normalized_delta", kernel["binary_path"], kernel["binary_sha256"])
for name in ("AGENTS.md", "justfile", "scripts/format.py", "scripts/just-shell.py"):
    add("formatter_support/" + name, BASE / "common_q49_shift_v1/format_repo" / name)
for name in ("REPORT.md", "PUBLIC_AGGREGATE.json", "DURABLE_PROCESS_RECEIPTS.private.json", "pack.py"):
    add(name, OUT / name)
total = sum(item["bytes"] for item in ENTRIES.values())
assert total < 512 * 1024**2 and len(ENTRIES) < 2048
record = {"schema": "hepta.common-q49-partition.complete-addendum.v1",
          "members": ENTRIES, "source_member_count": len(ENTRIES), "source_member_bytes": total,
          "no_truncated_states_constraints_or_witnesses": True,
          "fresh512_included": False, "final1024_included": False,
          "scientific_execution_calls_in_packaging": 0,
          "native_488MB_binary_and_linked_libraries_included": False,
          "primary_binary_packet": {
              "name": "Hepta_Native_Confidence_Gauge_and_Safe_Union_20261202.zip",
              "bytes": 270106226,
              "sha256": "4abf290a0d0854bfa9f4ea10e741fd03d641f82d9ae968d1a79857f7548f423c"},
          "python_environment_is_not_a_hermetic_environment_bundle": True,
          "not_self_listed": ["PACKAGE_MANIFEST.private.json", "external PACKAGING_RECEIPT.json"]}
manifest_bytes = (json.dumps(record, indent=2, sort_keys=True) + "\n").encode()
with (OUT / "PACKAGE_MANIFEST.private.json").open("xb") as stream:
    stream.write(manifest_bytes)
    stream.flush()
    os.fsync(stream.fileno())
with zipfile.ZipFile(PACKAGE, "x", allowZip64=True, compression=zipfile.ZIP_DEFLATED, compresslevel=6) as archive:
    for ordinal, (name, item) in enumerate(sorted(ENTRIES.items())):
        metadata = zipfile.ZipInfo(name, (2026, 12, 2, 0, 0, 0))
        metadata.external_attr = (stat.S_IFREG | item["mode"]) << 16
        metadata.compress_type = zipfile.ZIP_STORED if name.endswith((".zip", ".npz", ".gz")) else zipfile.ZIP_DEFLATED
        with Path(item["path"]).open("rb") as source, archive.open(metadata, "w", force_zip64=True) as dest:
            shutil.copyfileobj(source, dest, 1024 * 1024)
        if ordinal % 256 == 255:
            print(json.dumps({"phase": "archiving", "members": ordinal + 1}), flush=True)
    archive.writestr("PACKAGE_MANIFEST.private.json", manifest_bytes)
with PACKAGE.open("rb") as stream:
    package_sha = hashlib.file_digest(stream, "sha256").hexdigest()
with zipfile.ZipFile(PACKAGE) as archive:
    names = archive.namelist()
    assert len(names) == len(set(names)) == len(ENTRIES) + 1
    assert archive.read("PACKAGE_MANIFEST.private.json") == manifest_bytes
    for name, item in ENTRIES.items():
        with archive.open(name) as stream:
            assert hashlib.file_digest(stream, "sha256").hexdigest() == item["sha256"], name
receipt = {"status": "COMPLETE_ALL_MEMBERS_READBACK_VERIFIED", "package": str(PACKAGE),
           "bytes": PACKAGE.stat().st_size, "sha256": package_sha,
           "member_count": len(ENTRIES) + 1, "uncompressed_source_bytes": total,
           "manifest_sha256": hashlib.sha256(manifest_bytes).hexdigest(),
           "CPU_seconds": time.process_time() - CPU0, "wall_seconds": time.monotonic() - WALL0,
           "timing_scope": "Before stdlib imports except time; final external receipt serialization excluded.",
           "new_solver_calls": 0, "new_model_forward_calls": 0, "fresh512_accessed": False,
           "not_a_new_model_quality_result": True}
raw = (json.dumps(receipt, indent=2) + "\n").encode()
with (OUT / "PACKAGING_RECEIPT.json").open("xb") as stream:
    stream.write(raw)
    stream.flush()
    os.fsync(stream.fileno())
print(json.dumps(receipt), flush=True)
