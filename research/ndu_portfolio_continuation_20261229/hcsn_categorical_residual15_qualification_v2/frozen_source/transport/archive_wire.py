"""Complete original ZIP and bounded ASCII wire, produced before this invocation returns."""
import base64
import io
import json
import os
from pathlib import Path
import sys
import zipfile
from actions_io import Failure, bounded_read, exact_path, identity, inventory, pin, put, raw_json, write_bytes
from route_support import ACTUAL, BASE, require

CAPTURE_ROOT = Path("/tmp/ndu-residual15-local-cohort2-launch-ca8ebade3ce1-v1")
ARCHIVE_MAX = 131072
WIRE_MAX = 196608


def capture_contract(run):
    require(run["capture"] == {
        "launch_root": str(CAPTURE_ROOT),
        "archive_name": "RESIDUAL15_COHORT2_COMPLETE_ORIGINALS_V1.zip",
        "archive_max_bytes": ARCHIVE_MAX, "wire_max_bytes": WIRE_MAX,
        "wire_base64_chunk_chars": 4096, "outer_seconds": 90,
        "source_static_bytes": 1048576, "whole_retained_and_wire_bytes": 20971520},
        "EXACT_CAPTURE_CONTRACT")


def archive_originals(run, inner_exit_code, capture_gate):
    capture_contract(run)
    require(CAPTURE_ROOT.is_dir() and not CAPTURE_ROOT.is_symlink(), "HOST_ROOT_PRESENT")
    require(capture_gate["complete_tree_quiescent"] is True, "ARCHIVE_ONLY_AFTER_ECHILD")
    payload, originals = {}, []
    actual_present = ACTUAL.is_dir() and not ACTUAL.is_symlink()
    if inner_exit_code == 0:
        require(actual_present, "SUCCESS_ACTUAL_ROOT_PRESENT")
        for name in ("science/QUALIFICATION.json", "SUPERVISION.json",
                     "TERMINAL_GATE.json", "RESULT_READBACK.json"):
            value = json.loads(bounded_read(exact_path(ACTUAL, name)))
            require(value["passed"] is True, "ORIGINAL_SUCCESS_GATE")
    if actual_present:
        actual_rows, _ = inventory(ACTUAL)
        require(inner_exit_code != 0 or len(actual_rows) >= 42, "NONEMPTY_SUCCESS_ORIGINALS")
    else:
        actual_rows = []
    freeze = json.loads(bounded_read(BASE / "SOURCE_FREEZE_V3.json"))
    static_names = [r["path"] for r in freeze["files"]] + [
        "SOURCE_FREEZE_V3.json", "RUN_V1.json", "LOCAL_INVOCATION_V1.json",
        "BUILD_RECEIPT_V3.json", "EXECUTION_AUTHORIZATION_V1.json"]
    groups = [
        ("actual", ACTUAL, [r["path"] for r in actual_rows]),
        ("host", CAPTURE_ROOT, ["stdout.log", "stderr.log", "CAPTURE_GATE.json"])]
    for prefix, root, names in groups:
        require(len(names) == len(set(names)), "UNIQUE_ORIGINAL_NAMES")
        for name in names:
            path = exact_path(root, name)
            raw = bounded_read(path)
            key = prefix + "/" + name
            require(key not in payload, "UNIQUE_ARCHIVE_NAME")
            payload[key] = raw
            originals.append({"path": key, **pin(raw)})
    actual_host = list(originals)
    actual_bytes = sum(r["bytes"] for r in actual_host)
    static_rows = [{"path": name, **identity(exact_path(BASE, name))} for name in static_names]
    static_bytes = sum(row["bytes"] for row in static_rows)
    require(len(originals) <= 1024 and actual_bytes <= 16777216
            and static_bytes <= 1048576, "ORIGINAL_AND_STATIC_CAPS")
    for row in freeze["files"]:
        require(identity(exact_path(BASE, row["path"])) == {
            "bytes": row["bytes"], "sha256": row["sha256"]}, "FROZEN_STATIC_IDENTITY")
    source_reference = {"complete_source_packet_blob": run["_source_packet_blob"],
                        "files": static_rows,
                        "scope": "Frozen and BUILD bytes in admitted packet; current auth raw is actual/EXECUTION_AUTHORIZATION.json",
                        "current_auth_outside_source_packet": True}
    payload["capture/STATIC_SOURCE_IDENTITIES_V1.json"] = raw_json(source_reference)
    payload["capture/SOURCE_FREEZE_V3.json"] = bounded_read(BASE / "SOURCE_FREEZE_V3.json")
    manifest = {
        "schema": "hepta.residual15.inline-original-manifest.v1", "cohort": 2,
        "prior_observed_scientific_executions": 1,
        "maximum_scientific_executions_all_routes": 2,
        "first_cohort_complete_archive": "LOST_ON_ENVIRONMENT_RESET",
        "inner_launcher_exit_code": inner_exit_code, "actual_root_present": actual_present,
        "complete_tree_quiescent": True, "originals": originals,
        "actual_and_host_files": len(actual_host), "actual_and_host_bytes": actual_bytes,
        "static_files": len(static_names), "static_bytes": static_bytes,
        "complete_static_source_packet_blob": run["_source_packet_blob"],
        "array_deserializations": 0, "new_scientific_calls_by_archive": 0}
    payload["capture/ARCHIVE_MANIFEST_V1.json"] = raw_json(manifest)
    buffer = io.BytesIO()
    failure = Failure()
    archive = zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED, compresslevel=6)
    try:
        for name, raw in sorted(payload.items(), key=lambda pair: Path(pair[0]).parts):
            archive.writestr(name, raw)
    except BaseException as error:
        failure.remember("archive_write", error)
    finally:
        failure.attempt("archive_close", archive.close)
    failure.raise_first()
    raw_archive = buffer.getvalue()
    require(len(raw_archive) <= ARCHIVE_MAX, "INLINE_ARCHIVE_CAP")
    check = zipfile.ZipFile(io.BytesIO(raw_archive), "r")
    try:
        require(check.testzip() is None and set(check.namelist()) == set(payload),
                "ARCHIVE_CRC_AND_NAMES")
        for name, raw in payload.items():
            require(check.read(name) == raw, "ARCHIVE_MEMBER_EXACT_BYTES")
    except BaseException as error:
        failure.remember("archive_readback", error)
    finally:
        failure.attempt("archive_readback_close", check.close)
    failure.raise_first()
    # Read every original again after serialization; no original is regenerated.
    for prefix, root, names in groups:
        for name in names:
            require(bounded_read(exact_path(root, name)) == payload[prefix + "/" + name],
                    "ORIGINAL_UNCHANGED_DURING_ARCHIVE")
    archive_pin = write_bytes(CAPTURE_ROOT, run["capture"]["archive_name"],
                              raw_archive, ARCHIVE_MAX)
    receipt = {
        "schema": "hepta.residual15.inline-archive-receipt.v1", "cohort": 2,
        "request_id": run["request_id"], "run_sha256": run["_admitted_sha256"],
        "inner_launcher_exit_code": inner_exit_code,
        "complete_tree_quiescent": True, "archive": archive_pin,
        "members": len(payload), "member_bytes": sum(map(len, payload.values())),
        "actual_and_host_files": len(actual_host), "actual_and_host_bytes": actual_bytes,
        "static_bytes": static_bytes, "complete_static_source_packet_blob": run["_source_packet_blob"],
        "all_member_crc_and_bytes_verified": True,
        "terminal_authority_still_requires_outer_exit_zero": True}
    receipt_raw = raw_json(receipt)
    receipt_pin = write_bytes(CAPTURE_ROOT, "ARCHIVE_RECEIPT_V1.json", receipt_raw, 65536)
    return raw_archive, receipt_raw, receipt_pin


def emit_archive(raw_archive, receipt_raw, receipt_pin):
    encoded = base64.b64encode(raw_archive).decode("ascii")
    parts = [encoded[i:i + 4096] for i in range(0, len(encoded), 4096)]
    begin = {"schema": "hepta.residual15.archive-wire.v1",
             "archive": pin(raw_archive), "chunks": len(parts),
             "receipt_base64": base64.b64encode(receipt_raw).decode("ascii"),
             "receipt": receipt_pin}
    lines = [b"RESIDUAL15_BEGIN " + raw_json(begin)]
    lines += [("RESIDUAL15_DATA " + str(i) + " " + part + "\n").encode("ascii")
              for i, part in enumerate(parts)]
    lines += [b"RESIDUAL15_END " + raw_json({"archive": pin(raw_archive), "chunks": len(parts)})]
    require(sum(map(len, lines)) <= WIRE_MAX, "INLINE_WIRE_CAP")
    for line in lines:
        view = memoryview(line)
        while view:
            count = os.write(1, view)
            require(count > 0, "WIRE_SHORT_WRITE")
            view = view[count:]
    sys.stdout.flush()
