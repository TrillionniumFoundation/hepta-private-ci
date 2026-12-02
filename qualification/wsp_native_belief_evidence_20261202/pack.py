"""Private complete native Belief evidence packet; hash/copy only, no science."""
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
OUT = BASE / "native_belief_evidence_v1"
PACKAGE = OUT / "Hepta_Native_Belief_Certificate_Risk_and_Terminal_Transfer_20261202.zip"
RECOVERY = Path("/home/qian-qi/.local/share/hepta-kaggle/workloads/wsp3fa-belief-native-support-v1")
ROOT_SOURCE = Path("/home/qian-qi/.local/share/hepta-kaggle/workloads/wsp3fa-hcsn-phase-repair-v1/format_repo/qualification/wsp_belief_native_support_20261202")
ENTRIES, PATH_NAMES, ALIASES = {}, {}, {}


def digest(path):
    with Path(path).open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def add(name, path, expected=None, expected_bytes=None):
    path = Path(path)
    info = path.lstat()
    assert stat.S_ISREG(info.st_mode), str(path)
    assert name not in ENTRIES and name not in ALIASES
    assert not name.startswith("/") and ".." not in Path(name).parts
    actual = digest(path)
    if expected is not None:
        assert actual == expected, (str(path), expected, actual)
    if expected_bytes is not None:
        assert info.st_size == expected_bytes, str(path)
    original = str(path)
    if original in PATH_NAMES:
        ALIASES[name] = PATH_NAMES[original]
        assert ENTRIES[ALIASES[name]]["sha256"] == actual
        return
    ENTRIES[name] = {"path": original, "bytes": info.st_size, "sha256": actual,
                     "mode": stat.S_IMODE(info.st_mode)}
    PATH_NAMES[original] = name


def add_tree(prefix, source):
    source = Path(source)
    assert source.is_dir()
    for path in sorted(source.rglob("*")):
        rel = path.relative_to(source)
        if any(part in (".git", "__pycache__", "format_repo") for part in rel.parts):
            continue
        if path.is_file():
            add(prefix + "/" + str(rel), path)


def verify_manifest(root):
    manifest = json.loads((root / "MANIFEST.json").read_bytes())
    for rel, pin in manifest.items():
        path = root / rel
        assert stat.S_ISREG(path.lstat().st_mode)
        assert path.stat().st_size == pin["bytes"] and digest(path) == pin["sha256"], str(path)


def protocol_inputs(label, protocol):
    for name, pin in protocol["inputs"].items():
        add("input_aliases/" + label + "/" + name + "/" + Path(pin["path"]).name,
            pin["path"], pin["sha256"], pin["bytes"])
    if "capsule" in protocol:
        pin = protocol["capsule"]
        add("input_aliases/" + label + "/capsule/" + Path(pin["path"]).name,
            pin["path"], pin["sha256"], pin["bytes"])


assert not PACKAGE.exists()
assert shutil.disk_usage(OUT).free >= 2 * 1024**3
assert digest(RECOVERY / "SOURCE_FREEZE.json") == "f73150c526509cfc274174938fe24f09b8adb1737b4985fbf115119a057eee7e"
assert digest(RECOVERY / "execution_v1/RESULT.json") == "b7da9b2f29d57ed5011c991e62cdda5953bbde2c8a528e7352d609510bcbc7ef"
verify_manifest(RECOVERY / "execution_v1")
add_tree("studies/native_fixed50_recovery", RECOVERY)
root_pins = {
    "study.py": "4000172c5148f03aeaeb28df30a7063caabb633352af06f72c48ade65b5407d6",
    "PROTOCOL.json": "09df030d091d03aa6b2b0fac7d5d59a14edcb70110d4da6c31fd08a9c027cf12",
    "PROOF.md": "03383b068a6f3f6e0e08063eaa2c28f64034cff398c6580732da8567fa206369",
}
for name, expected in root_pins.items():
    add("studies/native_fixed50_recovery/source/" + name, ROOT_SOURCE / name, expected)
for study, result_sha in (
    ("native_belief_fixed50_independent_v1", "752eace3e442c8e3f6ef9c93ceadb6fcde952c420e6a61e7170ad642342b0e1d"),
    ("native_belief_risk_relocation_v1", "ac1a503bae22e6e4f8403ad6a2f5b6764c6a0d23d0d70d40a123800ac2266f8e"),
):
    root = BASE / study
    assert digest(root / "result/RESULT.json") == result_sha
    verify_manifest(root / "result")
    add_tree("studies/" + study, root)
partition = BASE / "old_native_partition_v1"
assert digest(partition / "result/MANIFEST.json") == "a284eee68a4681093d6e3eaecbf229b30037dfd34e5a308e01aab96ce5dfd46b"
verify_manifest(partition / "result")
add_tree("reference/old_native_partition", partition)
native = BASE / "native_confidence_gauge_v1"
assert digest(native / "execution_v1/MANIFEST.json") == "aef72822e677f76008642cf58413a014dbeb4103bee5ac4a739bac7ccb8b9e1a"
verify_manifest(native / "execution_v1")
add_tree("reference/native08/execution_v1", native / "execution_v1")
for name in ("preparation.py", "audit.py", "driver.py", "PROTOCOL.json", "SOURCE_SEAL.json"):
    add("reference/native08/" + name, native / name)
add_tree("reference/native08/runtime_review_v1", native / "runtime_review_v1")
add("reference/native08/BINARY_RUNTIME_RECEIPT.json", native / "bin/BINARY_RUNTIME_RECEIPT.json",
    "8e5d020da89309dddb7b544b93f1369fab63a7bc4559cb8a39e6d2b90f272e4e")
native_inputs = json.loads((native / "execution_v1/INPUT_MANIFEST.private.json").read_bytes())
for name, pin in native_inputs.items():
    add("reference/native08/inputs/" + name, native / "inputs" / name, pin["sha256"], pin["bytes"])
protocol_inputs("native_fixed50_recovery", json.loads((ROOT_SOURCE / "PROTOCOL.json").read_bytes()))
for study in ("native_belief_fixed50_independent_v1", "native_belief_risk_relocation_v1"):
    protocol_inputs(study, json.loads((BASE / study / "PROTOCOL.json").read_bytes()))
for name in ("AGENTS.md", "justfile", "scripts/format.py", "scripts/just-shell.py"):
    add("formatter_support/" + name, BASE / "common_q49_shift_v1/format_repo" / name)
for name in ("REPORT.md", "PUBLIC_AGGREGATE.json", "DURABLE_PROCESS_RECEIPTS.private.json",
             "pack.py", "SOURCE_SEAL.json", "SOURCE_WRITE_RECEIPT.json",
             "FORMAT_RECEIPT.json", "FORMAT.stdout", "FORMAT.stderr"):
    add(name, OUT / name)
receipts = json.loads((OUT / "DURABLE_PROCESS_RECEIPTS.private.json").read_bytes())
assert len(receipts["scientific_processes"]) == 3
for receipt in receipts["scientific_processes"]:
    status = receipt["status"]
    assert status["state"] == "succeeded" and status["exit_code"] == 0
    assert status["terminal_publication_confirmed"] and status["output_complete"] and status["output_durable"]
total = sum(item["bytes"] for item in ENTRIES.values())
assert total < 512 * 1024**2 and len(ENTRIES) < 2048
record = {
    "schema": "hepta.native-belief.complete-private-evidence.v1",
    "members": ENTRIES, "same_source_path_aliases": ALIASES,
    "source_member_count": len(ENTRIES), "source_member_bytes": total,
    "complete_native50_recovery_root_and_source_included": True,
    "all_original128_native_traces_and_capsule_included": True,
    "no_truncated_states_coefficients_or_witnesses": True,
    "fresh512_included": False, "final1024_included": False,
    "scientific_execution_calls_in_packaging": 0,
    "native_488MB_binary_and_linked_libraries_included": False,
    "primary_binary_packet": {
        "name": "Hepta_Native_Confidence_Gauge_and_Safe_Union_20261202.zip",
        "bytes": 270106226,
        "sha256": "4abf290a0d0854bfa9f4ea10e741fd03d641f82d9ae968d1a79857f7548f423c"},
    "python_environment_is_not_a_hermetic_environment_bundle": True,
    "not_self_listed": ["PACKAGE_MANIFEST.private.json", "external PACKAGING_RECEIPT.json"],
}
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
package_sha = digest(PACKAGE)
with zipfile.ZipFile(PACKAGE) as archive:
    names = archive.namelist()
    assert len(names) == len(set(names)) == len(ENTRIES) + 1
    assert archive.read("PACKAGE_MANIFEST.private.json") == manifest_bytes
    for name, item in ENTRIES.items():
        with archive.open(name) as stream:
            assert hashlib.file_digest(stream, "sha256").hexdigest() == item["sha256"], name
receipt = {
    "status": "COMPLETE_ALL_MEMBERS_READBACK_VERIFIED", "package": str(PACKAGE),
    "bytes": PACKAGE.stat().st_size, "sha256": package_sha,
    "member_count": len(ENTRIES) + 1, "uncompressed_source_bytes": total,
    "manifest_sha256": hashlib.sha256(manifest_bytes).hexdigest(),
    "CPU_seconds": time.process_time() - CPU0, "wall_seconds": time.monotonic() - WALL0,
    "timing_scope": "Before stdlib imports except time; final external receipt serialization excluded.",
    "new_solver_calls": 0, "new_model_forward_calls": 0, "fresh512_accessed": False,
    "not_a_new_model_quality_result": True,
}
raw = (json.dumps(receipt, indent=2) + "\n").encode()
with (OUT / "PACKAGING_RECEIPT.json").open("xb") as stream:
    stream.write(raw)
    stream.flush()
    os.fsync(stream.fileno())
print(json.dumps(receipt), flush=True)
