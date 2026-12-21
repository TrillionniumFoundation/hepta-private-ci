import hashlib
import json
import os
import stat
import sys
import zipfile
from pathlib import Path

params = json.load(sys.stdin)
base = Path(params["base"])
out = base / "tested_delivery_v1"
out.mkdir()
def sha(data):
    return hashlib.sha256(data).hexdigest()
def pin(data):
    return {"bytes": len(data), "sha256": sha(data)}
def encoded(value):
    return (json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2) + "\n").encode()
allowed_root = [
    "combined_sources.zip", "REPLAY_MANIFEST.json", "REPLAY_FRESH.py",
    "SOURCE_PACKAGE_RESULT.json", "FRESH_RUN_DRIVER.json",
    "FRESH_RUN.stdout.txt", "FRESH_RUN.stderr.txt", "COMBINED_GATE_SUMMARY.json",
    "CREATE_COMBINED.py", "CREATE_COMBINED_INPUTS.json",
    "CORRECT_ORIGINAL_DEPENDENCIES.py", "CORRECT_ORIGINAL_DEPENDENCIES_INPUTS.json",
    "PACK_COMBINED.py", "PACK_COMBINED_INPUTS.json",
    "REPLAY_FRESH_BEFORE_FIXTURE_ENV.py", "REPLAY_FRESH_BEFORE_TOOL_CHECK.py",
    "REPLAY_FRESH_BEFORE_JUNIT_COPY.py",
]
paths = [base / name for name in allowed_root]
for relative in ["prepared/preparation_evidence", "fresh_run1/replay_evidence"]:
    root = base / relative
    assert root.is_dir() and not root.is_symlink(), relative
    paths += [p for p in root.rglob("*") if p.is_file()]
input_bytes = {}
for path in sorted(paths):
    relative = str(path.relative_to(base))
    assert not path.is_symlink() and stat.S_ISREG(path.stat().st_mode), relative
    assert not ({"target", ".git", "__pycache__", "tools"} & set(path.relative_to(base).parts)), relative
    input_bytes[relative] = path.read_bytes()
assert len(input_bytes) == len(paths) == 443
assert sha(input_bytes["combined_sources.zip"]) == params["source_zip_sha256"]
assert sha(input_bytes["REPLAY_FRESH.py"]) == params["entrypoint_sha256"]
assert sha(input_bytes["fresh_run1/replay_evidence/REPLAY_RESULT.json"]) == params["replay_result_sha256"]
namespace = {"__name__": "retained_evidence_verifier"}
exec(compile(params["verifier"], "VERIFY_TESTED_DELIVERY.py", "exec"), namespace)
verification = namespace["verify"](base)
generated = {
    "README_ZH.md": params["readme"].encode(),
    "VERIFY_TESTED_DELIVERY.py": params["verifier"].encode(),
    "VERIFICATION_RESULT.json": encoded(verification),
    "INVENTORY_READONLY.py": params["inventory_script"].encode(),
    "INVENTORY_READBACK.json": params["inventory_text"].encode(),
    "DRIVER_JOB_STATUS.json": params["driver_status_text"].encode(),
    "ENTRYPOINT_V5_DELTA.json": encoded(params["entrypoint_delta"]),
    "SEAL_TESTED_DELIVERY.py": params["seal_script"].encode(),
    "SEAL_TESTED_DELIVERY_INPUTS.json": encoded(params),
}
for name, data in generated.items():
    (out / name).write_bytes(data)
for relative, data in input_bytes.items():
    assert (base / relative).read_bytes() == data, "input changed during verification: " + relative
payloads = {**input_bytes, **generated}
manifest = {
    "schema": "hepta.combined-tested-delivery-archive.v1",
    "payloads": {name: pin(data) for name, data in sorted(payloads.items())},
    "input_files": len(input_bytes), "generated_support_files": len(generated),
    "source_zip_sha256": params["source_zip_sha256"],
    "scope": "Immutable tested inputs and retained functional evidence; excludes later finalization and fresh working sources.",
}
manifest_bytes = encoded(manifest)
(out / "ARCHIVE_MANIFEST.json").write_bytes(manifest_bytes)
archive = out / "combined_tested_evidence.zip"
with zipfile.ZipFile(archive, "x", compression=zipfile.ZIP_DEFLATED, compresslevel=9) as zipped:
    for name, data in sorted({**payloads, "ARCHIVE_MANIFEST.json": manifest_bytes}.items()):
        info = zipfile.ZipInfo(name, date_time=(2026, 12, 20, 0, 0, 0))
        info.create_system = 3
        info.external_attr = 0o100644 << 16
        info.compress_type = zipfile.ZIP_DEFLATED
        zipped.writestr(info, data, compress_type=zipfile.ZIP_DEFLATED, compresslevel=9)
with zipfile.ZipFile(archive) as zipped:
    names = zipped.namelist()
    assert len(names) == len(set(names)) == len(payloads) + 1
    assert set(names) == set(payloads) | {"ARCHIVE_MANIFEST.json"}
    assert zipped.read("ARCHIVE_MANIFEST.json") == manifest_bytes
    for name, expected in manifest["payloads"].items():
        assert pin(zipped.read(name)) == expected, "archive mismatch: " + name
for relative, data in input_bytes.items():
    assert (base / relative).read_bytes() == data, "input changed after archive: " + relative
archive_data = archive.read_bytes()
def git_blob(data):
    return hashlib.sha1(b"blob " + str(len(data)).encode() + bytes([0]) + data).hexdigest()
delivery = {
    "schema": "hepta.combined-tested-delivery.v1", "status": "PASS_RETAINED_EVIDENCE_SEAL",
    "archive": archive.name, **pin(archive_data), "git_blob": git_blob(archive_data),
    "archive_entries": len(payloads) + 1, "payload_files": len(payloads),
    "payload_bytes": sum(len(data) for data in payloads.values()),
    "input_files_unchanged": len(input_bytes), "archive_payloads_readback": len(payloads),
    "archive_manifest_sha256": sha(manifest_bytes),
    "verification_sha256": sha(generated["VERIFICATION_RESULT.json"]),
    "readme_sha256": sha(generated["README_ZH.md"]),
    "source_zip": {**pin(input_bytes["combined_sources.zip"]), "git_blob": git_blob(input_bytes["combined_sources.zip"])},
    "new_tests": 0, "new_native_calls": 0, "fix_or_fmt_calls": 0,
    "finalization_included": False,
}
(out / "DELIVERY.json").write_bytes(encoded(delivery))
print(json.dumps({"delivery_root": str(out), "delivery": delivery,
                  "verification": verification}, ensure_ascii=False, indent=2))
