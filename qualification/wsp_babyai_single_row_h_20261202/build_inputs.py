"""Prepare identical scientific inputs with the explicit H runtime/guard delta; zero models."""
import ast
import difflib
import hashlib
import io
import json
import os
from pathlib import Path
import zipfile

U = Path(__file__).resolve().parent
S = U.parent / "single_row_qualification_v1"
EXPECTED = {"bytes": 25984552, "sha256": "fb3135de0f2b8c22fd7899f530d6826b8cd4941100f2575165c2bb6a894328f2"}
def record(data):
    return {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}
def save(path, data):
    with path.open("xb") as f:
        f.write(data); f.flush(); os.fsync(f.fileno())
    assert path.read_bytes() == data
def dump(path, obj):
    save(path, (json.dumps(obj, indent=2, sort_keys=True, allow_nan=False)+"\n").encode())
original = (S / "QUALIFICATION_INPUTS.zip").read_bytes()
assert record(original) == EXPECTED
with zipfile.ZipFile(io.BytesIO(original)) as z:
    assert z.testzip() is None and len(z.namelist()) == len(set(z.namelist()))
    old_manifest = json.loads(z.read("INPUT_MANIFEST.json"))
    assert set(z.namelist()) == set(old_manifest["files"]) | {"INPUT_MANIFEST.json"}
    data = {name: z.read(name) for name in old_manifest["files"]}
    assert all(record(raw) == old_manifest["files"][name] for name, raw in data.items())
before = dict(data)
changed = ("qualifier.py", "EXPECTED_RUNTIME.json", "QUALIFICATION_PROTOCOL.json")
for name in changed:
    data[name] = (U / name).read_bytes()
native = (U / "environment_inventory_v1" / "NATIVE_FILES.json").read_bytes()
assert record(native) == {"bytes": 72860, "sha256": "edac1ab6e71e8e3f9ddc287ab2759bce7b09aed9111c43a24cc621f84a1bb2df"}
data["NATIVE_FILES.json"] = native
assert set(data) - set(before) == {"NATIVE_FILES.json"}
unchanged = [name for name in before if name not in changed]
assert all(data[name] == before[name] for name in unchanged)
assert data["ENDPOINTS.json"] == (S / "ENDPOINTS.json").read_bytes()
for name in ("driver.py", "runtime_inventory.py", "qualifier.py", "build_inputs.py"):
    ast.parse((U / name).read_text(), filename=name)
for name in changed:
    diff = "".join(difflib.unified_diff(before[name].decode().splitlines(True), data[name].decode().splitlines(True),
              fromfile="frozen_colab/"+name, tofile="fixed_H_CPU/"+name))
    save(U / (name + ".diff"), diff.encode())
manifest = {"schema": "hepta.babyai.single-row.H-input-manifest.v1",
    "parent_frozen_input_zip": EXPECTED, "files": {name: record(raw) for name, raw in sorted(data.items())},
    "new_model_forward_calls": 0, "new_optimizer_steps": 0, "new_final_worlds": 0,
    "unchanged_official_sources_checkpoints_evidence_endpoints": True}
manifest_raw = (json.dumps(manifest, indent=2, sort_keys=True)+"\n").encode()
save(U / "INPUT_MANIFEST.json", manifest_raw)
data["INPUT_MANIFEST.json"] = manifest_raw
staging = U / "input_staging_v1"
staging.mkdir()
for name, raw in data.items():
    p = staging / name
    p.parent.mkdir(parents=True, exist_ok=True)
    save(p, raw)
zip_path = U / "QUALIFICATION_INPUTS.zip"
with zipfile.ZipFile(zip_path, "x", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as z:
    for name in sorted(data):
        info = zipfile.ZipInfo(name, (2026,12,2,0,0,0))
        info.compress_type = zipfile.ZIP_DEFLATED
        info.external_attr = 0o100644 << 16
        z.writestr(info, data[name])
with zipfile.ZipFile(zip_path) as z:
    assert z.testzip() is None and sorted(z.namelist()) == sorted(data)
    for name, raw in data.items():
        assert z.read(name) == raw
receipt = {"status": "source_and_input_ready_no_model_execution", "input_zip": record(zip_path.read_bytes()),
    "input_manifest": record(manifest_raw), "members": len(data),
    "decoded_bytes": sum(map(len, data.values())), "unchanged_members": len(unchanged),
    "changed_members": list(changed), "added_members": ["NATIVE_FILES.json"],
    "exact_unchanged_weight_files": [name for name in unchanged if name.startswith("weights/")],
    "rowwise_engine_unchanged": record(data["rowwise_engine.py"]),
    "endpoint_declaration_unchanged": record(data["ENDPOINTS.json"]),
    "full_readback": True, "ast_parse": True, "new_worlds": 0, "new_forward_calls": 0, "new_fit": 0}
dump(U / "INPUT_BUILD_RECEIPT.json", receipt)
print(json.dumps(receipt, sort_keys=True))
