"""Archive original bytes after ECHILD; orchestration saves the ZIP before yielding."""
import io
import json
from pathlib import Path
import sys
import zipfile
from actions_io import Failure, bounded_read, exact_path, identity, inventory, pin, put, raw_json, write_bytes
from route_support import ACTUAL, BASE, HOST, LIMITS, require

CAPTURE_ROOT = HOST
ARCHIVE_NAME = "MULTIMODAL20_COMPLETE_ORIGINALS_V1.zip"


def capture_contract(run):
    require(run["delivery"] == {
        "archive_name": ARCHIVE_NAME, "archive_max_bytes": 50331648,
        "archive_payload_max_bytes": 41943040, "archive_member_cap": 384,
        "host_stream_cap_each": 4194304, "source_static_cap_bytes": 4194304,
        "complete_archive_before_process_return": True,
        "git_byte_carrier_before_orchestration_return": True,
        "library_delivery_currently_available": False,
        "scientific_retry_after_delivery_failure": False,
        "whole_worker_cap_bytes": 100663296}, "EXACT_DELIVERY_CONTRACT")


def check_archive(raw_archive, payload, ordered):
    failure = Failure()
    archive = zipfile.ZipFile(io.BytesIO(raw_archive), "r")
    try:
        infos = archive.infolist()
        require([r.filename for r in infos] == ordered and len(infos) <= 384,
                "ARCHIVE_EXACT_UNIQUE_ORDER")
        for info in infos:
            original = payload[info.filename]
            require(not info.is_dir() and not info.flag_bits & 1
                and info.file_size == len(original)
                and info.compress_size <= 50331648, "ARCHIVE_DECLARED_MEMBER_BOUNDS")
            stream, offset = None, 0
            member_failure = Failure()
            try:
                stream = archive.open(info, "r")
                while True:
                    chunk = stream.read(min(65536, len(original) + 1 - offset))
                    if not chunk:
                        break
                    require(offset + len(chunk) <= len(original), "ARCHIVE_EXPANSION_BOUND")
                    require(chunk == original[offset:offset + len(chunk)], "ARCHIVE_ORIGINAL_BYTES")
                    offset += len(chunk)
                require(offset == len(original), "ARCHIVE_COMPLETE_MEMBER")
            except BaseException as error:
                member_failure.remember("archive_member_read", error)
            finally:
                if stream is not None:
                    member_failure.attempt("archive_member_close", stream.close)
            member_failure.raise_first()
    except BaseException as error:
        failure.remember("archive_validation", error)
    finally:
        failure.attempt("archive_validation_close", archive.close)
    failure.raise_first()


def archive_originals(run, inner_exit_code, capture_gate):
    capture_contract(run)
    require(CAPTURE_ROOT.is_dir() and not CAPTURE_ROOT.is_symlink(), "HOST_ROOT_PRESENT")
    require(capture_gate["complete_tree_quiescent"] is True, "ARCHIVE_ONLY_AFTER_ECHILD")
    actual_present = ACTUAL.is_dir() and not ACTUAL.is_symlink()
    if inner_exit_code == 0:
        require(actual_present, "SUCCESS_ACTUAL_ROOT_PRESENT")
        for name in ("SUPERVISION.json", "TERMINAL_GATE.json", "RESULT_READBACK.json"):
            value = json.loads(bounded_read(exact_path(ACTUAL, name)))
            require(value["passed"] is True, "ORIGINAL_SUCCESS_GATE")
        summary = json.loads(bounded_read(exact_path(ACTUAL, "science/QUALIFICATION.json")))
        terminal = json.loads(bounded_read(exact_path(ACTUAL, "science/ARTIFACT_MANIFEST.json")))
        require(summary["schema"] == "fixed-law-multimodal-qualification.v1"
                and summary["passed"] is True and summary["candidates"]["attempts"] == 20
                and terminal["passed_before_final_exit"] is True
                and terminal["final_exit_zero_and_outer_readback_required"] is True,
                "ORIGINAL_MULTIMODAL20_SUCCESS_GATE")
    actual_rows, actual_bytes = inventory(ACTUAL) if actual_present else ([], 0)
    require(inner_exit_code != 0 or len(actual_rows) >= 126, "NONEMPTY_SUCCESS_ORIGINALS")
    freeze = json.loads(bounded_read(BASE / "SOURCE_FREEZE_V1.json"))
    static_names = [r["path"] for r in freeze["files"]] + [
        "SOURCE_FREEZE_V1.json", "RUN_V1.json", "H_INVOCATION_V1.json",
        "BUILD_RECEIPT_V1.json", "EXECUTION_AUTHORIZATION_V1.json"]
    require(len(static_names) == len(set(static_names)), "UNIQUE_STATIC_NAMES")
    for row in freeze["files"]:
        require(identity(exact_path(BASE, row["path"])) == {
            "bytes": row["bytes"], "sha256": row["sha256"]}, "STATIC_UNCHANGED")
    groups = [
        ("actual", ACTUAL, [r["path"] for r in actual_rows]),
        ("host", CAPTURE_ROOT, ["stdout.log", "stderr.log", "CAPTURE_GATE.json"]),
        ("source", BASE, static_names)]
    payload, originals = {}, []
    source_bytes = host_bytes = 0
    for prefix, root, names in groups:
        require(len(names) == len(set(names)), "UNIQUE_GROUP_NAMES")
        for name in names:
            limit = LIMITS["science_fsize_bytes"] if prefix == "actual" else 4194304
            raw = bounded_read(exact_path(root, name), limit)
            key = prefix + "/" + name
            require(key not in payload, "UNIQUE_ARCHIVE_NAME")
            payload[key] = raw
            originals.append({"path": key, **pin(raw)})
            if prefix == "source":
                source_bytes += len(raw)
            elif prefix == "host":
                host_bytes += len(raw)
    require(actual_bytes <= LIMITS["actual_bytes"] and len(actual_rows) <= 224
        and source_bytes <= 4194304 and host_bytes <= 8421376, "GROUP_CAPACITY")
    manifest = {
        "schema": "hepta.multimodal20.complete-archive-manifest.v1",
        "request_id": run["request_id"], "run_sha256": run["_admitted_sha256"],
        "complete_static_source_packet_blob": run["_source_packet_blob"],
        "inner_launcher_exit_code": inner_exit_code, "actual_root_present": actual_present,
        "complete_tree_quiescent": True, "originals": originals,
        "actual_files": len(actual_rows), "actual_bytes": actual_bytes,
        "source_files": len(static_names), "source_bytes": source_bytes,
        "host_bytes": host_bytes, "maximum_scientific_executions_all_routes": 1,
        "new_scientific_calls_by_archive": 0, "delivery_still_requires_git_byte_carrier": True}
    payload["capture/ARCHIVE_MANIFEST_V1.json"] = raw_json(manifest)
    member_bytes = sum(map(len, payload.values()))
    require(len(payload) <= 384 and member_bytes <= 41943040, "COMPLETE_ARCHIVE_PAYLOAD_CAP")
    ordered = sorted(payload, key=lambda name: Path(name).parts)
    buffer, failure = io.BytesIO(), Failure()
    archive = zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED, compresslevel=6)
    try:
        for name in ordered:
            archive.writestr(name, payload[name])
    except BaseException as error:
        failure.remember("archive_write", error)
    finally:
        failure.attempt("archive_close", archive.close)
    failure.raise_first()
    raw_archive = buffer.getvalue()
    require(len(raw_archive) <= 50331648, "ZIP_FILE_CAP")
    check_archive(raw_archive, payload, ordered)
    for prefix, root, names in groups:
        for name in names:
            require(bounded_read(exact_path(root, name)) == payload[prefix + "/" + name],
                    "ORIGINAL_UNCHANGED_DURING_ARCHIVE")
    archive_pin = write_bytes(CAPTURE_ROOT, ARCHIVE_NAME, raw_archive, 50331648)
    worker_bytes = actual_bytes + source_bytes + host_bytes + len(raw_archive)
    receipt = {
        "schema": "hepta.multimodal20.complete-archive-receipt.v1",
        "request_id": run["request_id"], "run_sha256": run["_admitted_sha256"],
        "inner_launcher_exit_code": inner_exit_code, "complete_tree_quiescent": True,
        "archive": archive_pin, "absolute_archive_path": str(CAPTURE_ROOT / ARCHIVE_NAME),
        "members": len(payload), "member_bytes": member_bytes,
        "actual_files": len(actual_rows), "actual_bytes": actual_bytes,
        "static_files": len(static_names), "static_bytes": source_bytes,
        "host_bytes": host_bytes, "whole_worker_bytes_before_receipt": worker_bytes,
        "all_member_crc_and_bytes_verified": True,
        "complete_static_source_packet_blob": run["_source_packet_blob"],
        "terminal_authority_requires_outer_exit_zero": True,
        "delivery_authority_requires_git_byte_carrier": True}
    raw_receipt = raw_json(receipt)
    require(worker_bytes + len(raw_receipt) <= 100663296, "WHOLE_WORKER_CAP")
    write_bytes(CAPTURE_ROOT, "ARCHIVE_RECEIPT_V1.json", raw_receipt, 65536)
    return receipt


def emit_receipt(receipt):
    text = raw_json({"event": "MULTIMODAL20_ARCHIVE_READY", "receipt": receipt})
    require(len(text) <= 65536, "TOOL_STDOUT_RECEIPT_CAP")
    sys.stdout.write(text.decode("ascii"))
    sys.stdout.flush()
