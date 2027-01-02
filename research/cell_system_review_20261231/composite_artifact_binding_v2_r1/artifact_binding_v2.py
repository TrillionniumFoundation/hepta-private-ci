"""Versioned complete original-run binding, not provider/owner authentication.

V2 is a future execution contract. It cannot upgrade a V1 final or restore
current permission. The original producer and store retain all semantic gates.
"""
import hashlib
import json
import math
import os
from pathlib import Path
import re
import stat
import time

FINAL_SCHEMA = "hepta.safe-gate.final-execution-decision.v2"
SET_SCHEMA = "hepta.safe-gate.original-artifacts.v2"
FINAL_NAME = "FINAL_EXECUTION_DECISION.json"
MAX_FILE_BYTES = 32 * 1024**2
MAX_TOTAL_BYTES = 128 * 1024**2
MAX_FINAL_BYTES = 65536
ROOT_FILES = (
    "PROTOCOL.json", "SAFE_COMPOSITE_ARTIFACT.json", "DATA_RECEIPT.json",
    "PREDICTION_RECEIPT.json", "SCORES.json", "ADOPTION_RESULT.json",
    "inputs.jsonl.gz", "labels.jsonl.gz", "predictions.jsonl.gz",
)
STAGES = ("generate", "predict", "score")
LOG_FILES = tuple(stage + "." + suffix for stage in STAGES
                  for suffix in ("json", "stdout", "stderr"))
ARTIFACT_NAMES = tuple(sorted((*ROOT_FILES, *("process_logs/" + name for name in LOG_FILES))))
FINAL_KEYS = {
    "schema", "status", "execution_succeeded", "scientific_status",
    "eligibility_authority", "execution_checks", "completion_checks", "error",
    "stages", "protocol_sha256", "scientific_decision_sha256", "elapsed_seconds",
    "finished_utc", "production_model_modified", "old_single_context_decision",
    "artifact_set", "artifact_set_sha256",
}


def require(value, message):
    if not value:
        raise ValueError(message)


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"),
                      ensure_ascii=True, allow_nan=False).encode("ascii")


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def document(raw):
    def pairs(items):
        result = {}
        for key, value in items:
            require(key not in result, "duplicate JSON key")
            result[key] = value
        return result

    def nonfinite(value):
        raise ValueError("nonfinite JSON value")

    value = json.loads(raw, object_pairs_hook=pairs, parse_constant=nonfinite)
    require(canonical(value) == raw, "canonical JSON required")
    return value


def identity(value):
    require(type(value) is str and re.fullmatch(r"[0-9a-f]{64}", value) is not None,
            "lowercase SHA256 identity")
    return value


def wall(deadline):
    require(type(deadline) in (int, float) and math.isfinite(deadline),
            "explicit finite absolute perf_counter processing deadline")
    require(time.perf_counter() < deadline, "artifact processing deadline expired")


def _signature(info):
    return (info.st_dev, info.st_ino, info.st_mode, info.st_size,
            info.st_mtime_ns, info.st_ctime_ns)


def _read_at(parent, name, maximum, deadline, *, empty=False):
    wall(deadline)
    descriptor = os.open(name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=parent)
    try:
        before = os.fstat(descriptor)
        require(stat.S_ISREG(before.st_mode) and int(not empty) <= before.st_size <= maximum,
                "bounded regular original file")
        parts, remaining = [], before.st_size
        while remaining:
            wall(deadline)
            raw = os.read(descriptor, min(1024**2, remaining))
            require(bool(raw), "original file truncated")
            parts.append(raw)
            remaining -= len(raw)
        require(not os.read(descriptor, 1), "original file grew")
        after = os.fstat(descriptor)
        current = os.stat(name, dir_fd=parent, follow_symlinks=False)
        require(_signature(before) == _signature(after) == _signature(current),
                "original file changed during custody read")
        wall(deadline)
        return b"".join(parts)
    finally:
        os.close(descriptor)


def _open_root(run):
    return os.open(Path(run), os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)


def capture_artifacts(run, *, final_present, deadline):
    """Read the exact 18-member original set once; never decompress/model/replay."""
    require(type(final_present) is bool, "explicit final presence")
    wall(deadline)
    root = _open_root(run)
    try:
        expected_root = set(ROOT_FILES) | {"process_logs"}
        if final_present:
            expected_root.add(FINAL_NAME)
        require(set(os.listdir(root)) == expected_root, "exact successful run-root members")
        logs = os.open("process_logs", os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=root)
        try:
            require(set(os.listdir(logs)) == set(LOG_FILES), "exact three-stage log members")
            raws, total = {}, 0
            for name in ARTIFACT_NAMES:
                is_log = name.startswith("process_logs/")
                parent, leaf = (logs, name.split("/", 1)[1]) if is_log else (root, name)
                value = _read_at(parent, leaf, min(MAX_FILE_BYTES, MAX_TOTAL_BYTES - total),
                                 deadline, empty=is_log and not leaf.endswith(".json"))
                raws[name] = value
                total += len(value)
                require(total <= MAX_TOTAL_BYTES, "complete original set byte budget")
            require(set(os.listdir(root)) == expected_root
                    and set(os.listdir(logs)) == set(LOG_FILES), "original member set changed")
            wall(deadline)
            return raws
        finally:
            os.close(logs)
    finally:
        os.close(root)


def require_v2_protocol(protocol):
    eligibility = protocol.get("final_eligibility", {})
    require(eligibility.get("final_schema") == FINAL_SCHEMA
            and eligibility.get("artifact_set_schema") == SET_SCHEMA,
            "V2 was not declared in the frozen pre-execution protocol")
    # The original producer's require_sources verifies this pin before/after
    # execution; the store still requires its exact frozen QUALITY_PROTOCOL.
    for name in ("artifact_binding_v2.py", "quality_execution_v2.py", "run_quality_v2.py"):
        identity(protocol.get("sources", {}).get(name))


def artifact_set(raws):
    require(type(raws) is dict and set(raws) == set(ARTIFACT_NAMES),
            "complete fixed 18-member artifact set")
    rows, total = [], 0
    for name in ARTIFACT_NAMES:
        raw = raws[name]
        require(type(raw) is bytes and len(raw) <= MAX_FILE_BYTES, "bounded artifact bytes")
        require(bool(raw) or name.endswith((".stdout", ".stderr")), "nonempty scientific artifact")
        total += len(raw)
        require(total <= MAX_TOTAL_BYTES, "complete artifact byte budget")
        rows.append({"path": name, "bytes": len(raw), "sha256": digest(raw)})
    require_v2_protocol(document(raws["PROTOCOL.json"]))
    return {"schema": SET_SCHEMA, "member_count": len(rows), "total_bytes": total, "files": rows}


def artifact_set_digest(value):
    return digest(SET_SCHEMA.encode("ascii") + b"\0" + canonical(value))


def _validate_manifest(value):
    require(type(value) is dict and set(value) == {"schema", "member_count", "total_bytes", "files"},
            "strict artifact-set fields")
    require(value["schema"] == SET_SCHEMA and type(value["member_count"]) is int
            and value["member_count"] == len(ARTIFACT_NAMES), "exact artifact count")
    require(type(value["total_bytes"]) is int and 0 < value["total_bytes"] <= MAX_TOTAL_BYTES,
            "artifact total bound")
    rows = value["files"]
    require(type(rows) is list and len(rows) == len(ARTIFACT_NAMES), "complete artifact row count")
    for row, name in zip(rows, ARTIFACT_NAMES):
        require(type(row) is dict and set(row) == {"path", "bytes", "sha256"}
                and row["path"] == name, "canonical complete artifact order and fields")
        require(type(row["bytes"]) is int and 0 <= row["bytes"] <= MAX_FILE_BYTES,
                "bounded exact artifact length")
        identity(row["sha256"])
    require(sum(row["bytes"] for row in rows) == value["total_bytes"], "artifact byte sum")


def read_bound_run(run, expected_final_sha256, *, deadline):
    """Return the verified same bytes for the original consumer's semantic checks."""
    identity(expected_final_sha256)
    root = _open_root(run)
    try:
        final_raw = _read_at(root, FINAL_NAME, MAX_FINAL_BYTES, deadline)
    finally:
        os.close(root)
    require(digest(final_raw) == expected_final_sha256, "original pinned V2 final identity")
    final = document(final_raw)
    require(type(final) is dict and set(final) == FINAL_KEYS and final["schema"] == FINAL_SCHEMA,
            "strict V2 final; V1 cannot be upgraded")
    _validate_manifest(final["artifact_set"])
    require(identity(final["artifact_set_sha256"]) == artifact_set_digest(final["artifact_set"]),
            "final artifact-set digest")
    raws = capture_artifacts(run, final_present=True, deadline=deadline)
    require(final["artifact_set"] == artifact_set(raws), "complete original artifact substitution")
    require(final["protocol_sha256"] == digest(raws["PROTOCOL.json"])
            and final["scientific_decision_sha256"] == digest(raws["ADOPTION_RESULT.json"]),
            "original protocol and decision bindings")
    protocol = document(raws["PROTOCOL.json"])
    require(protocol["safe_composite_artifact_sha256"] == digest(raws["SAFE_COMPOSITE_ARTIFACT.json"]),
            "original safe-composite artifact binding")
    stages = final["stages"]
    require(type(stages) is list and len(stages) == 3, "three original stage receipts")
    for stage, entry in zip(STAGES, stages):
        require(type(entry) is dict and entry.get("stage") == stage
                and canonical(entry) == raws["process_logs/" + stage + ".json"],
                "final and original stage receipt differ")
    wall(deadline)
    return final_raw, final, raws
