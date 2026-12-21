"""Verify the fixed-version API download; re-read preserved owner evidence only."""
from pathlib import Path, PurePosixPath
import base64, hashlib, json, os, subprocess, sys, tarfile, time

context = json.load(sys.stdin)
root = Path("/tmp/hepta-ring-owner-8250-readonly-v1")
root.mkdir(exist_ok=False)
sha = lambda raw: hashlib.sha256(raw).hexdigest()
def write(path, value):
    with path.open("x", encoding="utf-8") as stream:
        json.dump(value, stream, sort_keys=True, indent=2, ensure_ascii=False)
        stream.write("\n")
def pin(path):
    raw = path.read_bytes()
    return {"bytes": len(raw), "sha256": sha(raw)}
def expect(path, wanted):
    assert pin(path) == wanted, str(path)

(root / "VERIFY_DOWNLOADED_ARCHIVE.py").write_text(context["verifier_source"], encoding="utf-8")
index_raw = context["archive_index_raw"].encode("utf-8")
index = json.loads(index_raw)
assert sha(index_raw) == context["archive_index_file_sha256"]
(root / "ARCHIVE_INDEX.json").write_bytes(index_raw)
assert index["archive_bytes"] == 289628
assert index["archive_sha256"] == "68163597634381e2beb89811c4ad021892c12d13e56309a027c049ead5758731"
assert index["source_freeze_sha256"] == "f00230d1bc23b5b8d820e722cc9d8fc5923ca94d275aa31ebec6dcb9d32d1cb8"
chunks = context["chunks"]
assert len(chunks) == 5
version, offset, decoded, chunk_records = chunks[0]["version"], 0, [], []
for i, chunk in enumerate(chunks):
    data = base64.b64decode(chunk["data_base64"], validate=True)
    assert chunk["version"] == version and chunk["offset"] == offset
    assert chunk["size"] == index["archive_bytes"] and chunk["path"] == chunks[0]["path"]
    assert len(data) <= 65536 and sha(data) == chunk["chunk_sha256"]
    offset += len(data)
    assert chunk["next_offset"] == offset
    assert chunk["eof"] == (i == len(chunks) - 1)
    decoded.append(data)
    chunk_records.append({k: v for k, v in chunk.items() if k != "data_base64"})
archive_raw = b"".join(decoded)
assert len(archive_raw) == offset == index["archive_bytes"]
assert sha(archive_raw) == index["archive_sha256"]
archive = root / index["archive"]
archive.write_bytes(archive_raw)
transport = {"schema": "hepta.ring-owner.readonly-download.v1", "chunks": chunk_records,
             "archive_bytes": len(archive_raw), "archive_sha256": sha(archive_raw),
             "fixed_version": version, "scope": "downloaded through h binary_read, then returned as exact base64 chunks to a new ROG verifier process"}
write(root / "DOWNLOAD_TRANSPORT.json", transport)
extracted = root / "extracted"
extracted.mkdir()
with tarfile.open(archive, "r:xz") as tf:
    entries = tf.getmembers()
    assert len(entries) == len({entry.name for entry in entries}) == 171
    assert len(entries) == index["members_including_manifest"]
    raw_members = {}
    for entry in entries:
        pure = PurePosixPath(entry.name)
        assert entry.isfile() and not entry.issym() and not entry.islnk()
        assert not pure.is_absolute() and ".." not in pure.parts and "." not in pure.parts
        assert str(pure) == entry.name and entry.size <= 300000
        raw = tf.extractfile(entry).read()
        assert len(raw) == entry.size
        raw_members[entry.name] = raw
manifest_raw = raw_members["BUNDLE_MANIFEST.json"]
assert sha(manifest_raw) == index["member_manifest_sha256"]
manifest = json.loads(manifest_raw)
assert manifest["payload_members"] == len(manifest["files"]) == 170
assert set(raw_members) == set(manifest["files"]) | {"BUNDLE_MANIFEST.json"}
assert sum(len(raw_members[name]) for name in manifest["files"]) == manifest["total_payload_bytes"] == 2738914
all_pins = dict(manifest["files"])
all_pins["BUNDLE_MANIFEST.json"] = {"bytes": len(manifest_raw), "sha256": sha(manifest_raw)}
for name, raw in raw_members.items():
    assert {"bytes": len(raw), "sha256": sha(raw)} == all_pins[name], name
    path = extracted / name
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("xb") as stream:
        stream.write(raw)
    expect(path, all_pins[name])
source = extracted / "source"
research = Path("research/cell_biomimetic_20261221/continuation_v2")
here = source / research / "ring_delay_owner"
numeric = source / research / "delay_line"
freeze_path = here / "SOURCE_FREEZE.json"
assert sha(freeze_path.read_bytes()) == index["source_freeze_sha256"]
freeze = json.loads(freeze_path.read_bytes())
assert len(freeze["files"]) == 112 and len(freeze["numeric_sources"]) == 12
for name, wanted in freeze["files"].items():
    expect(source / name, wanted)
for name, wanted in freeze["numeric_sources"].items():
    expect(numeric / name, wanted)
assert sha((numeric / "SOURCE_FREEZE.json").read_bytes()) == freeze["numeric_source_freeze_sha256"] == "a2fb307df4e0164ac185d6486c09197b0d294e64027aad39ef08cd04ce012416"
for name, expected in freeze["numeric_receipts"].items():
    assert sha((numeric / "execution_native_v1" / name).read_bytes()) == expected
assert sha((here / "LOCAL_CHECKS.json").read_bytes()) == freeze["local_checks_sha256"]
assert sha((here / "preparation/ORIGINAL_SOURCE_COPY.json").read_bytes()) == freeze["original_source_copy_sha256"]
source_transport_path = extracted / "provenance/SOURCE_TRANSPORT_VALIDATION.json"
assert sha(source_transport_path.read_bytes()) == "42936b3493945a995de2696723340dad09f6158d40234c824290c1b05e9bdb7e"
source_transport = json.loads(source_transport_path.read_bytes())
assert len(source_transport["files"]) == 135
assert set(source_transport["files"]) == {name.removeprefix("source/") for name in all_pins if name.startswith("source/")}
for name, wanted in source_transport["files"].items():
    expect(source / name, wanted)
library = extracted / "native/libcell_ring_delay_q24.so"
expect(library, {"bytes": 33576, "sha256": freeze["library_sha256"]})
assert freeze["library_sha256"] == "aaaf045d53b30fdf1d6f47f9b18aa25899395b5f9c00d6f41d7997b8b57121d0"
terminal = json.loads((extracted / "provenance/TERMINAL_STATUS.json").read_bytes())
assert terminal["job_id"] == "1a299ac598f-d253-4c7e"
assert terminal["state"] == "succeeded" and terminal["exit_code"] == 0
assert terminal["output_complete"] and not terminal["timed_out"] and not terminal["automatic_retry"]
original_check_path = extracted / "run/INDEPENDENT_CHECK.json"
assert sha(original_check_path.read_bytes()) == "69e97c2b65e9974da16e122cc6e80aafa0e0c706d0b0876a8e60fd2ee80cad13"
check_path = root / "SECOND_INDEPENDENT_CHECK.json"
argv = ["/usr/bin/python3", "-B", str(here / "check_owner_evidence.py"),
        "--evidence", str(extracted / "run/evidence"), "--output", str(check_path)]
begin = time.perf_counter_ns()
result = subprocess.run(argv, cwd=source, env={**os.environ, "PYTHONDONTWRITEBYTECODE": "1"},
                        stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=False, timeout=60)
elapsed = time.perf_counter_ns() - begin
(root / "checker.stdout").write_bytes(result.stdout)
(root / "checker.stderr").write_bytes(result.stderr)
run = {"argv": argv, "cwd": str(source), "exit_code": result.returncode,
       "wall_ns": elapsed, "driver_pid": os.getpid(),
       "stdout": pin(root / "checker.stdout"), "stderr": pin(root / "checker.stderr")}
write(root / "SECOND_CHECK_RUN.json", run)
assert result.returncode == 0, result.stderr.decode("utf-8", errors="replace")
assert check_path.read_bytes() == original_check_path.read_bytes()
check = json.loads(check_path.read_bytes())
assert check["committed_macros"] == 19 and check["accepted_macros"] == 15
assert check["committed_native_calls"] == 29 and check["pending_native_calls"] == 1
assert check["preflight_refusals"] == 4 and check["committed_work_units"] == 193
assert check["pending_reserved_work_units"] == 16
after_names = {str(p.relative_to(extracted)) for p in extracted.rglob("*") if p.is_file()}
assert after_names == set(all_pins)
for name, wanted in all_pins.items():
    expect(extracted / name, wanted)
db_pins = {name: all_pins[name] for name in all_pins if ".sqlite" in name}
assert len(db_pins) == 7
validation = {
    "schema": "hepta.ring-owner.downloaded-evidence-validation.v1",
    "status": "PASS_DOWNLOADED_ARCHIVE_AND_READ_ONLY_CHECKER",
    "archive": index["archive"], "archive_bytes": len(archive_raw),
    "archive_sha256": sha(archive_raw), "manifest_sha256": sha(manifest_raw),
    "members_checked": 171, "payload_members": 170, "total_payload_bytes": 2738914,
    "qualification_sources_checked": 112, "original_numeric_files_checked": 12,
    "original_source_and_auxiliary_files_checked": 135,
    "source_freeze_sha256": index["source_freeze_sha256"],
    "source_transport_manifest_sha256": sha(source_transport_path.read_bytes()),
    "library_sha256": freeze["library_sha256"], "second_checker_exit": result.returncode,
    "second_checker_byte_identical_to_original": True,
    "second_checker_sha256": sha(check_path.read_bytes()), "database_files_unchanged": db_pins,
    "all_extracted_members_unchanged": True, "new_files_within_extracted_tree": [],
    "same_host": "rog", "transport_roundtrip_via_fixed_version_api": True,
    "shared_executor_offline": True, "cross_host_recompute": False,
    "native_calls_added": 0, "owner_reexecution": False,
    "scope": "fresh extraction and separate process on ROG, original read-only checker and integer specification only; no owner/native execution, no original database mutation",
    "verifier_source": pin(root / "VERIFY_DOWNLOADED_ARCHIVE.py"),
}
write(root / "ARCHIVE_VALIDATION_SECOND_PROCESS.json", validation)
print(json.dumps({"status": validation["status"], "root": str(root),
                  "archive_sha256": validation["archive_sha256"],
                  "members_checked": 171, "second_checker_exit": result.returncode,
                  "second_checker_sha256": validation["second_checker_sha256"],
                  "native_calls_added": 0, "owner_reexecution": False}, sort_keys=True))
