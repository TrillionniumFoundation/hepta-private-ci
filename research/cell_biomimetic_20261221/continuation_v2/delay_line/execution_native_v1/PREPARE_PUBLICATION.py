"""Prepare canonical publication payload from one retained native run; no native calls."""
import gzip
import hashlib
import io
import json
from pathlib import Path, PurePosixPath
import struct
import sys
import tarfile

ROOT = Path("/home/qian-qi/hepta-cell-8250-delay-v1")
BASE = "research/cell_biomimetic_20261221/continuation_v2/delay_line"
FREEZE_SHA = "a2fb307df4e0164ac185d6486c09197b0d294e64027aad39ef08cd04ce012416"
ARCHIVE_SHA = "9c59a43078ece3c8460050ad2029735fdceb9f2361befaeabae2fa095e7d6790"
JOB = "1a2995d45f4-d253-458f"

def require(condition, message):
    if not condition:
        raise ValueError(message)

def sha(raw):
    return hashlib.sha256(raw).hexdigest()

def write_raw(path, raw):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("xb") as stream:
        stream.write(raw)

def write_json(path, value):
    write_raw(path, (json.dumps(value, sort_keys=True, indent=2, allow_nan=False) + "\n").encode())

def main():
    require(len(sys.argv) == 2, "one metadata file")
    metadata_raw = Path(sys.argv[1]).read_bytes()
    metadata = json.loads(metadata_raw)
    catalog_raw = (ROOT / "ARCHIVE_CATALOG.json").read_bytes()
    catalog = json.loads(catalog_raw)
    blocks, offset = [], 0
    for part in catalog["parts"]:
        path = Path(part["path"])
        require(path.parent == ROOT and part["offset"] == offset, "fixed part path/order")
        raw = path.read_bytes()
        require(len(raw) == part["bytes"] and len(raw) < 500 * 1024 and sha(raw) == part["sha256"], "archive part")
        offset += len(raw)
        blocks.append(raw)
    archive_raw = b"".join(blocks)
    require(len(archive_raw) == catalog["archive_bytes"] == 986440
            and sha(archive_raw) == catalog["archive_sha256"] == ARCHIVE_SHA
            and (ROOT / "EVIDENCE.tar.xz").read_bytes() == archive_raw, "original whole archive and parts")
    payloads = {}
    with tarfile.open(fileobj=io.BytesIO(archive_raw), mode="r:xz") as tar:
        for member in tar:
            path = PurePosixPath(member.name)
            require(member.isfile() and not path.is_absolute() and str(path) == member.name
                    and "\\" not in member.name and all(p not in ("", ".", "..") for p in path.parts)
                    and member.name not in payloads, "canonical regular unique member")
            payloads[member.name] = tar.extractfile(member).read()
    require(sha(payloads["ARTIFACT_MANIFEST.json"]) == catalog["manifest_sha256"], "manifest identity")
    manifest = json.loads(payloads["ARTIFACT_MANIFEST.json"])
    require(set(payloads) == set(manifest["files"]) | {"ARTIFACT_MANIFEST.json"}, "complete archive members")
    for name, pin in manifest["files"].items():
        require(len(payloads[name]) == pin["bytes"] and sha(payloads[name]) == pin["sha256"], "payload " + name)
    require(len(payloads) == 312 and len(manifest["files"]) == 311, "archive member counts")
    frozen_raw = payloads["source/SOURCE_FREEZE.json"]
    require(sha(frozen_raw) == FREEZE_SHA, "original source freeze")
    frozen = json.loads(frozen_raw)
    source_names = list(frozen["files"]) + ["SOURCE_FREEZE.json"]
    require(len(source_names) == 13 and set(source_names) == {p.name for p in (ROOT / "source").iterdir()}, "retained source set")
    for name in source_names:
        raw = payloads["source/" + name]
        require((ROOT / "source" / name).read_bytes() == raw, "retained source unchanged " + name)
        if name in frozen["files"]:
            pin = frozen["files"][name]
            require(len(raw) == pin["bytes"] and sha(raw) == pin["sha256"], "frozen source entry")
    for name in frozen["build_input_names"]:
        require(payloads["build/source_snapshot/" + name] == payloads["source/" + name], "as-built source bytes")
    execution = json.loads(payloads["EXECUTION.json"])
    built = json.loads(payloads["build/BUILD_RESULT.json"])
    qualified = json.loads(payloads["qualification/QUALIFICATION.json"])
    require(execution["status"] == built["status"] == qualified["status"] == "PASS", "retained execution results")
    require([record["label"] for record in execution["commands"]] == ["build", "qualification"]
            and all(record["returncode"] == 0 for record in execution["commands"])
            and execution["native_tests_repeated"] is False, "one recorded native qualification")
    require(built["generated_sha256"] == sha(payloads["source/cell_ring_delay_q24.hepta"]), "compiled generated source")
    require(built["library_sha256"] == sha(payloads["build/libcell_ring_delay_q24.so"])
            and built["object_sha256"] == sha(payloads["build/cell_ring_delay_q24.o"]), "actual native library and object")
    recovery = json.loads(payloads["provenance/RECOVERY_BUILD_RESULT.json"])
    previous = json.loads(payloads["provenance/PREDECESSOR_BUILD_INPUT.json"])
    require(recovery["source_manifest"] == previous["compiler_source_export_manifest"], "compiler export manifest")
    for name, pin in recovery["source_manifest"].items():
        require(sha(payloads["provenance/compiler_source/" + name]) == pin, "compiler source " + name)
    require(len(payloads["provenance/B3.image.bin"]) == 679927
            and sha(payloads["provenance/B3.image.bin"]) == built["compiler_sha256"], "original fixed B3 image")
    trace_raw = payloads["qualification/NATIVE_TRACE.jsonl.gz"]
    require(sha(trace_raw) == qualified["native_trace_sha256"], "original native trace identity")
    calls, rejections, native_ns, pending = 0, 0, 0, None
    with gzip.open(io.BytesIO(trace_raw), "rt", encoding="utf-8") as stream:
        for line in stream:
            item = json.loads(line)
            if item["phase"] == "before":
                require(pending is None and item["call"] == calls + 1, "before trace ordering")
                pending = item
                continue
            require(item["phase"] == "after" and pending is not None
                    and item["call"] == pending["call"] and item["label"] == pending["label"], "after trace binding")
            require(item["status"] == pending["expected_status"] and item["output"] == pending["expected_output"]
                    and item["guards"] is True and item["inputs_unchanged"] is True, "recorded full-frame parity")
            if item["status"] >= 0xFFFFFFFC:
                require(item["output"] == pending["output"], "recorded entire-output rejection")
                rejections += 1
            else:
                require(item["status"] == len(bytes.fromhex(pending["output"])), "successful whole frame size")
            require(type(item["native_ns"]) is int and item["native_ns"] >= 0, "native duration")
            native_ns += item["native_ns"]
            calls += 1
            pending = None
    require(pending is None and calls == qualified["native_calls"] == 2185
            and rejections == qualified["zero_write_rejections"] == 98
            and native_ns == qualified["native_ns"] and qualified["boundary_cases"] == 97, "complete actual trace totals")
    for trajectory in qualified["trajectories"]:
        capacity = trajectory["capacity"]
        checkpoint = payloads[f"qualification/FINAL_CAPACITY_{capacity}.bin"]
        require(sha(checkpoint) == trajectory["final_checkpoint_sha256"], "final checkpoint bytes")
        _, cap, generation, epoch, revision, sequence, head, count = struct.unpack_from("<8Q", checkpoint)
        require((cap, generation, epoch, revision, sequence, head, count)
                == (capacity, 7, 2, 515, 515, 129 % capacity, capacity), "finite final metadata")
    validation = dict(schema="hepta.ring-delay-q24.retained-archive-revalidation.v1", status="PASS",
                      validation_location="rog", original_native_job=JOB, new_native_calls=0,
                      archive_sha256=ARCHIVE_SHA, archive_bytes=len(archive_raw), parts=len(blocks),
                      members=len(payloads), verified_payload_files=len(manifest["files"]),
                      source_files_unchanged=13, compiler_source_files=len(recovery["source_manifest"]),
                      recorded_native_calls=calls, recorded_zero_write_rejections=rejections,
                      raw_native_trace_records=2*calls, library_sha256=built["library_sha256"],
                      object_sha256=built["object_sha256"], source_freeze_sha256=FREEZE_SHA,
                      source_file_of_this_check=str(Path(__file__)), check_script_sha256=sha(Path(__file__).read_bytes()),
                      reason="Fresh read-only verification of the same completed ROG archive after the local executor went offline; not a new native run.")
    payload_root = ROOT / "publication_payload"
    payload_root.mkdir(exist_ok=False)
    source_target = payload_root / BASE
    evidence = source_target / "execution_native_v1"
    evidence.mkdir(parents=True)
    for name in source_names:
        write_raw(source_target / name, payloads["source/" + name])
    for part, raw in zip(catalog["parts"], blocks, strict=True):
        write_raw(evidence / Path(part["path"]).name, raw)
    for target, archived in {
        "EXECUTION.json":"EXECUTION.json", "BUILD_RESULT.json":"build/BUILD_RESULT.json",
        "QUALIFICATION.json":"qualification/QUALIFICATION.json", "BUILD_INPUT.json":"build/BUILD_INPUT.json",
        "PROVENANCE.json":"PROVENANCE.json", "SOURCE_TRANSPORT.json":"SOURCE_TRANSPORT.json",
        "RUN_DELAY_V1.py":"RUN_DELAY_V1.py", "LINK_COMMAND.json":"build/LINK_COMMAND.json",
        "build.stdout":"build.stdout", "build.stderr":"build.stderr",
        "qualification.stdout":"qualification.stdout", "qualification.stderr":"qualification.stderr",
        "RECOVERY_BUILD_RESULT.json":"provenance/RECOVERY_BUILD_RESULT.json",
        "PREDECESSOR_BUILD_INPUT.json":"provenance/PREDECESSOR_BUILD_INPUT.json"
    }.items():
        write_raw(evidence / target, payloads[archived])
    write_raw(evidence / "ARCHIVE_CATALOG.json", catalog_raw)
    write_raw(evidence / "ARTIFACT_MANIFEST.json", payloads["ARTIFACT_MANIFEST.json"])
    write_raw(evidence / "PREPARE_PUBLICATION.py", Path(__file__).read_bytes())
    write_json(evidence / "ARCHIVE_VALIDATION.json", validation)
    write_json(evidence / "RUNTIME_JOB.json", metadata["runtime_job"])
    write_json(evidence / "DOWNLOAD_RECEIPTS.json", metadata["download_receipts"])
    write_json(evidence / "LOCAL_TRANSPORT_INCIDENT.json", metadata["incident"])
    write_raw(evidence / "EVIDENCE.tar.xz.part001.incomplete_enospc", b"")
    write_raw(evidence / "README_ZH.md", metadata["readme"].encode())
    entries = {}
    for path in sorted(payload_root.rglob("*")):
        require(not path.is_symlink(), "publication link")
        if path.is_file():
            raw = path.read_bytes()
            require(len(raw) < 500 * 1024, "single publication blob size")
            entries[str(path.relative_to(payload_root))] = dict(bytes=len(raw), sha256=sha(raw))
    publication = dict(schema="hepta.ring-delay-q24.publication-payload.v1", status="READY_FOR_ROOT",
                       payload_root=str(payload_root), original_native_job=JOB, new_native_calls=0,
                       source_freeze_sha256=FREEZE_SHA, archive_sha256=ARCHIVE_SHA,
                       metadata_sha256=sha(metadata_raw), files=entries)
    write_json(ROOT / "DELAY_PUBLICATION_MANIFEST.json", publication)
    for name, pin in entries.items():
        raw = (payload_root / name).read_bytes()
        require(len(raw) == pin["bytes"] and sha(raw) == pin["sha256"], "publication readback " + name)
    print(json.dumps(dict(status="READY_FOR_ROOT", payload_root=str(payload_root), files=len(entries),
                         total_bytes=sum(pin["bytes"] for pin in entries.values()),
                         manifest_path=str(ROOT / "DELAY_PUBLICATION_MANIFEST.json"),
                         manifest_sha256=sha((ROOT / "DELAY_PUBLICATION_MANIFEST.json").read_bytes()),
                         archive_sha256=ARCHIVE_SHA, native_calls=0, original_native_calls=calls), sort_keys=True))

if __name__ == "__main__":
    main()
