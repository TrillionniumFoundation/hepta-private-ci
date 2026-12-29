"""Read saved source/evidence bytes only; no model imports or execution."""
import hashlib
import io
import json
import sys
import zipfile
from pathlib import Path

def digest(value):
    return hashlib.sha256(value).hexdigest()

def require(ok, message):
    if not ok:
        raise RuntimeError(message)

def unpack(value):
    with zipfile.ZipFile(io.BytesIO(value)) as archive:
        names = [item.filename for item in archive.infolist()]
        require(len(names) == len(set(names)), "duplicate archive members")
        require(all(not name.startswith("/") and ".." not in Path(name).parts
                    for name in names), "archive path")
        return {name: archive.read(name) for name in names}

def main(folder):
    manifest = json.loads((folder / "MANIFEST.json").read_bytes())
    raw = (folder / "AUDIT_INPUTS.zip").read_bytes()
    require(len(raw) == manifest["archive"]["bytes"]
            and digest(raw) == manifest["archive"]["sha256"], "archive identity")
    files = unpack(raw)
    require(set(files) == set(manifest["inputs"]), "input inventory")
    for name, row in manifest["inputs"].items():
        require(len(files[name]) == row["bytes"] and digest(files[name]) == row["sha256"],
                "input identity: " + name)
    prefix = "files/research/hcsn_foundation_20261227/native_return_retention_29c216_v1/"
    original = unpack(files[prefix + "CANDIDATE_AND_INFRASTRUCTURE_EVIDENCE.original.zip"])
    index = json.loads(original["ARCHIVE_CONTENT_INDEX.json"])
    require(set(original) == set(index["files"]) | {"ARCHIVE_CONTENT_INDEX.json"},
            "original archive inventory")
    for name, row in index["files"].items():
        require(len(original[name]) == row["bytes"]
                and digest(original[name]) == row["sha256"], "original item identity")
    source = json.loads(original["SOURCE_MANIFEST.json"])
    for name, row in source["files"].items():
        value = original["source/" + name]
        require(len(value) == row["bytes"] and digest(value) == row["sha256"],
                "original source identity")
        if name != "native_renewal.py":
            require(value == original["original/" + name], "support source changed")
    runtime = files["files/tools/hcsn/direct_stem_20261227/hia_renewal/native_renewal.py"]
    require(runtime == original["source/native_renewal.py"], "published candidate differs")
    require(digest(runtime) == "48a55c78400ecb5a5d83e7310f5a9e78585f5355e11c79baec588560320e5bbf",
            "fixed main runtime differs")
    saved = json.loads(original["metadata/SAVED_RESULTS_REVIEW.json"])
    require(saved["case_count"] == 14 and saved["saved_fixture_predicates"] == 198
            and saved["check_count"] == 210 and saved["fake_scalar_invocations"] == 18
            and saved["real_native_or_scientific_calls"] == 0, "saved result scope")
    result = dict(schema="hepta.main-a09-packaged-readback.v1",
                  main_commit=manifest["main_commit"], input_files=len(files),
                  original_archive_members=len(original),
                  original_archive_content_bindings=len(index["files"]),
                  original_source_bindings=len(source["files"]),
                  published_runtime_equals_archive_candidate=True,
                  supporting_sources_unchanged=6, original_fixture_cases=14,
                  original_fixture_predicates=198, saved_result_review_checks=210,
                  original_fake_scalar_invocations=18,
                  new_fixture_runs=0, new_native_or_model_executions=0)
    print(json.dumps(result, indent=2, sort_keys=True))

if __name__ == "__main__":
    main(Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parent)
