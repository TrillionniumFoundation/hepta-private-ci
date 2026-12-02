"""Package immutable native-owner evidence; no model or handler execution."""
from pathlib import Path
import argparse
import hashlib
import json
import os
import stat
import time
import zipfile

ROOT = Path(__file__).resolve().parent.parent
OLD = ROOT.parent / "native_confidence_gauge_v1"


def identity(path):
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    with os.fdopen(fd, "rb") as stream:
        before = os.fstat(stream.fileno())
        assert stat.S_ISREG(before.st_mode) and before.st_nlink == 1, str(path)
        digest = hashlib.file_digest(stream, "sha256").hexdigest()
        after = os.fstat(stream.fileno())
    keys = ("st_dev", "st_ino", "st_size", "st_mtime_ns", "st_ctime_ns")
    assert all(getattr(before, key) == getattr(after, key) for key in keys), str(path)
    return {"source_path": str(path), "bytes": before.st_size, "sha256": digest,
            "source_mode": oct(stat.S_IMODE(before.st_mode))}


def main(expected_review):
    os.umask(0o077)
    started = time.monotonic()
    result_path = ROOT / "execution_v1/RESULT.json"
    assert identity(result_path)["sha256"] == "956e1654a4ebbe904a56ec4c019a49f25dd58584fd92db7957a7aa7fabe89662"
    result = json.loads(result_path.read_bytes())
    assert result["status"] == "NATIVE_OWNER_AND_SINGLE_WORLD_ROUNDTRIP_QUALIFIED"
    assert result["actual_handler_calls"] == 3 and result["new_worlds"] == 0
    review_path = ROOT / "independent_review_v1/REVIEW.json"
    assert identity(review_path)["sha256"] == expected_review
    review = json.loads(review_path.read_bytes())
    assert review["status"] == "INDEPENDENT_NATIVE_OWNER_ARTIFACT_AUDIT_PASS"
    runtime_path = ROOT / "bin/BINARY_RUNTIME_RECEIPT.json"
    assert identity(runtime_path)["sha256"] == "bc4c166bc49ef700195bc5f70ea01e25486ed5d65719ca53016c1241dda3919c"
    runtime = json.loads(runtime_path.read_bytes())
    binary = Path(runtime["binary"])
    assert identity(binary)["sha256"] == runtime["binary_sha256"] == result["binary_sha256"]
    assert identity(ROOT / "bin/BUILD_QUALIFICATION.json")["sha256"] == runtime["qualification_result_sha256"]
    build = json.loads((ROOT / "bin/BUILD_QUALIFICATION.json").read_bytes())
    assert build["passed"] and build["complete"]
    for step in build["steps"]:
        assert identity(ROOT / "delivery_v1/validation" / (step["name"] + ".log"))["sha256"] == step["log_sha256"]
    ci = json.loads((ROOT / "delivery_v1/formal_ci/test_only09/RUN.json").read_bytes())
    assert ci["head_sha"] == "9c842bf35a6f9bbedb3e20abd0d641ac7bdb9f95"
    assert ci["status"] == "completed" and ci["conclusion"] == "success"
    assert (ROOT / "delivery_v1/formal_ci/test_only09/JOB.log").stat().st_size > 1000000

    members = {}
    def add(name, path):
        assert not name.startswith("/") and ".." not in Path(name).parts
        assert name not in members
        assert path.exists()
        members[name] = path
    seal = json.loads((ROOT / "SOURCE_SEAL.json").read_bytes())
    assert seal["commit"] == "81fa513159e77709a79bec3165bb5fe6031c00e0"
    add("source/SOURCE_SEAL.json", ROOT / "SOURCE_SEAL.json")
    for name, digest in seal["files"].items():
        path = ROOT / name
        assert identity(path)["sha256"] == digest
        add("source/" + name, path)
    for group in ("execution_v1", "independent_review_v1", "delivery_v1"):
        for path in sorted((ROOT / group).rglob("*")):
            info = path.lstat()
            assert not stat.S_ISLNK(info.st_mode), str(path)
            if stat.S_ISREG(info.st_mode):
                add(str(path.relative_to(ROOT)), path)
    for name in ("BUILD_BINARY.json", "BUILD_QUALIFICATION.json", "BINARY_RUNTIME_RECEIPT.json"):
        add("runtime/" + name, ROOT / "bin" / name)
    add("runtime/bin/" + binary.name, binary)
    for item in runtime["libraries"]:
        path = Path(item["path"])
        assert identity(path)["sha256"] == item["sha256"]
        add("runtime/libraries/" + path.name, path)
    for relative in ("inputs/base4324.safetensors", "inputs/neutral4373.safetensors",
                     "inputs/ROUNDTRIP.request.json", "inputs/RUNTIME_CONFIG.json",
                     "execution_v1/native/ROUNDTRIP.json"):
        add("old08_reference/" + relative, OLD / relative)
    previous = json.loads((OLD / "execution_v1/native/ROUNDTRIP.json").read_bytes())
    old_candidate = Path(previous["candidate"]["artifact_path"])
    assert identity(old_candidate)["sha256"] == "1c45201e724e8b66cb73ad953c3fc593021509bd527e5c3a44992d7cf926d5de"
    add("old08_reference/candidate.safetensors", old_candidate)

    manifest = {name: identity(path) for name, path in sorted(members.items())}
    total = sum(item["bytes"] for item in manifest.values())
    assert len(manifest) <= 512 and total < 1024**3
    packet = ROOT / "packet_v1"
    packet.mkdir(mode=0o700, exist_ok=False)
    manifest_bytes = (json.dumps({"schema": "hepta.native-neutral-owner.evidence-members.v1",
        "scientific_source_commit": seal["commit"], "runtime_source_commit": runtime["source_commit"],
        "independent_review_sha256": expected_review, "members": manifest,
        "member_count_without_manifest": len(manifest), "uncompressed_member_bytes": total,
        "new_model_forwards": 0}, indent=2, allow_nan=False) + "\n").encode()
    with (packet / "MANIFEST.json").open("xb") as stream:
        stream.write(manifest_bytes)
        stream.flush()
        os.fsync(stream.fileno())
    print(json.dumps({"phase": "inputs_pinned", "members": len(manifest), "uncompressed_bytes": total}), flush=True)
    archive = packet / "Hepta_Native_Neutral_Owner_20261202.zip"
    with zipfile.ZipFile(archive, "x", compression=zipfile.ZIP_DEFLATED, compresslevel=1) as bundle:
        for name, path in sorted(members.items()):
            bundle.write(path, name)
        bundle.writestr("MANIFEST.json", manifest_bytes)
    with archive.open("rb") as stream:
        os.fsync(stream.fileno())
    with zipfile.ZipFile(archive, "r") as bundle:
        assert len(bundle.namelist()) == len(set(bundle.namelist())) == len(manifest) + 1
        assert set(bundle.namelist()) == set(manifest) | {"MANIFEST.json"}
        assert bundle.read("MANIFEST.json") == manifest_bytes
        for name, pin in manifest.items():
            info = bundle.getinfo(name)
            assert info.file_size == pin["bytes"]
            with bundle.open(name) as stream:
                assert hashlib.file_digest(stream, "sha256").hexdigest() == pin["sha256"], name
    for name, path in members.items():
        assert identity(path) == manifest[name], name
    archive_pin = identity(archive)
    assert archive_pin["bytes"] < 512 * 1024**2
    receipt = {"schema": "hepta.native-neutral-owner.evidence-package.v1",
        "status": "COMPLETE_MEMBER_HASH_READBACK_PASS", "archive": archive_pin,
        "manifest_sha256": hashlib.sha256(manifest_bytes).hexdigest(),
        "members_including_manifest": len(manifest) + 1,
        "uncompressed_member_bytes": total, "all_members_readback_verified": True,
        "all_sources_unchanged_after_pack": True,
        "independent_review_sha256": expected_review, "new_model_forwards": 0,
        "native_handler_calls": 0, "original08_whole128_repeated": False,
        "production_activation": False, "wall_seconds": time.monotonic() - started}
    encoded = (json.dumps(receipt, indent=2, allow_nan=False) + "\n").encode()
    with (packet / "RECEIPT.json").open("xb") as stream:
        stream.write(encoded)
        stream.flush()
        os.fsync(stream.fileno())
    print(json.dumps(receipt), flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--expected-review-sha256", required=True)
    main(parser.parse_args().expected_review_sha256)
