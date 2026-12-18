"""Verify and extract the canonical full generation archive without producer imports or quality."""
import base64
import hashlib
import json
from pathlib import Path, PurePosixPath
import zipfile
ROOT = Path("/workspace/scratch/81f07e346b54/runtime_public8_artifacts")
ARCHIVE = ROOT / "ORIGINAL_GENERATION_RESULTS.zip"
MANIFEST = ROOT / "ORIGINAL_GENERATION_RESULTS.manifest.json"
DEST = ROOT / "full_generation_v1"
manifest_raw = MANIFEST.read_bytes()
assert hashlib.sha256(manifest_raw).hexdigest() == "038cbf8d5e397a38cfb54af65f5c2cae35282c727387ab008ba3249368f0d7b2"
manifest = json.loads(manifest_raw)
raw = ARCHIVE.read_bytes()
assert len(raw) == 17598687
assert hashlib.sha256(raw).hexdigest() == "81e7ed4d802a1199674d2740d5e68a70babcc5b152183cb8d2abec124734b680"
git_sha = hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()
assert git_sha == "56b4c1bfa1e2d4594b0e7904c78ef8cb514188fc"
expected = manifest["files"]
assert len(expected) == manifest["members"] == 127
member_records = {}
with zipfile.ZipFile(ARCHIVE) as archive:
    names = archive.namelist()
    assert len(names) == len(set(names)) == 127 and set(names) == set(expected)
    assert archive.testzip() is None
    for name in names:
        rel = PurePosixPath(name)
        assert not rel.is_absolute() and ".." not in rel.parts and not name.endswith("/")
        info = archive.getinfo(name)
        assert info.file_size == expected[name]["bytes"]
        assert info.file_size <= 33554432
        data = archive.read(name)
        record = {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}
        assert record == expected[name], name
        member_records[name] = record
    science_raw = archive.read("results/artifact-manifest.json")
    assert hashlib.sha256(science_raw).hexdigest() == "72d48fc3030910de26862c607da3a8a78fca15885de25a1197024178067aec0a"
    science = json.loads(science_raw)
    assert science["complete"] is True and len(science["files"]) == 115
    for row in science["files"]:
        assert member_records["results/" + row["path"]] == {k: row[k] for k in ("bytes", "sha256")}
    binding = json.loads(archive.read("SOURCE_BINDING.json"))
    assert binding["source_commit"] == "7581f7a786372f26543de45f2ebab39d6fad2f9b"
    assert binding["policy_freeze_commit"] == "95a5dde9715957e275ef58dea984a33b2132ec99"
    assert binding["actual_head0_head1_float64_sha256"] == "a0516ad2de34fcabdab133597c8c6a733cdf32db017075b8feeb4c44ceb6bc16"
    assert len(binding["source_git_blobs"]) == 7
    for name, expected_git in binding["source_git_blobs"].items():
        data = archive.read("sources/" + name)
        assert hashlib.sha1(b"blob " + str(len(data)).encode() + b"\0" + data).hexdigest() == expected_git
    policy = archive.read("POLICY_FROZEN.original.json")
    assert hashlib.sha256(policy).hexdigest() == "fabca726ff6ebeec06a38b5260e038e107d0e8d9c3640bf27f1f8bc74c7ac274"
    assert archive.read("results/INPUT_POLICY_FREEZE.original.json") == policy
    encoded_body = json.dumps({"content": base64.b64encode(raw).decode("ascii"), "encoding": "base64"},
                              separators=(",", ":")).encode()
    assert len(encoded_body) == 23464950
    assert hashlib.sha256(encoded_body).hexdigest() == "98efcff8cc771ea0b0010fddf7478a3be5976e44874885aa8279044280cf5152"
    DEST.mkdir(mode=0o700, exist_ok=False)
    for name in names:
        path = DEST / name
        path.parent.mkdir(parents=True, exist_ok=True)
        data = archive.read(name)
        with path.open("xb") as handle:
            handle.write(data)
        assert hashlib.sha256(path.read_bytes()).hexdigest() == expected[name]["sha256"]
report = {
    "schema": "new8-full-generation-local-byte-integrity-v1", "complete": True,
    "archive": str(ARCHIVE), "archive_bytes": len(raw),
    "archive_sha256": hashlib.sha256(raw).hexdigest(), "archive_git_blob": git_sha,
    "member_count": 127, "all_member_crc_sha256_sizes_equal": True,
    "all_115_science_manifest_members_equal": True,
    "all_seven_science_source_git_blobs_equal": True,
    "actual_old8_policy_exact_bytes_equal": True,
    "normal_gh_upload_body_reconstructed_sha256_equal": True,
    "full_generation_root": str(DEST / "results"),
    "model_policy_or_quality_execution": False, "array_interpretation": False,
    "verifier_source_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
    "verifier_source_git_blob": hashlib.sha1(b"blob " + str(len(Path(__file__).read_bytes())).encode() + b"\0" + Path(__file__).read_bytes()).hexdigest(),
    "members": member_records,
}
output = json.dumps(report, indent=2, sort_keys=True, allow_nan=False) + "\n"
with (ROOT / "FULL_GENERATION_LOCAL_VERIFICATION.json").open("x") as handle:
    handle.write(output)
print(output, end="")
