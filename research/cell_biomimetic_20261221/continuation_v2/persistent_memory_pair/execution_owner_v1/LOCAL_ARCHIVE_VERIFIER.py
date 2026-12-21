"""Verify the downloaded original pair evidence; never run native or CellOwner."""
from pathlib import Path, PurePosixPath
import hashlib
import json
import os
import subprocess
import sys
import tarfile

ROOT = Path(__file__).resolve().parent
PAIR = Path("research/cell_biomimetic_20261221/continuation_v2/persistent_memory_pair")
sha = lambda data: hashlib.sha256(data).hexdigest()


def read(path):
    return json.loads(path.read_bytes())


def write(path, value):
    with path.open("x", encoding="utf8") as stream:
        json.dump(value, stream, sort_keys=True, indent=2, ensure_ascii=False)
        stream.write("\n")


def record(path):
    raw = path.read_bytes()
    return {"bytes": len(raw), "sha256": sha(raw)}


def main():
    index = read(ROOT / "ARCHIVE_INDEX.json")
    transport = read(ROOT / "DOWNLOAD_TRANSPORT.json")
    assert index["archive_sha256"] == "d3cf32345eed810b2c20bb1a4df2f85a60bfda221897f2d9aae5c86a2d7c8b50"
    assert len(transport) == 74 and len(index["parts"]) == 10
    archive = ROOT / index["archive"]
    with archive.open("xb") as whole:
        for i, part in enumerate(index["parts"]):
            chunks = sorted((entry for entry in transport if entry["i"] == i), key=lambda entry: entry["offset"])
            assert len({entry["version"] for entry in chunks}) == 1
            raw = bytearray()
            for entry in chunks:
                assert entry["offset"] == len(raw) and entry["size"] == part["bytes"]
                path = ROOT / "parts" / f"part{i:03d}.chunk{entry['offset']:06d}"
                data = path.read_bytes()
                assert sha(data) == entry["chunk_sha256"]
                assert entry["next_offset"] == entry["offset"] + len(data)
                assert entry["eof"] == (entry["next_offset"] == part["bytes"])
                raw.extend(data)
            assert len(raw) == part["bytes"] <= 480000 and sha(raw) == part["sha256"]
            with (ROOT / "parts" / part["file"]).open("xb") as output:
                output.write(raw)
            whole.write(raw)
    assert record(archive) == {"bytes": index["archive_bytes"], "sha256": index["archive_sha256"]}
    extracted = ROOT / "extracted"
    extracted.mkdir(exist_ok=False)
    with tarfile.open(archive, "r:xz") as bundle:
        members = bundle.getmembers()
        names = [member.name for member in members]
        assert len(names) == len(set(names)) == index["members_including_manifest"] == 262
        for member in members:
            name = PurePosixPath(member.name)
            assert member.isfile() and not name.is_absolute() and ".." not in name.parts
            assert str(name) == member.name and member.size >= 0
        manifest_raw = bundle.extractfile("BUNDLE_MANIFEST.json").read()
        assert sha(manifest_raw) == index["member_manifest_sha256"]
        manifest = json.loads(manifest_raw)
        expected = dict(manifest["files"])
        assert len(expected) == manifest["payload_members"] == 261
        assert sum(entry["bytes"] for entry in expected.values()) == manifest["total_payload_bytes"]
        expected["BUNDLE_MANIFEST.json"] = {"bytes": len(manifest_raw), "sha256": sha(manifest_raw)}
        assert set(expected) == set(names)
        for member in members:
            raw = bundle.extractfile(member).read()
            assert {"bytes": len(raw), "sha256": sha(raw)} == expected[member.name]
            path = extracted / member.name
            path.parent.mkdir(exist_ok=True, parents=True)
            with path.open("xb") as output:
                output.write(raw)

    source = extracted / "source"
    freeze_path = source / PAIR / "SOURCE_FREEZE.json"
    assert sha(freeze_path.read_bytes()) == index["source_freeze_sha256"]
    freeze = read(freeze_path)
    assert len(freeze["files"]) == 112 and len(freeze["numeric_sources"]) == 9
    for name, item in freeze["files"].items():
        assert record(source / name) == item, name
    for name, digest in freeze["numeric_sources"].items():
        assert sha((source / PAIR.parent / "persistent_memory" / name).read_bytes()) == digest, name
    transported = read(extracted / "provenance/SOURCE_TRANSPORT_VALIDATION.json")["files"]
    assert len(transported) == 124
    assert {str(path.relative_to(source)) for path in source.rglob("*") if path.is_file()} == set(transported)
    for name, item in transported.items():
        assert record(source / name) == item, name
    assert sha((extracted / "native/libcell_persistent_register_q24.so").read_bytes()) == freeze["library_sha256"]
    evidence = extracted / "run/evidence"
    pin_path = evidence / "FAIR_INPUT_PIN.json"
    assert sha(pin_path.read_bytes()) == index["fair_input_pin_sha256"]
    pin = read(pin_path)
    assert len(pin["files"]) == 40
    for name, item in pin["files"].items():
        assert record(extracted / "fair_inputs" / name) == item, name

    # These files stay immutable; the new checker output lives outside the bundle.
    databases_before = {path.name: record(path) for path in evidence.glob("*.sqlite")}
    command = [sys.executable, str(source / PAIR / "check_owner_evidence.py"),
               "--evidence", str(evidence), "--fair-inputs", str(extracted / "fair_inputs"),
               "--output", str(ROOT / "LOCAL_INDEPENDENT_CHECK.json")]
    run = subprocess.run(command, env={**os.environ, "PYTHONDONTWRITEBYTECODE": "1"},
                         capture_output=True, check=False)
    (ROOT / "LOCAL_CHECKER.stdout").write_bytes(run.stdout)
    (ROOT / "LOCAL_CHECKER.stderr").write_bytes(run.stderr)
    write(ROOT / "LOCAL_CHECKER_RUN.json", {"argv": command, "exit_code": run.returncode,
          "stdout_sha256": sha(run.stdout), "stderr_sha256": sha(run.stderr),
          "scope": "original verified read-only checker in a fresh local process; no native/owner execution"})
    assert run.returncode == 0, run.stderr.decode()
    assert (ROOT / "LOCAL_INDEPENDENT_CHECK.json").read_bytes() == (extracted / "run/INDEPENDENT_CHECK.json").read_bytes()
    assert {path.name: record(path) for path in evidence.glob("*.sqlite")} == databases_before
    for name, item in expected.items():
        assert record(extracted / name) == item, name

    current = Path("/workspace/scratch/82501886f443/seven-research")
    changed = [name for name, item in freeze["files"].items()
               if not (current / name).is_file() or record(current / name) != item]
    report = dict(status="PASS_DOWNLOADED_ARCHIVE_AND_READ_ONLY_CHECKER",
                  archive_bytes=index["archive_bytes"], archive_sha256=index["archive_sha256"],
                  parts_verified=10, version_pinned_chunks=74, members_verified=262,
                  qualification_sources_verified=112, numeric_sources_verified=9,
                  original_source_transport_members_verified=124, scientific_input_files_verified=40,
                  source_freeze_sha256=index["source_freeze_sha256"], fair_input_pin_sha256=index["fair_input_pin_sha256"],
                  source_manifest_sha256=sha((evidence / "SOURCE_MANIFEST.json").read_bytes()),
                  library_sha256=freeze["library_sha256"], databases_unchanged=databases_before,
                  current_workspace_qualification_sources_matching=112-len(changed),
                  current_workspace_qualification_sources_changed=changed,
                  independent_checker_exit_code=run.returncode,
                  independent_checker_output_sha256=sha((ROOT / "LOCAL_INDEPENDENT_CHECK.json").read_bytes()),
                  independent_checker_output_byte_equal_original=True,
                  verifier_sha256=sha(Path(__file__).read_bytes()),
                  native_calls_added=0, owner_reexecution=False,
                  scope="all downloaded bytes and original saved SQLite evidence, verified in a fresh process; no fit, native execution or production claim")
    write(ROOT / "ARCHIVE_VALIDATION_LOCAL.json", report)
    print(json.dumps(report, sort_keys=True))


if __name__ == "__main__":
    main()
