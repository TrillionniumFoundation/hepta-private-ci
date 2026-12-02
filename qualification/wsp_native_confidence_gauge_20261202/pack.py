"""Complete private evidence packet; read/hash/archive only, no scientific execution."""
from pathlib import Path
import hashlib
import json
import os
import shutil
import stat
import sys
import time
import zipfile

CPU0, WALL0 = time.process_time(), time.monotonic()
BASE = Path(sys.argv[1]).resolve()
OUT = BASE / "native_safe_union_evidence_v1"
PACKAGE = OUT / "Hepta_Native_Confidence_Gauge_and_Safe_Union_20261202.zip"
ENTRIES = {}


def digest(path):
    with Path(path).open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def add(name, path, expected=None):
    path = Path(path)
    info = path.lstat()
    assert stat.S_ISREG(info.st_mode), str(path)
    assert name not in ENTRIES and not name.startswith("/") and ".." not in Path(name).parts
    h = digest(path)
    if expected is not None:
        assert h == expected, (str(path), expected, h)
    ENTRIES[name] = {"path": str(path), "bytes": info.st_size, "sha256": h, "mode": stat.S_IMODE(info.st_mode)}


assert not PACKAGE.exists()
assert shutil.disk_usage(OUT).free >= 4 * 1024**3
pins = {
    "native_confidence_gauge_v1/execution_v1/RESULT.json": "471b2a45d91328af45422b6affbd69a4c4c5da7272258ebc37d0f1c3e5ab3be4",
    "native_confidence_gauge_v1/runtime_review_v1/REVIEW.json": "c53608ae94dcde4b8c61491b5efbe062be92aceb7d047f432ad5be0aca0b396e",
    "safe_union_diagnostic_v2/result/RESULT.json": "719f376a6800ac9547af027e07afce65c4008fa63213f539276b1013265dc322",
    "safe_union_milp_v1/result/RESULT.json": "1316ed9205758f4beeeb305159bd9fa0bf0ace488d490542b4de19e73912bc2c",
    "safe_union_milp_v2/result/RESULT.json": "d8e102f73e4849f6df6521d91fe9e3a7d9c38ccc454a5b9b9f4dde10caa18483",
}
for name, h in pins.items():
    assert digest(BASE / name) == h
native = BASE / "native_confidence_gauge_v1"
manifest = json.loads((native / "execution_v1/MANIFEST.json").read_bytes())
for name, item in manifest.items():
    path = native / "execution_v1" / name
    assert path.stat().st_size == item["bytes"] and digest(path) == item["sha256"], name
input_manifest = json.loads((native / "execution_v1/INPUT_MANIFEST.private.json").read_bytes())
for name, item in input_manifest.items():
    path = native / "inputs" / name
    assert path.stat().st_size == item["bytes"] and digest(path) == item["sha256"], name
for study in ("native_confidence_gauge_v1", "safe_union_diagnostic_v2", "safe_union_milp_v1", "safe_union_milp_v2"):
    for path in sorted((BASE / study).rglob("*")):
        relative = path.relative_to(BASE / study)
        if any(part in (".git", "__pycache__", "format_repo") for part in relative.parts):
            continue
        if path.is_file():
            add("studies/" + study + "/" + str(relative), path)
for name in ("REPORT.md", "PUBLIC_AGGREGATE.json", "DURABLE_PROCESS_RECEIPTS.private.json", "pack.py"):
    add(name, OUT / name)
for name in ("DESIGN.md", "PROTOCOL.design.json"):
    add("future_design_only/common_q49_shift/" + name, BASE / "common_q49_shift_design_v1" / name)
provenance_path = BASE / "INPUT_PROVENANCE.private.json"
add("reference/INPUT_PROVENANCE.private.json", provenance_path, "069aadf2305eb07af69c955e902977fcd7336446c0f44fa137dfef87f60c97fa")
provenance = json.loads(provenance_path.read_bytes())
add("reference/Hepta_Q147_Advantage_Repair_and_Robust_Replay_20261201.zip", provenance["archive_path"],
    "5466a067bad6f75bbbf8e877461b56632fbcaffe6fa2af9dd3248842428e2dca")
add("reference/Hepta_Confidence_Gauge_Four_Arm_Actual_Words_20261201.zip",
    BASE / "confidence_gauge_evidence_v1/bundle_v1/Hepta_Confidence_Gauge_Four_Arm_Actual_Words_20261201.zip",
    "bf1e8e1b99529860f13e828602b611c5e266c073de2c9abd443c0f8bb74316eb")
bmanifest_path = BASE / "result/MANIFEST.json"
add("reference/B49/MANIFEST.json", bmanifest_path, "3f60d651b96ea6b828bea6c4e606ea789f037a42f4227749c3b5fcf7377dbb15")
bmanifest = json.loads(bmanifest_path.read_bytes())
b_names = ["ALL_CORRECT_TERMINAL/PROPOSED_B49.MODEL.json.gz"] + [f"ALL_CORRECT_TERMINAL/world_{i:03}.B_only.private.npz" for i in range(128)]
for name in b_names:
    add("reference/B49/" + name, BASE / "result" / name, bmanifest[name]["sha256"])
protocol = json.loads((BASE / "safe_union_milp_v2/PROTOCOL.json").read_bytes())
source_root = Path(provenance["source_root"])
for name, item in protocol["input_source_pins"].items():
    add("reference/old_program/" + name, source_root / name, item["sha256"])
kernel = protocol["normalized_kernel"]
add("reference/normalized_kernel/replay.py", kernel["replay_path"], kernel["replay_sha256"])
add("reference/normalized_kernel/normalized_delta", kernel["binary_path"], kernel["binary_sha256"])
runtime = json.loads((native / "bin/BINARY_RUNTIME_RECEIPT.json").read_bytes())
for item in runtime["libraries"]:
    add("runtime_libraries/" + Path(item["path"]).name, item["path"], item["sha256"])
assert digest(runtime["binary"]) == runtime["binary_sha256"] == "081a696d4ac1de0ffbe8e44103385c08a5bce1b780824b64d11ab5803f38f867"
for name in ("AGENTS.md", "justfile", "scripts/format.py", "scripts/just-shell.py"):
    add("formatter_support/" + name, native / "format_repo" / name)
total = sum(item["bytes"] for item in ENTRIES.values())
assert total < 2 * 1024**3 and len(ENTRIES) < 4096
record = {"schema": "hepta.native-gauge-safe-union.complete-packet.v1",
          "members": ENTRIES, "source_member_count": len(ENTRIES), "source_member_bytes": total,
          "no_truncated_state_or_request_prefixes": True, "fresh512_included": False,
          "native_binary_included": True, "linked_libraries_included": True,
          "scientific_execution_calls_in_packaging": 0,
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
    assert len(archive.namelist()) == len(ENTRIES) + 1 and len(set(archive.namelist())) == len(archive.namelist())
    assert archive.read("PACKAGE_MANIFEST.private.json") == manifest_bytes
    for name, item in ENTRIES.items():
        with archive.open(name) as stream:
            assert hashlib.file_digest(stream, "sha256").hexdigest() == item["sha256"], name
receipt = {"status": "COMPLETE_ALL_MEMBERS_READBACK_VERIFIED", "package": str(PACKAGE),
           "bytes": PACKAGE.stat().st_size, "sha256": package_sha,
           "member_count": len(ENTRIES) + 1, "uncompressed_source_bytes": total,
           "manifest_sha256": hashlib.sha256(manifest_bytes).hexdigest(),
           "CPU_seconds": time.process_time() - CPU0, "wall_seconds": time.monotonic() - WALL0,
           "new_solver_calls": 0, "new_model_forward_calls": 0, "fresh512_accessed": False}
raw = (json.dumps(receipt, indent=2) + "\n").encode()
with (OUT / "PACKAGING_RECEIPT.json").open("xb") as stream:
    stream.write(raw)
    stream.flush()
    os.fsync(stream.fileno())
print(json.dumps(receipt), flush=True)
