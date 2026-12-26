"""Read-only admission of an actual complete offline26 run.

Reads fixed artifacts plus a root-bound normal-tool control transcript.
No qualification function or provider entry is executed.
"""
from __future__ import annotations
import importlib.util
import io
import json
from pathlib import Path
import re
import sys
import zipfile
from release_common import canonical, digest, parse, regular, relative

MAX_ARCHIVE = 4194304
EXPECTED_SOURCE = "03c0e44789470d493c7fe302f9bb62d76337087ca7139f9ef7a747dfb2062786"
EXPECTED_OUTER = "2472e701cf149090cf684cd57362368959e28ccbf88a4d34aef122812fb49fed"


def tool_payload(original):
    if type(original) is not dict or original.get("isError") is True:
        raise ValueError("Successful original normal tool result required")
    content = original.get("content")
    if type(content) is not list or len(content) != 1 or content[0].get("type") != "text":
        raise ValueError("One complete original tool text required")
    return parse(content[0]["text"].encode())


def check_stream(stream, expected):
    if (type(stream) is not dict or stream.get("eof") is not True
            or stream.get("offset") != 0 or stream.get("next_offset") != len(expected)
            or stream.get("size") != len(expected)
            or stream.get("text", "").encode() != expected
            or stream.get("bytes_hex") != expected.hex()):
        raise ValueError("Complete original normal stream required")


def admit(parents, controls_path, controls_sha256):
    q = parents["source_qualification"]
    original_source, original_output = Path(q["source_path"]), Path(q["output_path"])
    snapshot = q["evidence_snapshot"]
    source, output = Path(snapshot["source_path"]), Path(snapshot["output_path"])
    if snapshot["schema"] != "cloud-readiness-release.private-evidence-snapshot.v1":
        raise ValueError("Exact private evidence snapshot required")
    if q["manifest_sha256"] != EXPECTED_SOURCE:
        raise ValueError("Fixed v3 source required")
    # Root records actual raw CallToolResults without normalizing u64 identities.
    control_raw = regular(Path(controls_path), controls_sha256)
    controls = parse(control_raw)
    if (controls.get("schema") != "cloud-readiness-offline26.normal-controls.v1"
            or controls.get("source_manifest_sha256") != EXPECTED_SOURCE
            or not re.fullmatch(r"[0-9a-f]{40}", str(controls.get("source_commit")))):
        raise ValueError("Actual root-bound qualification controls required")
    request = controls["request"]
    command = ["-I", "-S", "-B", str(original_source/"executor/execute_offline_once.py"),
               "--source", str(original_source), "--publication", q["publication_path"],
               "--output", str(original_output)]
    if (request.get("host") != "rog" or request.get("executable") != "/usr/bin/python3.14"
            or request.get("args") != command or request.get("cwd") != str(original_source.parent)
            or request.get("idempotency_key") != q["normal_key"]
            or request.get("timeout_seconds") != 90
            or request.get("memory_max_bytes") != 268435456
            or request.get("cpu_quota_percent") != 100 or request.get("nice") != 15):
        raise ValueError("Original fixed normal request required")
    start, status, logs = (tool_payload(controls[k]) for k in ("start", "status", "logs"))
    job = start["job"]
    if (job.get("host") != "rog" or job.get("executable") != request["executable"]
            or job.get("args") != command or job.get("cwd") != request["cwd"]
            or job.get("idempotency_key") != q["normal_key"]
            or start.get("launch", {}).get("ok") is not True
            or job.get("id") != controls.get("job_id")):
        raise ValueError("Original admitted normal job identity required")
    if (status.get("job_id") != job["id"] or status.get("state") != "succeeded"
            or type(status.get("exit_code")) is not int or status["exit_code"] != 0
            or status.get("timed_out") is not False or status.get("cancelled") is not False
            or status.get("output_complete") is not True or status.get("output_durable") is not True
            or any(status.get("log_truncated", {}).get(k) is not False for k in ("stdout", "stderr"))
            or any(status.get("log_errors", {}).get(k) is not None for k in ("stdout", "stderr"))):
        raise ValueError("Real normal terminal success required")
    if logs.get("job_id") != job["id"]:
        raise ValueError("Same original log job")
    receipt_path = output.parent/(output.name+".receipt.json")
    receipt_raw = regular(receipt_path, snapshot["receipt_sha256"])
    receipt = parse(receipt_raw)
    printed = (json.dumps(receipt, sort_keys=True) + "\n").encode()
    check_stream(logs["stdout"], printed)
    check_stream(logs["stderr"], b"")
    for stream, expected in (("stdout", len(printed)), ("stderr", 0)):
        counts = status.get("log_bytes", {}).get(stream, {})
        if counts.get("seen") != expected or counts.get("stored") != expected:
            raise ValueError("Terminal and readback byte counts differ")
    if receipt.get("schema") != "cloud-readiness-offline26.complete-receipt.v3" or receipt.get("passed") is not True or receipt.get("retry_attempts") != 0:
        raise ValueError("Actual successful first v3 receipt required")
    archive = receipt["archive"]
    expected_zip = output.parent/(output.name+".original.zip")
    original_zip = original_output.parent/(original_output.name+".original.zip")
    if (archive.get("path") != str(original_zip)
            or archive.get("sha256") != snapshot["archive_sha256"]
            or archive.get("all_members_sha_crc_verified") is not True):
        raise ValueError("Original complete archive identity")
    archive_raw = regular(expected_zip, archive["sha256"], MAX_ARCHIVE)
    if len(archive_raw) != archive["bytes"]:
        raise ValueError("Original archive bytes")
    mf_raw = regular(output/"FILE_MANIFEST.json", archive["file_manifest_sha256"])
    manifest = parse(mf_raw)
    if manifest.get("schema") != "cloud-readiness-offline26.original-files.v3":
        raise ValueError("Qualification file manifest schema")
    rows = manifest["files"]
    expected = {relative(r["path"]): r for r in rows}
    if len(expected) != len(rows) or not 1 <= len(expected) <= 159:
        raise ValueError("Unique bounded original output files")
    originals = {}
    for name, row in expected.items():
        raw = regular(output/name, row["sha256"])
        if len(raw) != row["bytes"]:
            raise ValueError("Original member byte count")
        originals[name] = raw
    originals["FILE_MANIFEST.json"] = mf_raw
    if {p.relative_to(output).as_posix() for p in output.rglob("*") if p.is_file()} != set(originals):
        raise ValueError("Exact complete qualification output")
    with zipfile.ZipFile(io.BytesIO(archive_raw)) as bundle:
        if len(bundle.namelist()) != archive["members"] or set(bundle.namelist()) != set(originals):
            raise ValueError("Archive complete member set")
        if sum(i.file_size for i in bundle.infolist()) > 4*1024*1024 or bundle.testzip() is not None:
            raise ValueError("Bounded original archive CRC")
        for name, raw in originals.items():
            if bundle.read(name) != raw:
                raise ValueError("Original archive/file equality")
    # Reuse the exact reviewed source-admission and saved-return validator.
    path = source/"executor/execute_offline_once.py"
    regular(path, EXPECTED_OUTER)
    spec = importlib.util.spec_from_file_location("retained_cloud26_v3_outer", path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    source_bytes, publication, publication_raw = module.source_admission(source, Path(snapshot["publication_path"]))
    if publication["commit"] != controls["source_commit"]:
        raise ValueError("Actual source commit differs from normal controls")
    if originals.get("PUBLICATION.original.json") != publication_raw:
        raise ValueError("Original qualification publication bytes")
    for name, raw in source_bytes.items():
        if originals.get("source_snapshot/"+name) != raw:
            raise ValueError("Every qualified source byte preserved")
    process = parse(originals["PROCESS.json"])
    validation = module.validate(output, process)
    if parse(originals["VALIDATION.json"]) != validation:
        raise ValueError("Saved-return validation mismatch")
    summary = parse(originals["OUTER_RESULT.json"])
    if (summary.get("schema") != "cloud-readiness-offline26.outer-result.v3"
            or summary.get("passed") is not True or summary.get("error") is not None
            or summary.get("process") != process or summary.get("validation") != validation):
        raise ValueError("Actual outer result required")
    for key in ("installed_mutations","official_readiness_calls","new_network_calls","models_executed"):
        if type(summary.get(key)) is not int or summary[key] != 0:
            raise ValueError("Qualification scope counter")
    result = parse(originals["child/RESULT.json"])
    if result["source_sha256"] != {k:v["sha256"] for k,v in parents["overlays"].items()}:
        raise ValueError("Four exact qualified overlays required")
    return {"schema":"cloud-readiness-release.qualification-admission.v1","passed":True,
            "controls_sha256":digest(control_raw),"job_id":job["id"],
            "source_commit":publication["commit"],"source_manifest_sha256":EXPECTED_SOURCE,
            "receipt_sha256":digest(receipt_raw),"archive":archive,
            "validation":validation,"new_qualifications_executed":0,
            "read_scope":"all fixed original outputs/source and full archive; original normal tool transcript"}
