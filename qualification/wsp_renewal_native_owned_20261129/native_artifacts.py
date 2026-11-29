"""Bounded complete private evidence, after the frozen probe has stopped."""
import hashlib
import io
import json
from pathlib import Path, PurePosixPath
import os
import zipfile

CAP = 32 << 20

def digest(raw):
    return hashlib.sha256(raw).hexdigest()

def read(path):
    path = Path(path)
    if path.is_symlink():
        raise ValueError("artifact symlink")
    with path.open("rb") as stream:
        raw = stream.read(CAP + 1)
    if len(raw) > CAP:
        raise ValueError("artifact cap")
    return raw

def save(path, value):
    path = Path(path)
    raw = (json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False)+"\n").encode()
    if len(raw) > CAP:
        raise ValueError("artifact cap")
    with path.open("xb") as stream:
        stream.write(raw); stream.flush(); os.fsync(stream.fileno())
    fd = os.open(path.parent, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)
    return {"bytes": len(raw), "sha256": digest(raw)}

def verify(root, summary, budget):
    root = Path(root)
    raw = {}
    for name, pin in summary["artifacts"].items():
        budget()
        path = root/name if name == "RESULTS.zip" else root/"attempt"/name
        raw[name] = read(path)
        if len(raw[name]) != pin["bytes"] or digest(raw[name]) != pin["sha256"]:
            raise ValueError("outer artifact identity")
    with zipfile.ZipFile(io.BytesIO(raw["RESULTS.zip"])) as archive:
        infos = archive.infolist()
        if len(infos) > 128 or len(set(i.filename for i in infos)) != len(infos):
            raise ValueError("archive count/duplicates")
        if any(i.is_dir() or i.flag_bits & 1 or i.file_size > CAP for i in infos):
            raise ValueError("archive member kind/cap")
        if sum(i.file_size for i in infos) > 64 << 20:
            raise ValueError("archive total cap")
        manifest = json.loads(archive.read("ARTIFACT_MEMBERS.json"))
        if [i.filename for i in infos] != [r["path"] for r in manifest]+["ARTIFACT_MEMBERS.json"]:
            raise ValueError("archive complete membership")
        for row in manifest:
            budget()
            path = PurePosixPath(row["path"])
            if path.is_absolute() or ".." in path.parts or row["bytes"] > CAP:
                raise ValueError("archive member path/cap")
            with archive.open(row["path"]) as stream:
                member = stream.read(CAP+1)
            if len(member) != row["bytes"] or digest(member) != row["sha256"]:
                raise ValueError("archive member identity")
            if row["path"] in raw and member != raw[row["path"]]:
                raise ValueError("inner/outer bytes")
    budget()
    return {"members": len(infos), "all_members_verified": True,
            "receipt_ledger_result_byte_identical": True}

def package(root, result, protocol_sha, budget):
    root, members = Path(root), []
    attempt = root/"attempt"
    if result.get("cleanup_certain") is not True:
        raise ValueError("no packaging with uncertain native writers")
    if len(result["records"]) != result["native_child_launch_attempts"] or any(
            row["process"].get("child_reaped") is not True or row["process"].get("cleanup_certain") is not True
            for row in result["records"]):
        raise ValueError("native child cleanup not fully accounted")
    raw = read(attempt/"RESULT.json")
    result_pin = {"bytes": len(raw), "sha256": digest(raw)}
    ledger = [{"fit": row["fit"], "process": row["process"],
               "status": row.get("status", "FAILED_DURING_COMPARISON"), "status_was_present": "status" in row}
              for row in result["records"]]
    ledger_pin = save(attempt/"ATTEMPT_LEDGER.json", {"records": ledger,
        "native_launch_attempts": result["native_child_launch_attempts"],
        "original_result_error": result.get("error"), "no_retry": True})
    receipt_pin = save(attempt/"JOB_RECEIPT.json", {
        "native_protocol_sha256": protocol_sha, "original_result": result_pin,
        "attempt_ledger": ledger_pin, "complete_diagnostic": result["complete"],
        "numeric_all_pass": result["all_pass"], "cleanup_certain": result["cleanup_certain"],
        "actual_python_work": result["actual_python_work"], "new_worlds": 0,
        "neural_gradients": 0, "candidate_edits": 0, "production_promotions": 0})
    paths = sorted(attempt.rglob("*"))
    if any(p.is_symlink() for p in paths):
        raise ValueError("archive symlink")
    paths = [p for p in paths if p.is_file()]
    if len(paths) >= 128:
        raise ValueError("archive member count")
    total = 0
    with zipfile.ZipFile(root/"RESULTS.zip", "x", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as archive:
        for path in paths:
            budget(); data = read(path); total += len(data)
            if total > 64 << 20:
                raise ValueError("archive total cap")
            name = path.relative_to(attempt).as_posix()
            archive.writestr(name, data)
            members.append({"path": name, "bytes": len(data), "sha256": digest(data)})
        archive.writestr("ARTIFACT_MEMBERS.json",
            (json.dumps(members, sort_keys=True, separators=(",", ":"))+"\n").encode())
    with (root/"RESULTS.zip").open("rb") as stream:
        os.fsync(stream.fileno())
    raw = read(root/"RESULTS.zip")
    summary = {"schema": "hepta-native-parity-delivery-v1",
        "native_protocol_sha256": protocol_sha, "complete_diagnostic": result["complete"],
        "numeric_all_pass": result["all_pass"], "cleanup_certain": result["cleanup_certain"],
        "artifacts": {"RESULT.json": result_pin, "JOB_RECEIPT.json": receipt_pin,
            "ATTEMPT_LEDGER.json": ledger_pin, "RESULTS.zip": {"bytes": len(raw), "sha256": digest(raw)}},
        "cost_scope": "All generation/verification runs inside the original scientific child budget.",
        "production_promotions": 0}
    summary["archive_roundtrip"] = verify(root, summary, budget)
    save(root/"SUMMARY.json", summary)
    budget()
    return summary
