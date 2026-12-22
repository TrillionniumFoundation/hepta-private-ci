#!/usr/bin/env python3
"""Metadata-only qualification: shared parser, imports, source AST and ZIP headers.
Never call scientific run, LDL, solve, Gram, row evaluation or native executable.
"""
import hashlib
import json
import os
from pathlib import Path
import sys
import time
import zipfile

root = Path(sys.argv[1]).resolve()
if (root / "execution-v1").exists():
    raise SystemExit("scientific output already exists")
namespace = {"__name__": "metadata_only_shared_schur_launcher",
             "__file__": str(root / "source-v1/run_once_v1.py")}
raw = (root / "source-v1/run_once_v1.py").read_bytes()
exec(compile(raw, str(root / "source-v1/run_once_v1.py"), "exec"), namespace)
parsed = namespace["parse_cli"]([
    "--execute-frozen-once", "--expected-freeze-sha256", "0"*64,
])
if not parsed.execute_frozen_once:
    raise SystemExit("shared CLI qualification failed")
index = namespace["original_reference_index"]()
read_original = lambda rel: namespace["read_reference"](rel, index)
core, helpers, serialization = namespace["load_core"](read_original)
if tuple(helpers) != core["LEGACY_FUNCTIONS"]:
    raise SystemExit("pure helper definition roster mismatch")
# Metadata-only ZIP header decoding qualifies the same encodings/decompression imports.
# No array values, design, moments, regression, fraction solution or model are evaluated.
zip_headers = []
for cell in core["CELLS"]:
    rel = "frozen-source/inputs/cell_" + str(cell) + "/FEATURES.npz"
    data = read_original(rel)
    with zipfile.ZipFile(__import__("io").BytesIO(data)) as package:
        entries = package.infolist()
        zip_headers.append({"cell": cell, "members": [
            {"name": e.filename, "bytes": e.file_size, "compressed_bytes": e.compress_size,
             "compression": e.compress_type, "flag_bits": e.flag_bits} for e in entries]})
# Qualify the same bounded tree traversal and JSON encoder paths before capture.
regular = [p for p in sorted(root.rglob("*")) if p.is_file()]
json.dumps({"regular_files": len(regular)}, sort_keys=True, ensure_ascii=False)
identity = namespace["runtime_identity"]()
if identity["python_flags"] != namespace["EXPECTED_PYTHON_FLAGS"]:
    raise SystemExit("required actual isolated Python flags absent")
affinity = sorted(os.sched_getaffinity(0))
if not affinity:
    raise SystemExit("no allowed CPU")
runtime = {
    "schema": "hepta.p15.shared-schur.runtime-pins.v1",
    "experiment_id": namespace["ID"], "identity": identity,
    "selected_cpu": affinity[0],
    "qualification": "actual shared ArgumentParser construction/parse_args; core definitions only; ZIP headers only",
    "scientific_core_calls": 0, "factorizations": 0, "native_calls": 0,
    "launcher_sha256": hashlib.sha256(raw).hexdigest(),
    "core_sha256": namespace["sha"](root / "source-v1/shared_schur_v1.py"),
    "qualifier_sha256": namespace["sha"](root / "source-v1/qualify_runtime_v1.py"),
    "prior_runtime_comparison_scope": "new explicit source/runtime freeze, not a reused prior process",
}
qualified = namespace["verify_runtime"](runtime)
available = {}
for line in Path("/proc/meminfo").read_text().splitlines():
    fields = line.split()
    if fields[0].rstrip(":") in ("MemAvailable", "MemTotal"):
        available[fields[0].rstrip(":")] = int(fields[1])*1024
disk = os.statvfs(root)
receipt = {
    "schema": "hepta.p15.shared-schur.metadata-qualification.v1",
    "scientific_execution_started": False, "execution_directory_absent": True,
    "argv_parsed_by_actual_helper": vars(parsed),
    "legacy_definitions_compiled_only": list(helpers),
    "scientific_function_calls": 0, "native_calls": 0,
    "actual_runtime_qualification": qualified,
    "zip_metadata_only": zip_headers,
    "read_only_resource_observation": {
        "memory": available, "disk_free_bytes": disk.f_bavail*disk.f_frsize,
        "allowed_cpu_affinity": affinity, "selected_cpu": affinity[0],
        "load_average": list(os.getloadavg()), "proc_cgroup": Path("/proc/self/cgroup").read_text(),
    },
    "fresh_admission_required_again_at_execution": True,
}
out = root / "runtime"
out.mkdir(exist_ok=False)
for name, value in (("RUNTIME_PINNED_V1.json", runtime), ("METADATA_QUALIFICATION.json", receipt)):
    data = (json.dumps(value, sort_keys=True, indent=2, allow_nan=False)+"\n").encode()
    with (out / name).open("xb") as handle:
        handle.write(data)
if (root / "execution-v1").exists():
    raise SystemExit("unexpected scientific output")
print(json.dumps({
    "scientific_execution_started": False, "scientific_function_calls": 0,
    "native_calls": 0, "runtime_sha256": namespace["sha"](out / "RUNTIME_PINNED_V1.json"),
    "qualification_sha256": namespace["sha"](out / "METADATA_QUALIFICATION.json"),
    "unique_external_files": qualified["unique_external_files_checked"],
    "selected_cpu": affinity[0], "memory_available": available.get("MemAvailable"),
    "disk_free": disk.f_bavail*disk.f_frsize,
}, sort_keys=True))
