"""Metadata-only freeze of the reviewed direct-quarter cloud wrapper; no candidate import."""
import ast
import difflib
import hashlib
import json
import os
from pathlib import Path
import stat
import sys

ROOT = Path("/home/qian-qi/hepta-cell-fcf2-mem-direct-quarter-20261223-v1/cloud-build-v1")
BASE = ROOT.parent
SOURCE_SHA = "25326d9b008939fc615848ed321fe169b742fe6d87c823da6bd82beda255c51e"
WRAPPER_SHA = "91d571f776846070b3e16b5e8968bb8fd538ea28f9e48dfa164b92c2d578407a"
OLD = Path("/home/qian-qi/hepta-cell-fcf2-version-trace-q24-20261223-v1/cloud-build-v2/CLOUD_BUILD_V2.py")
DRAFT = BASE / "cloud-build-draft-v1/CLOUD_BUILD_DRAFT_V1.py"
INPUT_NAMES = (
    "CLOUD_BUILD_V1.py", "CLOUD_BUILD_CONTRACT_V1_ZH.md",
    "PRIVATE_INPUTS_PENDING_ROOT_GO_V1.json", "ROOT_BUILD_GO_TEMPLATE_V1.json",
    "EXECUTION_PLAN_V1.json", "freeze_metadata_v1.py",
    "freeze_metadata_v2.py", "METADATA_FREEZE_ATTEMPT1_FAILURE.json",
)

def pin(path):
    path = Path(path)
    before = path.lstat()
    if not stat.S_ISREG(before.st_mode) or before.st_nlink != 1:
        raise ValueError("not an independent regular file: " + str(path))
    raw = path.read_bytes()
    after = path.lstat()
    fields = ("st_dev", "st_ino", "st_mode", "st_nlink", "st_size", "st_mtime_ns", "st_ctime_ns")
    if any(getattr(before, key) != getattr(after, key) for key in fields) or len(raw) != before.st_size:
        raise ValueError("file changed while reading: " + str(path))
    return {"path": str(path), "bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest(),
            "mode": oct(stat.S_IMODE(after.st_mode)), "device": str(after.st_dev),
            "inode": str(after.st_ino), "mtime_ns": str(after.st_mtime_ns),
            "ctime_ns": str(after.st_ctime_ns)}, raw

def require_pin(path, expected, size=None):
    info, raw = pin(path)
    if info["sha256"] != expected or (size is not None and info["bytes"] != size):
        raise ValueError("frozen bytes differ: " + str(path))
    return info, raw

def write(path, raw):
    with path.open("xb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())

def doc(path, value):
    write(path, (json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False) + "\n").encode())

def main():
    if not __debug__:
        raise RuntimeError("Python optimization is forbidden")
    os.umask(0o077)
    if {x.name for x in ROOT.iterdir()} != set(INPUT_NAMES):
        raise ValueError("cloud freeze directory differs from the eight declared inputs")
    originals = {}
    source_manifest, raw = require_pin(BASE / "candidate-v1/SOURCE_MANIFEST_V1.json", SOURCE_SHA, 4609)
    originals[source_manifest["path"]] = source_manifest
    original_sources = json.loads(raw)["source_files"]
    if len(original_sources) != 23:
        raise ValueError("source count")
    for item in original_sources:
        p, _ = require_pin(BASE / "candidate-v1" / item["path"], item["sha256"], item["bytes"])
        originals[p["path"]] = p
    for name, size, digest in (
        ("BUILD_RESULT.json", 980, "5e8769b8729dbd8707cb2f020e6705b01637175187e1abcf0e404cde59604ad4"),
        ("direct_quarter.hepta", 10000, "8c49366597deba1353e5199f325a081e2bd7d7c3a98f9fc0b50d5024b4d064e8"),
        ("prepared.hepta", 9982, "f90bda06e2956520699ba27b90486bd5b0e8a96c495cb754094c522b1fada0d8"),
        ("program.json", 79758, "63a91f2c3ccc03de14f008190b11100180b68ac2acfa5d762cb0b97cb5e405ec"),
        ("BUILD_INPUT.json", 31598, "de185bb1fb10ac9caa2d6c7eb2fe9be39e5d83603d7474bdae0ba13bc4ae9016"),
    ):
        p, _ = require_pin(BASE / "render-once-v1" / name, digest, size)
        originals[p["path"]] = p
    packet_pin, packet_raw = require_pin(BASE / "cloud-preparation-v1/PACKET_RESULT_V1.json",
        "2a0a5f66376d05fb4aaca877866aa09810ad00fd3433ab215670b6577b811d9a", 1839)
    originals[packet_pin["path"]] = packet_pin
    packets = json.loads(packet_raw)["packets"]
    for item in packets:
        p, _ = require_pin(item["path"], item["sha256"], item["bytes"])
        if p["mode"] != "0o600":
            raise ValueError("private packet mode differs")
        originals[p["path"]] = p
    old_pin, old_raw = require_pin(OLD, "c90346012518c77b6468bc8413a7dbb7a8477ffc6fd54ea681951201cac37f8a", 17321)
    draft_pin, draft_raw = require_pin(DRAFT, "bbb4ba92db2c274380d6d4c80e990c0da7bcc00981d7ec134c8168ec11f4b33b", 18537)
    originals[old_pin["path"]] = old_pin
    originals[draft_pin["path"]] = draft_pin
    new_pin, new_raw = require_pin(ROOT / "CLOUD_BUILD_V1.py", WRAPPER_SHA, 18767)
    ast.parse(new_raw, filename=str(ROOT / "CLOUD_BUILD_V1.py"))
    before_new = [pin(ROOT / name)[0] for name in INPUT_NAMES]
    for name in INPUT_NAMES:
        os.chmod(ROOT / name, 0o600)
    for before in before_new:
        after, _ = pin(before["path"])
        if after["bytes"] != before["bytes"] or after["sha256"] != before["sha256"] or after["mode"] != "0o600":
            raise ValueError("mode-only preparation altered bytes")
    for filename, prior, prior_name in (
        ("TRACE_WRAPPER_TO_DIRECT_V1.diff", old_raw, str(OLD)),
        ("UNBOUND_DRAFT_TO_FINAL_V1.diff", draft_raw, str(DRAFT)),
    ):
        delta = "".join(difflib.unified_diff(prior.decode().splitlines(True),
            new_raw.decode().splitlines(True), fromfile=prior_name, tofile=str(ROOT / "CLOUD_BUILD_V1.py")))
        write(ROOT / filename, delta.encode())
    names = list(INPUT_NAMES) + ["TRACE_WRAPPER_TO_DIRECT_V1.diff", "UNBOUND_DRAFT_TO_FINAL_V1.diff"]
    entries = []
    for name in names:
        p, _ = pin(ROOT / name)
        entries.append({"path": name, "bytes": p["bytes"], "sha256": p["sha256"], "mode": p["mode"]})
    manifest = {"schema": "hepta.mem.direct-quarter.cloud-wrapper-source.v1",
        "status": "STATIC_FROZEN_PENDING_ROOT_BUILD_GO", "files": entries, "count": len(entries),
        "candidate_source_manifest": source_manifest, "packet_result": packet_pin,
        "actual_root_render_job": "1a2a6e7ef0f-d253-19547",
        "actual_source_generation_count": 1, "new_compiler_or_native_calls": 0,
        "new_plan_or_resource_allocation": 0}
    doc(ROOT / "SOURCE_MANIFEST_V1.json", manifest)
    for path, before in originals.items():
        if pin(path)[0] != before:
            raise ValueError("original bytes/stat changed: " + path)
    manifest_pin, _ = pin(ROOT / "SOURCE_MANIFEST_V1.json")
    doc(ROOT / "FREEZE_V1.json", {
        "status": "PASS_METADATA_FREEZE_ONLY", "manifest": manifest_pin,
        "originals": list(originals.values()), "source_23_and_render_5_unchanged": True,
        "packets_unchanged": True, "only_new_input_modes_changed_to": "0600",
        "wrapper_AST_only": True, "candidate_or_compiler_imports": 0,
        "metadata_attempt": 2, "original_failure_retained": "METADATA_FREEZE_ATTEMPT1_FAILURE.json",
        "render": 0, "compiler": 0, "native": 0, "Rust": 0, "formal_data": 0,
        "training": 0, "plan": 0, "allocate": 0, "execute": 0,
        "actual_root_GO_pending": True, "actual_private_manifest_pending": True,
        "ns_identity_representation": "remote Python exact integers encoded as decimal strings",
    })
    descriptor = os.open(ROOT, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(descriptor)
    finally:
        os.close(descriptor)
    print(json.dumps({"status": "PASS_METADATA_FREEZE_ONLY", "manifest": manifest_pin,
                      "freeze": pin(ROOT / "FREEZE_V1.json")[0]}))

if __name__ == "__main__":
    main()
