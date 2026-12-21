import io
import json
import sys
import zipfile
from pathlib import Path

params = json.load(sys.stdin)
namespace = {"__name__": "finalization_collector"}
exec(compile(params["collector"], "COLLECT_FINALIZATION.py", "exec"), namespace)
collect, sha, pin = namespace["collect"], namespace["sha"], namespace["pin"]
base = Path(params["base"])
out = base / "finalization_delivery_v1"
out.mkdir()
data = collect(base, "FMT_RESULT.json", params["fmt_result_sha256"], params["script_paths"])
def encode(value):
    return (json.dumps(value, sort_keys=True, ensure_ascii=False, indent=2) + "\n").encode()
def blob(raw):
    import hashlib
    return hashlib.sha1(b"blob " + str(len(raw)).encode() + bytes([0]) + raw).hexdigest()
def write_archive(path, payloads, modes=None):
    with zipfile.ZipFile(path, "x", compression=zipfile.ZIP_DEFLATED, compresslevel=9) as archive:
        for name, raw in sorted(payloads.items()):
            item = zipfile.ZipInfo(name, date_time=(2026, 12, 20, 0, 0, 0))
            item.create_system = 3
            item.external_attr = (0o100000 | (modes or {}).get(name, 0o644)) << 16
            item.compress_type = zipfile.ZIP_DEFLATED
            archive.writestr(item, raw, compress_type=zipfile.ZIP_DEFLATED, compresslevel=9)
    with zipfile.ZipFile(path) as archive:
        assert len(archive.namelist()) == len(set(archive.namelist())) == len(payloads)
        assert set(archive.namelist()) == set(payloads)
        for name, raw in payloads.items():
            assert archive.read(name) == raw, "ZIP payload changed: " + name
            assert (archive.getinfo(name).external_attr >> 16) & 0o777 == (modes or {}).get(name, 0o644), name
    raw = path.read_bytes()
    return {"file": path.name, **pin(raw), "git_blob": blob(raw),
            "entries": len(payloads), "all_payloads_readback": True}
mapping = params["repository_mapping"]
assert mapping["before_repository_ref"] == "d83101a2a45c6aa6a2092c1bbd3917bb28e02472"
assert len(mapping["entries"]) == 29
repository_overlay = {}
with zipfile.ZipFile(io.BytesIO(data["tested_zip"])) as archive:
    for entry in mapping["entries"]:
        rel = entry["fixture_path"]
        before = archive.read(rel)
        after = data["final_payloads"][rel]
        assert blob(before) == entry["before_git_blob"], rel
        assert pin(before) == {"bytes": entry["before_bytes"], "sha256": entry["before_sha256"]}, rel
        assert blob(after) == entry["after_git_blob"], rel
        assert pin(after) == {"bytes": entry["after_bytes"], "sha256": entry["after_sha256"]}, rel
        repository_overlay["repository_overlay/" + entry["repository_path"]] = after
assert len(repository_overlay) == 29
context_record = json.loads(data["records"]["finalization/FORMAT_CONTEXT_INPUTS.json"])
for entry in context_record["files"]:
    assert blob(data["format_context"][entry["path"]]) == entry["git_blob_sha1"], entry["path"]
assert len(data["final_payloads"]) == 487
assert sum(x["added_lines"] for x in mapping["entries"]) == 203
assert sum(x["removed_lines"] for x in mapping["entries"]) == 104
assert sha((base / "fresh_run1/replay_evidence/REPLAY_RESULT.json").read_bytes()) == params["tested_result_sha256"]
data["summary"].update({
    "before_repository_ref": mapping["before_repository_ref"],
    "repository_overlay_files_verified": 29, "before_after_git_blob_identity_verified": True,
    "added_diff_lines": 203, "removed_diff_lines": 104, "successful_fix_reported_warnings": 4,
    "retained_test_result_sha256": params["tested_result_sha256"],
    "new_tests": 0, "new_native_calls": 0, "new_fix_or_fmt_calls": 0,
})
final_manifest = {
    "schema": "hepta.final-workspace-sources.v1",
    "files": {rel: {**pin(raw), "mode": (base / "fresh_run1" / rel).stat().st_mode & 0o777}
              for rel, raw in sorted(data["final_payloads"].items())},
    "tested_source_zip_sha256": sha(data["tested_zip"]),
    "tested_input_files": 473, "formatter_context_files": 14,
    "formatted_files": 29, "tests_rerun_after_finalization": False,
    "fmt_result_sha256": params["fmt_result_sha256"],
    "test_claim_applies_to": "Original combined_sources.zip; no post-format test run",
}
final_manifest_bytes = encode(final_manifest)
source_package = write_archive(out / "final_workspace_sources.zip",
                               {**data["final_payloads"], "FINAL_WORKSPACE_MANIFEST.json": final_manifest_bytes},
                               modes={rel: item["mode"] for rel, item in final_manifest["files"].items()})
source_family = {
    "schema": "hepta.tested-and-final-source-family.v1",
    "tested": {"file": "combined_sources.zip", **pin(data["tested_zip"]),
               "git_blob": blob(data["tested_zip"]), "passed_regular_tests": 774, "passed_cold_tests": 1},
    "finalized": source_package, "final_source_payloads": 487,
    "final_manifest_sha256": sha(final_manifest_bytes), "tests_rerun_after_finalization": False,
}
generated = {
    "README_ZH.md": params["readme"].encode(),
    "COLLECT_FINALIZATION.py": params["collector"].encode(),
    "SEAL_FINALIZATION.py": params["sealer"].encode(),
    "SEAL_FINALIZATION_INPUTS.json": encode(params),
    "REPOSITORY_OVERLAY.json": encode(mapping),
    "INDEPENDENT_RESULT.json": encode(data["summary"]),
    "INDEPENDENT_DIFF.patch": data["patch"],
    "FINAL_WORKSPACE_MANIFEST.json": final_manifest_bytes,
    "SOURCE_FAMILY.json": encode(source_family),
}
for name, raw in {**generated, **repository_overlay}.items():
    target = out / name
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(raw)
payloads = {
    **data["records"],
    **{"formatter_context/" + rel: raw for rel, raw in data["format_context"].items()},
    **repository_overlay, **generated,
    "combined_sources.zip": data["tested_zip"], "REPLAY_MANIFEST.json": data["tested_manifest"],
}
archive_manifest = {
    "schema": "hepta.finalization-evidence-archive.v1",
    "payloads": {rel: pin(raw) for rel, raw in sorted(payloads.items())},
    "finalization_record_files": len(data["records"]),
    "formatter_context_files": 14, "repository_overlay_files": 29,
    "tests_rerun_after_finalization": False,
}
archive_manifest_bytes = encode(archive_manifest)
(out / "ARCHIVE_MANIFEST.json").write_bytes(archive_manifest_bytes)
evidence_package = write_archive(out / "finalization_evidence.zip",
                                {**payloads, "ARCHIVE_MANIFEST.json": archive_manifest_bytes})
again = collect(base, "FMT_RESULT.json", params["fmt_result_sha256"], params["script_paths"])
for key in ["records", "format_context", "final_payloads", "tested_zip", "tested_manifest", "patch"]:
    assert again[key] == data[key], "Input changed during sealing: " + key
delivery = {
    "schema": "hepta.finalization-delivery.v1", "status": "PASS_BYTE_IDENTITY_SEAL",
    "evidence": evidence_package, "final_source": source_package,
    "evidence_payload_files": len(payloads), "evidence_payload_bytes": sum(map(len, payloads.values())),
    "archive_manifest_sha256": sha(archive_manifest_bytes),
    "independent_result_sha256": sha(generated["INDEPENDENT_RESULT.json"]),
    "repository_overlay_sha256": sha(generated["REPOSITORY_OVERLAY.json"]),
    "readme_sha256": sha(generated["README_ZH.md"]),
    "new_tests": 0, "new_native_calls": 0, "new_fix_or_fmt_calls": 0,
}
(out / "DELIVERY.json").write_bytes(encode(delivery))
print(json.dumps({"output": str(out), "delivery": delivery,
                  "changes": len(data["summary"]["changes_from_tested"]),
                  "record_files": len(data["records"])}, ensure_ascii=False, indent=2))
