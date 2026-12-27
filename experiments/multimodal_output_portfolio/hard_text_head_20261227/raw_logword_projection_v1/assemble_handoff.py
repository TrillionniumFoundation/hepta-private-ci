"""Assemble metadata from the already completed read-only projection.

This does not import the projection or any scientific module.
"""
from pathlib import Path
import hashlib
import json
import struct
import gzip
import io
import tarfile

ROOT = Path(__file__).resolve().parent
REMOTE = "/home/qian-qi/work/ndu-missing-text-raw-law-projection-29c21622-20261227-v1"
JOB = "1a2b600d0d9-d253-3a42e"


def read(name):
    return json.loads((ROOT / name).read_bytes())


def identity(path):
    raw = path.read_bytes()
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def publish(name, value):
    raw = (json.dumps(value, indent=2, ensure_ascii=False, sort_keys=True) + "\n").encode()
    with (ROOT / name).open("xb") as stream:
        stream.write(raw)


def tool_body(name):
    return json.loads(read(name)["content"][0]["text"])


result = read("originals/RESULT.json")
process = read("originals/PROCESS.json")
status = tool_body("ACTUAL_STATUS.tool.json")
logs = tool_body("ACTUAL_LOGS.tool.json")
start = tool_body("rawlaw_v1_start.tool.json")
request = read("OPERATOR_REQUEST.original.json")
assert result["passed"] is True and process["passed"] is True
assert process["error"] is None
assert status["job_id"] == logs["job_id"] == start["job"]["id"] == result["normal_job_id"] == JOB
assert status["state"] == "succeeded" and status["exit_code"] == 0
assert all(status[k] is True for k in ("output_complete", "output_durable", "terminal_publication_confirmed"))
assert not any(status[k] for k in ("automatic_retry", "timed_out", "cancelled"))
assert start["launch"]["ok"] and not start["reused"] and start["job"]["launch_error"] is None
for key in ("args", "cwd", "executable", "host", "idempotency_key"):
    assert start["job"][key] == request[key]
for stream, size in (("stdout", 153), ("stderr", 0)):
    row = logs[stream]
    raw = bytes.fromhex(row["bytes_hex"])
    assert row["offset"] == 0 and row["next_offset"] == row["size"] == len(raw) == size
    assert row["eof"] is True and raw.decode() == row["text"]
    assert status["log_bytes"][stream] == {"seen": size, "stored": size}
    assert status["log_synced"][stream] and not status["log_truncated"][stream]
    assert status["log_errors"][stream] is None
    assert (ROOT / ("NORMAL_" + stream.upper() + ".original")).read_bytes() == raw
assert read("originals/SOURCE_BEFORE.json") == read("originals/SOURCE_AFTER.json") == read("source/SOURCE_MANIFEST.json")["files"]
assert read("originals/INHERITED_SOURCE_BEFORE.json") == read("originals/INHERITED_SOURCE_AFTER.json")
assert len(read("originals/INHERITED_SOURCE_BEFORE.json")) == 16
packet = read("SOURCE_PACKET.json")
for name, text in packet["files"].items():
    assert (ROOT / "source" / name).read_bytes() == text.encode()
for name, desc in read("source/SOURCE_MANIFEST.json")["files"].items():
    assert identity(ROOT / "source" / name) == desc
assert identity(ROOT / "source/SOURCE_MANIFEST.json") == packet["source_manifest"] == result["own_source_manifest"]
checks = read("originals/CHECKS.json")
assert len(checks) == result["checks_passed"] == 333 and all(x["passed"] is True for x in checks)
captures = read("originals/CAPTURE_IDENTITIES.json")
counts = read("originals/DESCRIPTOR_COUNTS.json")
assert len(captures) == len(counts) == result["original_captures_read"] == 169
assert set(captures) == set(counts)
policy = read("originals/POLICY_LOG_WORDS.json")
scalar = read("originals/COMMON_SCALAR_WORDS.json")
assert identity(ROOT / "originals/POLICY_LOG_WORDS.json") == result["policy_file"]
assert identity(ROOT / "originals/COMMON_SCALAR_WORDS.json") == result["scalar_file"]
assert len(policy["rows"]) == result["policy_arrays"] == 22
assert len(scalar["rows"]) == result["common_scalar_locations"] == 20
assert len({json.dumps({k: x[k] for k in ("path", "action", "row")}, sort_keys=True) for x in scalar["rows"]}) == 20
assert all(set(x["original_steps"]) == {"base_dynamic", "shared_dynamic"} for x in scalar["rows"])
assert sum(len(x["original_steps"]) for x in scalar["rows"]) == result["original_scalar_steps"] == 40
for row in policy["rows"]:
    raw = bytes.fromhex(row["raw_le_hex"])
    assert row["shape"] == [2, 3] and row["dtype"] == "<f8" and len(raw) == 48
    assert hashlib.sha256(raw).hexdigest() == row["raw_sha256"]
    words = [w for rr in row["rows"] for w in rr]
    assert b"".join(bytes.fromhex(w["ieee754_le_hex"]) for w in words) == raw
    assert all(struct.unpack("<d", bytes.fromhex(w["ieee754_le_hex"]))[0].hex() == w["f64_hex"] for w in words)
    if row["forced_Emit"]:
        assert [[w["f64_hex"] for w in rr] for rr in row["rows"]] == [["0x0.0p+0", "-inf", "-inf"]] * 2
assert result["original_G_status"] == "FAILED"
assert all(result[k] == 0 for k in ("new_exp_log_tanh_calls", "new_science_calls", "new_target_source_reads"))

verification = {
    "schema": "ndu.raw-law-projection.local-originals-verification.v1",
    "passed": True,
    "normal_job": JOB,
    "normal_complete_durable_bytes": {"stdout": 153, "stderr": 0},
    "projection_checks": 333,
    "retained_capture_identities": 169,
    "policy_arrays": 22,
    "common_scalar_locations": 20,
    "paired_original_scalar_steps": 40,
    "all_local_original_reports_match_remote_descriptors": True,
    "all_policy_raw_words_and_hashes_match": True,
    "original_G_status": "FAILED",
    "new_science_or_targets": 0,
    "interpretation": "This verifies transport and saved-word identities. No exp/log enclosure or new native value is computed here.",
}
publish("LOCAL_ORIGINALS_VERIFICATION.json", verification)

entries = []
for path in sorted(ROOT.rglob("*")):
    if path.is_file():
        relative = path.relative_to(ROOT).as_posix()
        if relative.startswith("scalar_transfer/"):
            role = "pinned scalar transfer tool original"
        elif relative.startswith("originals/"):
            role = "exact remote projection original"
        elif relative.startswith("source/"):
            role = "frozen projection source"
        else:
            role = "source preparation, normal original, or derived local transport metadata"
        entries.append({"relative_path": relative, "role": role, **identity(path)})
publish("PUBLICATION_INDEX.json", {"schema": "ndu.raw-law-projection.publication-index.v1", "entries": entries})
outputs = {}
for path in sorted((ROOT / "originals").iterdir()):
    outputs[path.name] = {"local_path": str(path), "remote_path": REMOTE + "/first_projection_v1/" + path.name, **identity(path)}
handoff = {
    "schema": "ndu.raw-law-projection.complete-handoff.v1",
    "passed": True,
    "normal_job_id": JOB,
    "workspace_local": str(ROOT),
    "workspace_remote": REMOTE,
    "normal": {"host": "rog", "state": "succeeded", "exit_code": 0, "output_complete": True, "output_durable": True, "stdout_bytes": 153, "stderr_bytes": 0, "automatic_retry": False, "timed_out": False, "cancelled": False},
    "fixed_resources": {"work_seconds": 120, "normal_seconds": 180, "cpu_percent": 100, "memory_bytes": 2147483648, "nice": 15},
    "actual_usage": process,
    "source_packet": {"path": str(ROOT / "SOURCE_PACKET.json"), **identity(ROOT / "SOURCE_PACKET.json")},
    "source_manifest": {"path": str(ROOT / "source/SOURCE_MANIFEST.json"), **identity(ROOT / "source/SOURCE_MANIFEST.json")},
    "request": {"path": str(ROOT / "OPERATOR_REQUEST.original.json"), **identity(ROOT / "OPERATOR_REQUEST.original.json")},
    "publication_index": {"path": str(ROOT / "PUBLICATION_INDEX.json"), **identity(ROOT / "PUBLICATION_INDEX.json")},
    "original_projection_outputs": outputs,
    "actual_counts": {"checks": 333, "captures_read": 169, "active_log_arrays": 5, "forced_terminal_log_arrays": 16, "static_log_arrays": 1, "common_scalar_locations": 20, "original_scalar_steps": 40},
    "source_before_after": "Own three payload members and all sixteen inherited source members match their frozen identities before and after the original read-only operation.",
    "original_frame": result["original_frame"],
    "original_group_close": result["original_close"],
    "independent_full_head_audit": result["audit_result"],
    "normal_tool_originals": ["rawlaw_v1_start.tool.json", "ACTUAL_STATUS.tool.json", "ACTUAL_LOGS.tool.json", "NORMAL_STDOUT.original", "NORMAL_STDERR.original"],
    "law_semantics": scalar["semantics"],
    "claims": ["Exact original log-policy F64 words and all original C0 input/returned words are retained with original capture/content identities.", "No exp/log/tanh/sqrt, native solve, model, target-source read, codec, or scoring call was added.", "Original G remains FAILED; this independent projection and its preceding independent complete audit succeeded.", "This operation emitted regular original files; it did not emit a separate remote archive or archive receipt. The publication index is a later derived transport index.", "Real-law normalization and interval conclusions are separate downstream proofs, not IEEE whole-graph certification."],
}
publish("FINAL_HANDOFF.json", handoff)

archive_members = entries + [{"relative_path": "PUBLICATION_INDEX.json", **identity(ROOT / "PUBLICATION_INDEX.json")}, {"relative_path": "FINAL_HANDOFF.json", **identity(ROOT / "FINAL_HANDOFF.json")}]
buffer = io.BytesIO()
with gzip.GzipFile(filename="", mode="wb", fileobj=buffer, mtime=0, compresslevel=9) as gz:
    with tarfile.open(fileobj=gz, mode="w|") as archive:
        for entry in archive_members:
            raw = (ROOT / entry["relative_path"]).read_bytes()
            item = tarfile.TarInfo(entry["relative_path"])
            item.size = len(raw)
            item.mtime = 0
            item.mode = 0o644
            archive.addfile(item, io.BytesIO(raw))
with (ROOT / "COMPACT_HANDOFF.tar.gz").open("xb") as stream:
    stream.write(buffer.getvalue())
with tarfile.open(ROOT / "COMPACT_HANDOFF.tar.gz", "r:gz") as archive:
    assert archive.getnames() == [x["relative_path"] for x in archive_members]
    for entry in archive_members:
        raw = archive.extractfile(entry["relative_path"]).read()
        assert len(raw) == entry["bytes"] and hashlib.sha256(raw).hexdigest() == entry["sha256"]
publish("TRANSPORT_IDENTITY.json", {"schema": "ndu.raw-law-projection.compact-transport.v1", "scope": "A derived compact package of exact original files and local handoff metadata; it does not replace the original remote files.", "archive": {"path": str(ROOT / "COMPACT_HANDOFF.tar.gz"), **identity(ROOT / "COMPACT_HANDOFF.tar.gz")}, "members": len(archive_members), "all_member_bytes_and_sha256_rechecked": True})
print(json.dumps({name: identity(ROOT / name) for name in ("FINAL_HANDOFF.json", "PUBLICATION_INDEX.json", "COMPACT_HANDOFF.tar.gz", "TRANSPORT_IDENTITY.json")}, sort_keys=True))
